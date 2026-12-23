"""Sunucunun gelen ham sesi saklaması (--dump-dir) yanıt süresini etkiliyor mu?

    python measure_dump_overhead.py --out olcum_loglari/<tarih>_sunucu_ham_ses_kaydi/<ad> [--layout DN]
    python measure_dump_overhead.py --out <var olan klasör> --reanalyze          # istekler.csv'den özeti yeniden üret
    python measure_dump_overhead.py --out <klasör> --write-cost 1900             # yalnızca yazma işinin süresi (sunucusuz)

Ölçüm sunucuları bu bilgisayarda, yalnızca 127.0.0.1 üzerinde açılır. --layout her sunucu için bir harftir, başlatma
sırasıyla: D = --dump-dir ile (ses saklanır), N = onsuz. "DN" saklamalı ile saklamasızı karşılaştırır; "NDN" buna aynı
ayarlı ikinci bir saklamasız sunucu ekler, böylece saklamanın etkisi iki ayrı sürecin kendi farkından ayrılabilir.
Aynı gerçek ses pencereleri (telefonun daha önce gönderdiği 32 000 baytlık PCM) sunuculara bloklar hâlinde ve sırası
her turda ters çevrilerek gönderilir; ısınma ve zamanla kayma koşullara eşit dağılır. İki düzen ölçülür:
    art_arda       yanıt gelir gelmez sonraki istek (yazma, sonraki isteğin çıkarımıyla çakışabilir)
    4_pencere_sn   uygulamanın gerçek hızı (250 ms aralık)
Ölçülen: istemcide gidiş-dönüş süresi ve sunucunun bildirdiği işlem (handler), kuyruk ve model süreleri.

Karşılaştırma blok bazındadır: her blokta sunucunun ortancası alınır (bloğun ilk SKIP isteği atılır; sunucu sıra beklerken
soğur), aynı turdaki bloklar eşlenir ve eşli farkların ortalaması t dağılımıyla %95 güven aralığıyla verilir. İstekleri
tek tek bağımsız saymak yanıltır: bilgisayarın durumu bloktan bloğa birkaç ms oynar (ilk ölçümlerde 200 isteklik
bloklarda −4 ile +9 ms), bu yüzden bloklar kısa tutulmalı ve çok kez dönüşümlü yinelenmelidir (ör. 20 istek, 60 tur).
İstek bazındaki önyükleme aralığı yalnızca bilgi için yazılır (request_level).

Saklama yanıt yolunun dışındadır: server.py pencereyi log iş parçacığına bırakır, yazma orada yapılır (_dump_window);
işlem süresi (handler_ms) bu çağrıdan önce ölçülür. Bu betik onu ölçümle sınar.
Ölçüm sunucuları asıl sunucuya (8000) ve server_metrics.csv dosyasına dokunmaz.
"""
import argparse
import csv
import itertools
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
DEFAULT_PCM = BASE / "olcum_loglari/2026-12-19_tv_kalibrasyon/cloud_1797686502894/ses/1797686502894.pcm"
WINDOW_BYTES = 32000
METRICS = ("roundtrip_ms", "handler_ms", "queue_ms", "model_ms")
REGIMES = ("art_arda", "4_pencere_sn")
LIMIT_MS = 0.5
SKIP = 2


def start_server(port: int, out: Path, name: str, dump: Path | None):
    env = dict(os.environ, EDGEASSIST_METRICS_CSV=str(out / f"sunucu_{name}.csv"), PYTHONIOENCODING="utf-8", TF_CPP_MIN_LOG_LEVEL="2")
    cmd = [sys.executable, "-W", "ignore", "-u", str(BASE / "server.py"), "--host", "127.0.0.1", "--port", str(port)]
    if dump is not None:
        cmd += ["--dump-dir", str(dump)]
    log = open(out / f"sunucu_{name}.log", "w", encoding="utf-8")
    return subprocess.Popen(cmd, cwd=BASE, env=env, stdout=log, stderr=subprocess.STDOUT), log


def wait_ready(session, port: int, timeout: float = 180.0) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            r = session.get(f"http://127.0.0.1:{port}/info", timeout=2)
            if r.ok and r.json().get("raw_model"):
                return r.json()
        except Exception:
            pass
        time.sleep(1.0)
    raise SystemExit(f"sunucu {port} hazır olmadı")


def send(session, port: int, body: bytes, tag: str, wid: int) -> dict:
    t0 = time.perf_counter()
    r = session.post(f"http://127.0.0.1:{port}/predict_raw", data=body, timeout=30,
                     headers={"content-type": "application/octet-stream", "x-session": tag, "x-window-id": str(wid)})
    rt = (time.perf_counter() - t0) * 1000.0
    r.raise_for_status()
    j = r.json()
    return {"roundtrip_ms": rt, "handler_ms": j["handler_ms"], "queue_ms": j["queue_ms"], "model_ms": j["model_ms"], "preprocess_ms": j["preprocess_ms"]}


def boot_ci(a: np.ndarray, b: np.ndarray, stat, n: int = 4000, seed: int = 0):
    rng = np.random.default_rng(seed)
    d = [stat(rng.choice(a, len(a))) - stat(rng.choice(b, len(b))) for _ in range(n)]
    return [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)]


def kind(name: str) -> str:
    return "D" if "saklamali" in name else "N"


def block_medians(rows: list[dict], regime: str, name: str, metric: str) -> dict:
    """Blok numarası -> bloğun ortancası (ilk SKIP istek atılır)."""
    blocks: dict = {}
    for r in rows:
        if r["regime"] == regime and r["server"] == name:
            blocks.setdefault(int(r["block"]), []).append(float(r[metric]))
    return {b: float(np.median(v[SKIP:] if len(v) > SKIP + 2 else v)) for b, v in blocks.items()}


def paired_blocks(rows: list[dict], regime: str, a: str, b: str, metric: str) -> dict:
    from scipy import stats
    ma, mb = block_medians(rows, regime, a, metric), block_medians(rows, regime, b, metric)
    d = np.array([ma[k] - mb[k] for k in sorted(set(ma) & set(mb))])
    if len(d) < 3:
        return {"blocks": int(len(d))}
    half = float(stats.t.ppf(0.975, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d)))
    return {"blocks": int(len(d)), "mean_diff_ms": round(float(d.mean()), 3), "ci95": [round(float(d.mean() - half), 3), round(float(d.mean() + half), 3)],
            "sd_ms": round(float(d.std(ddof=1)), 3), "median_diff_ms": round(float(np.median(d)), 3),
            "min_ms": round(float(d.min()), 2), "max_ms": round(float(d.max()), 2), "a_slower_in_blocks": int((d > 0).sum())}


def summarize(rows: list[dict]) -> dict:
    """Düzen başına: her sunucunun süreleri ve her sunucu çiftinin farkı (saklamalı - saklamasız; aynı ayarlıysa ilk - ikinci)."""
    names = list(dict.fromkeys(r["server"] for r in rows))
    p95 = lambda v: np.percentile(v, 95)                               # noqa: E731
    out = {}
    for regime in REGIMES:
        if not any(r["regime"] == regime for r in rows):
            continue
        val = {n: {m: np.array([float(r[m]) for r in rows if r["regime"] == regime and r["server"] == n]) for m in METRICS} for n in names}
        reg = {"servers": {n: {m: {"n": int(len(v)), "median": round(float(np.median(v)), 3), "mean": round(float(v.mean()), 3),
                                   "p95": round(float(p95(v)), 3)} for m, v in val[n].items()} for n in names}, "pairs": []}
        for a, b in itertools.combinations(names, 2):
            if kind(a) == "N" and kind(b) == "D":
                a, b = b, a
            reg["pairs"].append({"a": a, "b": b, "what": "saklamanin_etkisi" if kind(a) != kind(b) else "ayni_ayarli_iki_surec",
                                 **{m: {"block_level": paired_blocks(rows, regime, a, b, m),
                                        "request_level": {"median_diff_ms": round(float(np.median(val[a][m]) - np.median(val[b][m])), 3),
                                                          "median_diff_ci95": boot_ci(val[a][m], val[b][m], np.median),
                                                          "p95_diff_ms": round(float(p95(val[a][m]) - p95(val[b][m])), 3),
                                                          "p95_diff_ci95": boot_ci(val[a][m], val[b][m], p95, seed=1)}} for m in METRICS}})
        out[regime] = reg
    return out


def verdict(regimes: dict) -> dict:
    """Karar gidiş-dönüş süresine göre, blok bazındaki eşli farktan: saklamalı - saklamasız ve (varsa) aynı ayarlı iki süreç."""
    eff, same = [], []
    for regime, reg in regimes.items():
        for p in reg["pairs"]:
            bl = p["roundtrip_ms"]["block_level"]
            if "ci95" in bl:
                (eff if p["what"] == "saklamanin_etkisi" else same).append({"regime": regime, "a": p["a"], "b": p["b"], "blocks": bl["blocks"],
                                                                             "diff_ms": bl["mean_diff_ms"], "ci95": bl["ci95"]})
    res = {"rule": (f"blok bazında eşli fark (saklamalı - saklamasız, gidiş-dönüş): %95 güven aralığı sıfırı içermiyorsa 'fark var'; "
                    f"±{LIMIT_MS} ms içindeyse 'etkilemiyor'; sıfırı içeriyor ama daha genişse 'fark saptanmadı' (çözünürlük aralığın yarı genişliği)"),
           "dump_effect": eff, "same_setting_processes": same}
    if not eff:
        res["verdict"] = "karşılaştırılacak blok yok"
    elif any(e["ci95"][0] > 0 or e["ci95"][1] < 0 for e in eff):
        res["verdict"] = "fark var"
    elif all(e["ci95"][0] >= -LIMIT_MS and e["ci95"][1] <= LIMIT_MS for e in eff):
        res["verdict"] = "etkilemiyor"
    else:
        res["verdict"] = f"fark saptanmadı (çözünürlük ±{max((e['ci95'][1] - e['ci95'][0]) / 2 for e in eff):.1f} ms)"
    return res


def write_cost(out: Path, wins: list[bytes], n: int) -> dict:
    """Sunucunun pencere başına yaptığı yazmanın süresi (server.py _dump_window içindeki işin aynısı), dosya büyürken.

    Yazma log iş parçacığında, yanıt gönderildikten sonra yapılır; sonraki isteği ancak ona kadar (250 ms) sürerse etkiler.
    """
    d = out / "yazma_denemesi"
    d.mkdir(parents=True, exist_ok=True)
    pcm, idx = d / "deneme.pcm", d / "deneme.csv"
    for f in (pcm, idx):
        f.unlink(missing_ok=True)
    t = np.empty(n)
    for i in range(n):
        body = wins[i % len(wins)]
        t0 = time.perf_counter()
        new = not idx.exists()
        with pcm.open("ab") as f:
            f.write(body)
        with idx.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["window_id", "received"])
            w.writerow([str(i), f"{time.time():.6f}"])
        t[i] = (time.perf_counter() - t0) * 1000.0
    size_mb = pcm.stat().st_size / 1e6
    shutil.rmtree(d)
    q = np.array_split(t, 4)
    return {"writes": n, "final_file_mb": round(size_mb, 1), "median_ms": round(float(np.median(t)), 3), "p95_ms": round(float(np.percentile(t, 95)), 3),
            "p99_ms": round(float(np.percentile(t, 99)), 3), "max_ms": round(float(t.max()), 3),
            "median_ms_by_quarter": [round(float(np.median(x)), 3) for x in q], "max_ms_by_quarter": [round(float(x.max()), 3) for x in q],
            "note": "art arda yazma; 8 dakikalık bir kayıt yaklaşık 1900 pencere, 61 MB"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pcm", type=Path, default=DEFAULT_PCM, help="art arda 32 000 baytlık pencereler")
    ap.add_argument("--layout", default="DN", help="sunucular, başlatma sırasıyla: D = saklamalı, N = saklamasız (ör. DN, NDN)")
    ap.add_argument("--first-port", type=int, default=8011)
    ap.add_argument("--blocks", type=int, default=4, help="sunucu başına blok sayısı (art arda düzen)")
    ap.add_argument("--block-size", type=int, default=150)
    ap.add_argument("--paced-blocks", type=int, default=2)
    ap.add_argument("--paced-size", type=int, default=80)
    ap.add_argument("--warmup", type=int, default=40)
    ap.add_argument("--keep-audio", action="store_true", help="deneme sırasında saklanan sesi silme (varsayılan: bütünlük denetiminden sonra silinir)")
    ap.add_argument("--reanalyze", action="store_true", help="ölçme; --out içindeki istekler.csv'den özeti yeniden üret")
    ap.add_argument("--write-cost", type=int, metavar="N", help="sunucu başlatma; yalnızca N pencerelik yazmanın süresini ölç")
    a = ap.parse_args()
    if a.write_cost:
        a.out.mkdir(parents=True, exist_ok=True)
        raw = a.pcm.read_bytes()
        res = write_cost(a.out, [raw[i:i + WINDOW_BYTES] for i in range(0, len(raw) - WINDOW_BYTES + 1, WINDOW_BYTES)], a.write_cost)
        (a.out / "yazma_suresi.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    summary_file = a.out / "ozet.json"
    if a.reanalyze:
        rows = list(csv.DictReader(open(a.out / "istekler.csv", encoding="utf-8")))
        old = json.loads(summary_file.read_text(encoding="utf-8")) if summary_file.exists() else {}
        res = {k: old[k] for k in ("windows_file", "distinct_windows", "layout", "servers", "saved_audio") if k in old}
    else:
        import requests
        if not a.layout or set(a.layout) - set("DN"):
            ap.error("--layout yalnızca D ve N harflerinden oluşur")
        a.out.mkdir(parents=True, exist_ok=True)
        raw = a.pcm.read_bytes()
        wins = [raw[i:i + WINDOW_BYTES] for i in range(0, len(raw) - WINDOW_BYTES + 1, WINDOW_BYTES)]
        servers = {}
        for i, c in enumerate(a.layout):
            name = ("saklamali", "saklamasiz")[i] if a.layout == "DN" else f"{i + 1}_{'saklamali' if c == 'D' else 'saklamasiz'}"
            servers[name] = (a.first_port + i, a.out / f"ham_ses_deneme_{i + 1}" if c == "D" else None)
        procs, rows, sent = [], [], {k: [] for k in servers}
        s = requests.Session()
        try:
            for name, (port, dump) in servers.items():
                procs.append(start_server(port, a.out, name, dump))
            info = {name: wait_ready(s, port) for name, (port, _) in servers.items()}
            counter = {k: 0 for k in servers}

            def block(name: str, regime: str, n: int, record: bool, pace: float | None, blk: int):
                port = servers[name][0]
                nxt = time.perf_counter()
                for _ in range(n):
                    if pace:
                        time.sleep(max(nxt - time.perf_counter(), 0.0))
                        nxt += pace
                    k = counter[name]
                    m = send(s, port, wins[k % len(wins)], "karsilastirma", k)
                    counter[name] += 1
                    sent[name].append(k % len(wins))
                    if record:
                        rows.append({"server": name, "regime": regime, "block": blk, "i": k, **{q: round(v, 4) for q, v in m.items()}})

            order = list(servers)
            for name in order:
                block(name, "isinma", a.warmup, False, None, -1)
            for blk in range(a.blocks):
                for name in (order if blk % 2 == 0 else order[::-1]):
                    block(name, "art_arda", a.block_size, True, None, blk)
            for blk in range(a.paced_blocks):
                for name in (order if blk % 2 == 0 else order[::-1]):
                    block(name, "4_pencere_sn", a.paced_size, True, 0.25, blk)
            time.sleep(1.5)                                           # log iş parçacığı son yazmaları bitirsin
        finally:
            for p, log in procs:
                p.terminate()
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()
                log.close()

        with open(a.out / "istekler.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, list(rows[0]))
            w.writeheader()
            w.writerows(rows)

        integrity = {}                                                # saklanan ses eksiksiz ve gönderilenle aynı mı
        for name, (_, dump) in servers.items():
            if dump is None:
                continue
            dumped = (dump / "karsilastirma.pcm").read_bytes()
            integrity[name] = {"windows_sent": len(sent[name]), "windows_saved": len(dumped) // WINDOW_BYTES,
                               "bytes_identical": dumped == b"".join(wins[i] for i in sent[name]),
                               "index_rows": sum(1 for _ in open(dump / "karsilastirma.csv", encoding="utf-8")) - 1}
            if not a.keep_audio:
                shutil.rmtree(dump)
        res = {"windows_file": str(a.pcm.relative_to(BASE)) if a.pcm.is_relative_to(BASE) else str(a.pcm), "distinct_windows": len(wins),
               "layout": a.layout,
               "servers": {n: {"port": servers[n][0], "dump": servers[n][1] is not None, "raw_model": info[n]["raw_model"]["name"]} for n in servers},
               "saved_audio": integrity}
    res["regimes"] = summarize(rows)
    res.update(verdict(res["regimes"]))
    summary_file.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for regime, reg in res["regimes"].items():
        for n, st in reg["servers"].items():
            print(f"{regime:13s} {n:14s} n={st['roundtrip_ms']['n']:5d} | " + " | ".join(f"{m} ortanca {st[m]['median']:.2f} %95 {st[m]['p95']:.2f}" for m in METRICS))
        for p in reg["pairs"]:
            print(f"{regime:13s} {p['a']} - {p['b']} ({p['what']}), blok bazında: " + " | ".join(
                f"{m} {p[m]['block_level'].get('mean_diff_ms', float('nan')):+.2f} {p[m]['block_level'].get('ci95')} (n={p[m]['block_level']['blocks']})"
                for m in METRICS))
    print("saklanan ses:", res.get("saved_audio"))
    print("karar:", res["verdict"])
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
