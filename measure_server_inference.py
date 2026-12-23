"""
Sunucu işlemcisinde pencere başına çıkarım süresi: telefon modeli (TFLite) ve iki ön eğitimli aday.
Ön kayıt: on_egitimli_denemeleri_server/ON_KAYIT.md

Yöntem: batch 1; 20 ısınma + 200 ölçüm; pencereler eğitim katından (Fold 1), her modelde aynı 220 pencere
(tohum 0); 1 ve 4 iş parçacığı; medyan ve %95. Her ölçüm ayrı süreçte (iş parçacığı ayarı temiz kalsın).
Kapsam: sunucunun bir istekte yapacağı iş.
    telefon_tflite   : 64x30 Mel (telefondan hazır gelir) -> normalizasyon -> TFLite -> olasılık
    yamnet_donuk     : 15 600 örnek ham ses -> log-Mel -> YAMNet gövdesi -> başlık -> olasılık
    cnn14_ince_ayar  : 16 000 örnek ham ses -> STFT/log-Mel -> CNN14 -> olasılık
Ekran kartı kullanılmaz. Makine boştayken çalıştırılmalı (eğitim sürerken ölçülen süreler geçersizdir).

Kullanım:
    python measure_server_inference.py                 # hepsi (doğrulama denemesi; çıktı dosyası varsa üzerine yazmaz)
    python measure_server_inference.py --no-yamnet --cnn14-run results_10fold_server \
        --out results_10fold_server/cikarim_suresi.json   # resmi 10 kat koşusunun Fold 10 modeli
    python measure_server_inference.py --phone-only --threads 4   # (iç kullanım)
"""

import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "on_egitimli_denemeleri_server"
N, WARMUP = 200, 20


def phone(threads: int) -> dict:
    import os
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    import tensorflow as tf
    norm = json.loads((BASE_DIR / "norm_params.json").read_text(encoding="utf-8"))
    x_min, rng_ = float(norm["x_min"]), float(norm["x_max"]) - float(norm["x_min"])
    it = tf.lite.Interpreter(model_path=str(BASE_DIR / "model.tflite"), num_threads=threads)
    it.allocate_tensors()
    inp, out = it.get_input_details()[0], it.get_output_details()[0]
    with np.load(BASE_DIR / "cache_10fold_v2" / "fold1.npz") as z:
        X = z["X"]
    idx = np.random.default_rng(0).choice(len(X), WARMUP + N, replace=False)
    ts = []
    for k, i in enumerate(idx):
        mel = np.ascontiguousarray(X[i])
        t = time.perf_counter()
        x = ((mel - x_min) / rng_).reshape(inp["shape"]).astype(np.float32)
        it.set_tensor(inp["index"], x)
        it.invoke()
        np.asarray(it.get_tensor(out["index"])).reshape(-1)
        if k >= WARMUP:
            ts.append((time.perf_counter() - t) * 1e3)
    return {"model": "telefon_tflite", "threads": threads, "n": len(ts), "median_ms": float(np.median(ts)),
            "p95_ms": float(np.percentile(ts, 95)), "mean_ms": float(np.mean(ts)),
            "scope": "64x30 Mel -> normalizasyon -> TFLite (quantize) -> olasılık"}


def cpu_name() -> str:
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
                           capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or platform.processor()
    except Exception:
        return platform.processor()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phone-only", action="store_true")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--cnn14-run", default=str(OUT_DIR / "cnn14_ince_ayar"),
                    help="CNN14 ağırlıklarının alınacağı koşu klasörü (models/fold10/model_state.pth)")
    ap.add_argument("--no-yamnet", action="store_true", help="YAMNet'i ölçme (10 kata geçmedi)")
    ap.add_argument("--out", default=str(OUT_DIR / "cikarim_suresi.json"), help="yazılacak dosya")
    args = ap.parse_args()
    if args.phone_only:
        print(json.dumps(phone(args.threads), ensure_ascii=False))
        return
    out_path = Path(args.out)
    if out_path.exists():
        raise SystemExit(f"{out_path} zaten var; üzerine yazılmıyor (başka bir --out verin)")
    results = []
    cmds = []
    for th in (1, 4):
        cmds.append([sys.executable, "-W", "ignore", str(BASE_DIR / "measure_server_inference.py"), "--phone-only",
                     "--threads", str(th)])
        if not args.no_yamnet:
            cmds.append([sys.executable, "-W", "ignore", str(BASE_DIR / "yamnet_server.py"), "time", "--run",
                         str(OUT_DIR / "yamnet_donuk"), "--threads", str(th), "--n", str(N), "--warmup", str(WARMUP)])
        cmds.append([sys.executable, "-W", "ignore", str(BASE_DIR / "cnn14_server.py"), "time", "--run",
                     str(Path(args.cnn14_run)), "--threads", str(th), "--n", str(N), "--warmup", str(WARMUP)])
    env = {**__import__("os").environ, "TF_CPP_MIN_LOG_LEVEL": "2", "CUDA_VISIBLE_DEVICES": "-1", "PYTHONIOENCODING": "utf-8"}
    for c in cmds:
        r = subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=BASE_DIR)
        line = [ln for ln in r.stdout.splitlines() if ln.startswith("{")]
        if r.returncode != 0 or not line:
            print("HATA:", " ".join(c[3:]), "\n", r.stderr[-1500:])
            raise SystemExit(1)
        res = json.loads(line[-1])
        results.append(res)
        print(f"{res['model']:16s} {res['threads']} iş parçacığı: medyan {res['median_ms']:.2f} ms | %95 {res['p95_ms']:.2f} ms "
              f"| ort. {res['mean_ms']:.2f} ms", flush=True)
    out = {"olculdu": time.strftime("%Y-%m-%d %H:%M:%S"), "islemci": cpu_name(), "n": N, "isinma": WARMUP,
           "kapsam": "telefon modeli: Mel girdisinden olasılığa; adaylar: 1 sn'lik ham pencereden olasılığa (ön işleme dahil)",
           "python": sys.version.split()[0], "cnn14_kosu": str(Path(args.cnn14_run)), "olcumler": results}
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("yazıldı:", out_path)


if __name__ == "__main__":
    main()
