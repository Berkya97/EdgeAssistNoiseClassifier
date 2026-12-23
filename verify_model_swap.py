"""Model değişiminden sonra telefon, APK ve sunucunun aynı modeli aynı biçimde çalıştırdığını denetler.

Uygulama ve sunucu kodunu değiştirmez; yalnızca okur, istek gönderir ve dosya yazar.

Alt komutlar:
  apk           APK içindeki model.tflite ve norm_params.json, kökteki dosyalarla aynı mı?
  server-check  Fold 10 önbelleğinden seçilen Mel pencerelerini sunucuya gönderir; yanıtı, eğitim
                koşusunda aynı pencere için kaydedilen quantize TFLite olasılıklarıyla karşılaştırır.
  capture       Geçici "yakalama" sunucusu: telefonun /predict isteklerinin gövdesini (Mel) kaydeder ve
                503 döndürür. Uygulama bu durumda aynı Mel'i cihazda çalıştırır (cloud_fallback = 1);
                böylece telefonun kendi çıkarımı ile sunucununki AYNI girdi üzerinde karşılaştırılabilir.
  compare       Yakalanan Mel'leri gerçek sunucuya gönderir; telefonun logcat'e yazdığı ham etiket,
                güven ve ilk 5 olasılıkla karşılaştırır.

Örnek:
  python server.py --port 8001
  python verify_model_swap.py capture --port 8000 --out olcum_loglari/<klasör>/yakalanan_mel.jsonl
  adb logcat -v threadtime NoiseClassifier:D *:S > olcum_loglari/<klasör>/logcat.txt
  (telefonda Cloud modunda kısa bir kayıt)
  python verify_model_swap.py compare --captured ... --logcat ... --url http://127.0.0.1:8001 --out <klasör>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent
N_MELS, N_FRAMES = 64, 30
NUM = r"-?\d+[.,]\d+"          # telefonun yerel ayarı ondalık virgül kullanabilir


def sha(p: Path | bytes) -> str:
    return hashlib.sha256(p if isinstance(p, bytes) else Path(p).read_bytes()).hexdigest()


def labels() -> list[str]:
    return [x.strip() for x in (BASE_DIR / "labels.txt").read_text(encoding="utf-8").splitlines() if x.strip()]


def post_predict(url: str, body: bytes, timeout: float = 10.0) -> dict:
    req = urllib.request.Request(url.rstrip("/") + "/predict", data=body,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# ---------------------------------------------------------------------------
def cmd_apk(args) -> int:
    ok = True
    with zipfile.ZipFile(args.apk) as z:
        for name in ("model.tflite", "norm_params.json", "labels.txt"):
            a, b = sha(z.read(f"assets/{name}")), sha(BASE_DIR / name)
            same = a == b
            ok &= same
            print(f"{name:17s} APK {a[:16]}  kök {b[:16]}  -> {'aynı' if same else 'FARKLI'}")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
def cmd_server_check(args) -> int:
    cache = np.load(BASE_DIR / "cache_10fold_v2" / f"fold{args.fold}.npz")
    ref = np.load(BASE_DIR / args.results / f"fold{args.fold}_probs.npz")
    X, clip_idx, y_clip, names = cache["X"], ref["test_window_clip_idx"], ref["test_clip_label"], ref["test_clip_name"]
    P = ref["test_window_probs_tflite"]
    assert len(X) == len(P) == len(clip_idx), "önbellek ile olasılık dosyası aynı pencereleri içermiyor"
    lab = labels()
    pick = np.unique(np.linspace(0, len(X) - 1, args.n).round().astype(int))
    rows, n_label, max_diff = [], 0, 0.0
    for i in pick:
        resp = post_predict(args.url, json.dumps({"mfcc": X[i].tolist()}).encode("utf-8"))
        exp_label, exp_conf = lab[int(P[i].argmax())], float(P[i].max())
        d = abs(resp["confidence"] - exp_conf)
        n_label += resp["label"] == exp_label
        max_diff = max(max_diff, d)
        rows.append([int(i), str(names[clip_idx[i]]), lab[int(y_clip[clip_idx[i]])], resp["label"],
                     f"{resp['confidence']:.6f}", exp_label, f"{exp_conf:.6f}", f"{d:.2e}"])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "sunucu_denetimi.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pencere", "kayit", "gercek_sinif", "sunucu_etiket", "sunucu_guven",
                    "egitim_kosusu_etiket", "egitim_kosusu_guven", "guven_farki"])
        w.writerows(rows)
    classes = sorted({r[2] for r in rows})
    print(f"sunucu: {args.url} | kökteki model {sha(BASE_DIR / 'model.tflite')[:16]}")
    print(f"gönderilen pencere: {len(pick)} (Fold {args.fold}, {len(classes)} sınıftan) | aynı etiket: {n_label}/{len(pick)} "
          f"| en büyük güven farkı: {max_diff:.2e}")
    return 0 if n_label == len(pick) and max_diff <= args.tol else 1


# ---------------------------------------------------------------------------
def cmd_capture(args) -> int:
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    lock, count = threading.Lock(), [0]

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _send(self, code: int, obj: dict):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.startswith("/ping"):
                self._send(200, {"status": "ok", "timestamp": time.time(), "sim_delay_ms": 0.0})
            else:
                self._send(404, {"detail": "yakalama sunucusu"})

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            if self.path.startswith("/predict"):
                with lock:
                    count[0] += 1
                    n = count[0]
                    with out.open("a", encoding="utf-8") as f:
                        f.write(json.dumps({"n": n, "t_recv": time.time(), "client": self.client_address[0],
                                            "bytes": len(raw), "body": raw.decode("utf-8")}) + "\n")
                print(f"[yakalama] {n}. istek, {len(raw)} bayt, {self.client_address[0]}", flush=True)
            # Bilerek hata: uygulama aynı Mel'i cihazda çalıştırsın (cloud_fallback).
            self._send(503, {"detail": "yakalama sunucusu: istek kaydedildi, çıkarım yapılmadı"})

        def log_message(self, *a):
            pass

    print(f"[yakalama] 0.0.0.0:{args.port} dinleniyor -> {out}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", args.port), H).serve_forever()
    return 0


# ---------------------------------------------------------------------------
def parse_logcat(path: Path) -> list[dict]:
    """TFLiteClassifier.classifyWithModel loglarından çıkarım blokları: Mel'in ilk 10 değeri, etiket, güven, ilk 5 olasılık."""
    blocks, cur, fallback = [], None, False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "falling back to EDGE" in line:
            fallback = True
        elif "[MEL in] first 10" in line:
            vals = [float(v.replace(",", ".")) for v in re.findall(NUM, line.split("):", 1)[-1])]
            cur = {"first10": vals, "fallback": fallback, "time": " ".join(line.split()[:2])}
            fallback = False
        elif cur is not None and "TFLite inference: label=" in line:
            m = re.search(rf"label=(\w+), confidence=({NUM})", line)
            if m:
                cur["label"], cur["confidence"] = m.group(1), float(m.group(2).replace(",", "."))
        elif cur is not None and "Probabilities: [" in line:
            cur["probs5"] = [float(v.replace(",", ".")) for v in re.findall(NUM, line.split("Probabilities:", 1)[-1])]
            if "label" in cur and len(cur["first10"]) == 10:
                blocks.append(cur)
            cur = None
    return blocks


def cmd_compare(args) -> int:
    import tensorflow as tf

    caps = [json.loads(x) for x in Path(args.captured).read_text(encoding="utf-8").splitlines() if x.strip()]
    blocks = parse_logcat(Path(args.logcat))
    lab = labels()
    nrm = json.loads((BASE_DIR / "norm_params.json").read_text(encoding="utf-8"))
    x_min, rng = float(nrm["x_min"]), float(nrm["x_max"]) - float(nrm["x_min"])
    it = tf.lite.Interpreter(model_path=str(BASE_DIR / "model.tflite"), num_threads=4)
    it.allocate_tensors()
    i_in, i_out = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]

    def local_probs(mel):                       # server.py::_preprocess ile aynı
        x = np.zeros((N_MELS, N_FRAMES), dtype=np.float32)
        for m in range(min(len(mel), N_MELS)):
            c = min(len(mel[m]), N_FRAMES)
            x[m, :c] = mel[m][:c]
        x = ((x - x_min) / rng).reshape(1, N_MELS, N_FRAMES, 1).astype(np.float32)
        it.set_tensor(i_in, x)
        it.invoke()
        return it.get_tensor(i_out).reshape(-1)

    B = np.array([b["first10"] for b in blocks], dtype=np.float64) if blocks else np.zeros((0, 10))
    used, rows = set(), []
    for c in caps[: args.max] if args.max else caps:
        mel = json.loads(c["body"])["mfcc"]
        first10 = np.array(mel[0][:10], dtype=np.float64)
        srv = post_predict(args.url, c["body"].encode("utf-8"))
        loc = local_probs(mel)
        row = {"n": c["n"], "mel_boyut": f"{len(mel)}x{len(mel[0])}", "sunucu_etiket": srv["label"],
               "sunucu_guven": srv["confidence"], "pc_yerel_etiket": lab[int(loc.argmax())], "pc_yerel_guven": float(loc.max())}
        if len(B):
            d = np.abs(B - first10).max(axis=1)
            j = int(d.argmin())
            if d[j] <= 1.5e-4 and j not in used:      # logcat 4 ondalık basamak yazıyor
                used.add(j)
                b = blocks[j]
                row.update({"telefon_etiket": b["label"], "telefon_guven": b["confidence"], "telefon_fallback": int(b["fallback"]),
                            "telefon_zaman": b["time"], "guven_farki": abs(b["confidence"] - srv["confidence"]),
                            "ilk5_olasilik_max_fark": float(np.abs(np.array(b["probs5"]) - loc[:5]).max()),
                            "telefon_ilk5": " ".join(f"{v:.4f}" for v in b["probs5"]),
                            "pc_ilk5": " ".join(f"{v:.4f}" for v in loc[:5])})
        rows.append(row)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cols = ["n", "mel_boyut", "telefon_zaman", "telefon_fallback", "telefon_etiket", "sunucu_etiket", "pc_yerel_etiket",
            "telefon_guven", "sunucu_guven", "pc_yerel_guven", "guven_farki", "ilk5_olasilik_max_fark", "telefon_ilk5", "pc_ilk5"]
    with (out / "telefon_sunucu_karsilastirma.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    matched = [r for r in rows if "telefon_etiket" in r]
    same = sum(r["telefon_etiket"] == r["sunucu_etiket"] for r in matched)
    srv_loc = sum(r["sunucu_etiket"] == r["pc_yerel_etiket"] for r in rows)
    summary = {
        "model_sha256": sha(BASE_DIR / "model.tflite"), "sunucu": args.url, "yakalanan_istek": len(caps), "karsilastirilan": len(rows),
        "logcat_cikarim_blogu": len(blocks), "logcat_fallback_blogu": sum(b["fallback"] for b in blocks),
        "telefonla_eslesen": len(matched), "ayni_etiket": same,
        "guven_farki_max": max((r["guven_farki"] for r in matched), default=None),
        "guven_farki_ortalama": float(np.mean([r["guven_farki"] for r in matched])) if matched else None,
        "ilk5_olasilik_max_fark": max((r["ilk5_olasilik_max_fark"] for r in matched), default=None),
        "sunucu_ile_pc_yerel_ayni_etiket": srv_loc,
        "sunucu_pc_yerel_guven_farki_max": max(abs(r["sunucu_guven"] - r["pc_yerel_guven"]) for r in rows) if rows else None,
        "etiket_dagilimi_sunucu": {k: sum(r["sunucu_etiket"] == k for r in rows) for k in sorted({r["sunucu_etiket"] for r in rows})},
    }
    if args.inference_log:
        import pandas as pd
        df = pd.read_csv(args.inference_log)
        fb = df[df["cloud_fallback"] == 1]
        if args.since_ms:
            fb = fb[fb["timestamp"] >= args.since_ms]
        summary["log_cloud_fallback_satiri"] = int(len(fb))
        if len(fb) == len(caps):                     # her başarısız istek = bir fallback satırı, aynı sırada
            srv_labels = [r["sunucu_etiket"] for r in rows]
            summary["log_ham_etiket_sunucuyla_ayni"] = int(sum(a == b for a, b in zip(fb["raw_prediction"].tolist(), srv_labels)))
            summary["log_fallback_inference_ms_medyan"] = float(fb["inference_ms"].median())
    (out / "telefon_sunucu_karsilastirma.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if matched and same == len(matched) else 1


# ---------------------------------------------------------------------------
def _edge_stats(df, name: str) -> dict:
    e = df[df["path"] == "edge"]
    ms = e["inference_ms"].astype(float)
    return {"log": name, "edge_pencere": int(len(e)), "inference_ms_ortalama": round(float(ms.mean()), 3),
            "medyan": float(ms.median()), "p95": float(ms.quantile(0.95)), "en_yuksek": float(ms.max()),
            "5ms_ustu": int((ms > 5).sum()),
            "dagilim_ms": {str(int(k)): int(v) for k, v in ms.clip(upper=6).value_counts().sort_index().items()},
            "mel_ms_medyan": float(e["mel_extraction_ms"].median()), "toplam_ms_medyan": float(e["total_latency_ms"].median())}


def cmd_edge_report(args) -> int:
    """Cihazdaki çıkarım süresi (yeni ve eski loglar) ve ses bölümlerine göre etiket dökümü."""
    import pandas as pd

    new = pd.read_csv(args.log)
    out = {"cikarim_suresi": [], "bolumler": []}
    for mode, g in new.groupby("mode", sort=False):
        out["cikarim_suresi"].append(_edge_stats(g, f"yeni model, {mode} oturumu ({Path(args.log).name})"))
    for p in args.old or []:
        out["cikarim_suresi"].append(_edge_stats(pd.read_csv(p), f"eski model ({Path(p).name})"))
    print("=== Cihazda çıkarım süresi (path = edge satırları, ms; telefon tam milisaniye yazıyor) ===")
    for s in out["cikarim_suresi"]:
        print(f"{s['log']}\n   n={s['edge_pencere']}  ortalama {s['inference_ms_ortalama']:.2f}  medyan {s['medyan']:.0f}  p95 {s['p95']:.0f}  "
              f"en yüksek {s['en_yuksek']:.0f}  (>5 ms: {s['5ms_ustu']})  dağılım {s['dagilim_ms']}  | Mel medyan {s['mel_ms_medyan']:.0f}, "
              f"toplam medyan {s['toplam_ms_medyan']:.0f}")

    g = new[new["mode"] == args.mode].reset_index(drop=True)
    t0 = g["timestamp"].iloc[0]
    sil = g["is_silence"].astype(int).to_numpy()
    # Ses bölümü: en az `gap` ardışık sessiz pencereyle ayrılan, sessiz olmayan pencere öbekleri.
    segs, start, quiet = [], None, 0
    for i, s in enumerate(sil):
        if s == 0:
            if start is None:
                start = i
            last, quiet = i, 0
        elif start is not None:
            quiet += 1
            if quiet >= args.gap:
                segs.append((start, last))
                start = None
    if start is not None:
        segs.append((start, last))
    print(f"\n=== {args.mode} oturumu: ses bölümleri (en az {args.gap} sessiz pencereyle ayrılan; en az {args.min_windows} sesli pencere) ===")
    for a, b in segs:
        w = g.iloc[a:b + 1]
        w = w[w["is_silence"] == 0]
        if len(w) < args.min_windows:
            continue
        raw = (w["raw_prediction"].value_counts(normalize=True) * 100).round(1)
        shown = (w["prediction"].value_counts(normalize=True) * 100).round(1)
        seg = {"baslangic_sn": round((g["timestamp"].iloc[a] - t0) / 1000, 1), "sure_sn": round((g["timestamp"].iloc[b] - g["timestamp"].iloc[a]) / 1000, 1),
               "sesli_pencere": int(len(w)), "ham_etiket_yuzde": raw.head(4).to_dict(), "gosterilen_etiket_yuzde": shown.head(4).to_dict(),
               "guven_medyan": round(float(w["confidence"].median()), 3)}
        out["bolumler"].append(seg)
        print(f"{seg['baslangic_sn']:6.1f} sn  süre {seg['sure_sn']:5.1f} sn  {seg['sesli_pencere']:3d} pencere | ham: "
              + ", ".join(f"{k} %{v:.0f}" for k, v in seg["ham_etiket_yuzde"].items())
              + " | gösterilen: " + ", ".join(f"{k} %{v:.0f}" for k, v in seg["gosterilen_etiket_yuzde"].items()))
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True)
        (Path(args.out) / "edge_raporu.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("edge-report")
    e.add_argument("--log", required=True); e.add_argument("--old", nargs="*"); e.add_argument("--mode", default="edge")
    e.add_argument("--gap", type=int, default=4); e.add_argument("--min-windows", type=int, default=8)
    e.add_argument("--out"); e.set_defaults(fn=cmd_edge_report)
    a = sub.add_parser("apk"); a.add_argument("--apk", default="app/build/outputs/apk/debug/app-debug.apk"); a.set_defaults(fn=cmd_apk)
    s = sub.add_parser("server-check")
    s.add_argument("--url", default="http://127.0.0.1:8000"); s.add_argument("--n", type=int, default=200)
    s.add_argument("--fold", type=int, default=10); s.add_argument("--results", default="results_10fold_v2")
    s.add_argument("--tol", type=float, default=1e-4); s.add_argument("--out", required=True); s.set_defaults(fn=cmd_server_check)
    c = sub.add_parser("capture"); c.add_argument("--port", type=int, default=8000); c.add_argument("--out", required=True)
    c.set_defaults(fn=cmd_capture)
    m = sub.add_parser("compare")
    m.add_argument("--captured", required=True); m.add_argument("--logcat", required=True)
    m.add_argument("--inference-log"); m.add_argument("--since-ms", type=int, default=0)
    m.add_argument("--url", default="http://127.0.0.1:8001"); m.add_argument("--max", type=int, default=0)
    m.add_argument("--out", required=True); m.set_defaults(fn=cmd_compare)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
