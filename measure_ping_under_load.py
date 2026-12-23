"""
/ping yanıtı çıkarım sürerken gecikiyor mu? Telefonun ölçtüğü RTT sunucu yükünden etkilenmemeli.

Aynı bilgisayarda (127.0.0.1; ağ etkisi yok), her koşulda bir süreç 50-150 ms rastgele aralıklarla /ping gönderir,
ayrı bir süreç yük üretir:
    bosta        yük yok
    ham_4hz      /predict_raw, saniyede 4 pencere (uygulamanın hızı)
    ham_surekli  /predict_raw, ara vermeden art arda
    mel_surekli  /predict (eski uç nokta), ara vermeden art arda
Sunucu iki kipte ölçülür: "yeni" (çıkarım ayrı iş parçacığında) ve "eski" (--inline-inference: çıkarım olay
döngüsünde, önceki davranış). Ölçüt (planda, ölçümden önce): yeni kipte sürekli ham ses yükü altında %95'lik
değer boştakinden en çok 5 ms uzun olmalı.

Çıktı: --out klasöründe ping_ham.csv (her ping), ping_ozet.json.
"""

import argparse
import csv
import http.client
import json
import multiprocessing as mp
import time
from pathlib import Path

import numpy as np

import test_server_raw as ts

LIMIT_MS = 5.0
CONDITIONS = ("bosta", "ham_4hz", "ham_surekli", "mel_surekli")


def load_worker(kind, stop, count):
    import raw_audio as ra
    base = Path(__file__).resolve().parent
    if kind == "mel_surekli":
        with np.load(base / "cache_10fold_v2" / "fold1.npz") as z:
            bodies = [json.dumps({"mfcc": x.astype(float).round(4).tolist()}) for x in z["X"][:200]]
        path, hdr = "/predict", {"Content-Type": "application/json"}
    else:
        W = np.load(base / "cache_10fold_wave" / "fold1_W.npy", mmap_mode="r")
        bodies = [ra.quantize_pcm16(w).tobytes() for w in W[:200]]
        path, hdr = "/predict_raw", {"Content-Type": "application/octet-stream"}
    c = http.client.HTTPConnection("127.0.0.1", ts.PORT, timeout=30)
    nxt, i = time.perf_counter(), 0
    while not stop.is_set():
        c.request("POST", path, body=bodies[i % len(bodies)], headers=hdr)
        r = c.getresponse()
        r.read()
        assert r.status == 200
        i += 1
        count.value = i
        if kind == "ham_4hz":
            nxt += 0.25
            time.sleep(max(0.0, nxt - time.perf_counter()))


def measure(seconds, seed):
    rng = np.random.default_rng(seed)
    c = http.client.HTTPConnection("127.0.0.1", ts.PORT, timeout=30)
    out, end = [], time.perf_counter() + seconds
    while time.perf_counter() < end:
        t = time.perf_counter()
        c.request("GET", "/ping")
        c.getresponse().read()
        out.append((time.time(), (time.perf_counter() - t) * 1e3))
        time.sleep(rng.uniform(0.05, 0.15))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seconds", type=float, default=40)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    rows, summary = [], {}
    for mode, extra in (("yeni", ()), ("eski", ("--inline-inference",))):
        proc, info = ts.start_server(a.out, *extra)
        try:
            assert info["raw_model"] and info["inline_inference"] == (mode == "eski")
            for k, cond in enumerate(CONDITIONS):
                stop, count, p = mp.Event(), mp.Value("i", 0), None
                if cond != "bosta":
                    p = mp.Process(target=load_worker, args=(cond, stop, count))
                    p.start()
                    while count.value < 5:                          # yük gerçekten başladı
                        time.sleep(0.05)
                n0, t0 = count.value, time.perf_counter()
                d = measure(a.seconds, k)
                rate = (count.value - n0) / (time.perf_counter() - t0)
                if p:
                    stop.set()
                    p.join(30)
                v = np.array([x for _, x in d])
                summary[f"{mode}/{cond}"] = {"n": len(v), "p50": round(float(np.median(v)), 2), "p95": round(float(np.percentile(v, 95)), 2),
                                             "p99": round(float(np.percentile(v, 99)), 2), "max": round(float(v.max()), 2),
                                             "cikarim_per_sn": round(rate, 1)}
                rows += [(mode, cond, f"{t:.6f}", f"{x:.4f}") for t, x in d]
                print(mode, cond, summary[f"{mode}/{cond}"], flush=True)
        finally:
            proc.terminate()
            proc.wait(10)
    inc = summary["yeni/ham_surekli"]["p95"] - summary["yeni/bosta"]["p95"]
    res = {"tarih": time.strftime("%Y-%m-%d %H:%M:%S"), "sure_sn": a.seconds, "ozet_ms": summary,
           "p95_artis_ms": round(inc, 2), "sinir_ms": LIMIT_MS, "gecti": bool(inc <= LIMIT_MS)}
    (a.out / "ping_ozet.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(a.out / "ping_ham.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("kip", "kosul", "zaman", "ping_ms"), *rows])
    print("p95 artışı (yeni, sürekli ham ses): %.2f ms -> %s" % (inc, "geçti" if res["gecti"] else "GEÇMEDİ"))


if __name__ == "__main__":
    main()
