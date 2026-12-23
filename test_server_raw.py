"""
Sunucunun ham ses uç noktasının (/predict_raw) denetimi. Sunucuyu ayrı bir portta kendisi başlatır; gerçek
server_metrics.csv dosyasına yazmaz. Telefon gerekmez.

    1. Biçim: yanlış boyutta gövde 400; iki uç nokta da toplamı 1 olan on olasılık döndürür; sınıf sırası labels.txt.
    2. Fold 10'un bütün pencereleri (16 bit'e yuvarlanmış) HTTP üzerinden geçer ve üç şeyle karşılaştırılır:
       a) aynı hattın doğrudan çağrısı (server.RawModel ile aynı kod, aynı girdi): birebir aynı olmalı
       b) results_10fold_server_rms/esitlemeli_ozgun içindeki saklanan olasılıklar (ekran kartı, batch 256):
          aynı karar oranı en az %99,8
       c) ses özeti denetimi: CRC32, en küçük/büyük örnek ve RMS her pencerede "ok"
    3. Bozuk ses özeti (yanlış CRC, ters bayt sırası) uyuşmazlık olarak bildirilir.
    4. Eski uç nokta (/predict): Fold 10'dan 500 Mel penceresi, model.tflite'ın doğrudan çağrısıyla aynı karar.

Çıktı: --out klasöründe test_server_raw.json ve sunucu_log.csv (ham log; server_metrics.csv biçiminde).
"""

import argparse
import http.client
import json
import os
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np

import raw_audio as ra

BASE = Path(__file__).resolve().parent
PORT = 8011
MIN_AGREEMENT = 0.998


def start_server(out: Path, *extra):
    env = {**os.environ, "EDGEASSIST_METRICS_CSV": str(out / "sunucu_log.csv"), "PYTHONIOENCODING": "utf-8",
           "TF_CPP_MIN_LOG_LEVEL": "2"}
    log = open(out / "server_stdout.log", "a", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-W", "ignore", str(BASE / "server.py"), "--host", "127.0.0.1", "--port", str(PORT), *extra],
                            env=env, stdout=log, stderr=subprocess.STDOUT, cwd=BASE)
    for _ in range(120):
        time.sleep(0.5)
        if proc.poll() is not None:
            raise SystemExit(f"sunucu başlamadı; bkz. {out / 'server_stdout.log'}")
        try:
            return proc, request("GET", "/info")[1]
        except OSError:
            pass
    proc.kill()
    raise SystemExit("sunucu zaman aşımı")


_conn = None


def request(method, path, body=None, headers=None):
    global _conn
    if _conn is None:
        _conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
    try:
        _conn.request(method, path, body=body, headers=headers or {})
        r = _conn.getresponse()
        return r.status, json.loads(r.read())
    except (OSError, http.client.HTTPException):
        _conn.close()
        _conn = None
        raise


def raw_headers(pcm, body, wid, session="test"):
    return {"Content-Type": "application/octet-stream", "X-Session": session, "X-Window-Id": str(wid),
            "X-Sample-Rate": "16000", "X-PCM-CRC32": str(zlib.crc32(body)), "X-PCM-Min": str(int(pcm.min())),
            "X-PCM-Max": str(int(pcm.max())), "X-PCM-RMS": f"{float(ra.window_rms(ra.to_float(pcm))):.9g}"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n", type=int, default=None, help="(hızlı deneme) yalnızca ilk n pencere")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    res, ok = {"tarih": time.strftime("%Y-%m-%d %H:%M:%S")}, {}
    proc, info = start_server(a.out)
    try:
        res["info"] = info
        assert info["raw_model"], info["raw_model_error"]
        W = np.load(BASE / "cache_10fold_wave" / "fold10_W.npy", mmap_mode="r")
        n = a.n or len(W)
        pcm = ra.quantize_pcm16(W[:n])
        # 1. biçim
        ok["yanlis_boyut_400"] = all(request("POST", "/predict_raw", b"\0" * k)[0] == 400 for k in (0, 31998, 32002, 64000))
        # 2. Fold 10
        P, checks, t0 = np.empty((n, 10)), {}, time.time()
        for i in range(n):
            b = pcm[i].tobytes()
            st, r = request("POST", "/predict_raw", b, raw_headers(pcm[i], b, i))
            assert st == 200, (st, r)
            P[i] = r["probabilities"]
            checks[r["pcm_check"]] = checks.get(r["pcm_check"], 0) + 1
        res["fold10_windows"], res["http_seconds"], res["pcm_checks"] = n, round(time.time() - t0, 1), checks
        ok["ses_ozeti_hepsi_ok"] = checks == {"ok": n}
        ok["olasilik_toplami_1"] = bool(np.abs(P.sum(1) - 1).max() < 1e-5)
        # 3. bozuk özet
        b = pcm[0].tobytes()
        h = raw_headers(pcm[0], b, 0)
        swapped = pcm[0].byteswap().tobytes()
        res["bozuk_crc"] = request("POST", "/predict_raw", b, {**h, "X-PCM-CRC32": "1"})[1]["pcm_check"]
        res["ters_bayt_sirasi"] = request("POST", "/predict_raw", swapped, h)[1]["pcm_check"]
        ok["bozuk_ses_yakalandi"] = res["bozuk_crc"] == "crc32" and "crc32" in res["ters_bayt_sirasi"]
        # 4. eski uç nokta
        with np.load(BASE / "cache_10fold_v2" / "fold10.npz") as z:
            X = z["X"][:min(500, n)].astype(np.float32)
        Pm = np.array([request("POST", "/predict", json.dumps({"mfcc": x.tolist()}), {"Content-Type": "application/json"})[1]
                       ["probabilities"] for x in X])
    finally:
        proc.terminate()
        proc.wait(10)

    # a) doğrudan çağrı, aynı kod ve aynı girdi (batch 1, işlemci, aynı iş parçacığı sayısı)
    os.environ["EDGEASSIST_METRICS_CSV"] = str(a.out / "dogrudan_cagri_bos.csv")
    import server
    (a.out / "dogrudan_cagri_bos.csv").unlink()
    model = server.RawModel(info["raw_model"]["threads"])
    D = np.stack([model.predict(pcm[i])["probs"] for i in range(n)]).astype(np.float64)
    res["dogrudan_cagri"] = {"max_abs_diff": float(np.abs(D - P).max()), "birebir_ayni_pencere": int((D == P).all(1).sum()),
                             "ayni_karar": int((D.argmax(1) == P.argmax(1)).sum())}
    ok["dogrudan_cagri_birebir"] = bool(np.array_equal(D, P))
    # b) saklanan olasılıklar
    with np.load(BASE / "results_10fold_server_rms" / "esitlemeli_ozgun" / "fold10_probs.npz") as z:
        S = z["test_window_probs"][:n]
    d = np.abs(P - S).max(1)
    agree = float((P.argmax(1) == S.argmax(1)).mean())
    res["saklanan_olasiliklar"] = {"ayni_karar": int((P.argmax(1) == S.argmax(1)).sum()), "oran": round(agree, 5),
                                   "fark_medyan": float(np.median(d)), "fark_p99": float(np.percentile(d, 99)), "fark_max": float(d.max())}
    ok["saklanan_ayni_karar_en_az_99.8"] = agree >= MIN_AGREEMENT
    M = np.stack([server._infer_mel(server._preprocess(x.tolist()))["probs"] for x in X]).astype(np.float64)
    res["eski_uc_nokta"] = {"pencere": len(X), "ayni_karar": int((M.argmax(1) == Pm.argmax(1)).sum()), "max_abs_diff": float(np.abs(M - Pm).max())}
    ok["eski_uc_nokta_birebir"] = bool(np.array_equal(M, Pm))
    res["sonuc"] = ok
    (a.out / "test_server_raw.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "info"}, indent=2, ensure_ascii=False))
    raise SystemExit(0 if all(ok.values()) else 1)


if __name__ == "__main__":
    main()
