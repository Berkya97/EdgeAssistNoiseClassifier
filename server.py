"""
Cloud Inference Server — Edge-Assist Noise Classifier
======================================================
FastAPI tabanlı sunucu. Android tarafındaki CloudApiClient.kt ile birebir
uyumludur. Akademik tez için Edge vs Cloud karşılaştırması yapıldığından,
preprocessing (normalizasyon) Android tarafıyla %100 aynıdır:

    x_norm = (x - x_min) / (x_max - x_min)

Endpoint'ler:
    POST /predict      — Mel features (64 x T, JSON) alır, telefondaki modelle (model.tflite) sınıflandırır.
    POST /predict_raw  — 1 sn'lik ham sesi (PCM16, 32 000 bayt, ikili gövde) alır, CNN14 ile sınıflandırır.
    GET  /ping         — RTT ölçümü için hızlı yanıt.
    GET  /info         — Yüklü modeller, hedef RMS, iş parçacığı sayısı (uygulama run.json'a yazar).
    GET  /netem        — Yapay ağ gecikmesini gösterir / değiştirir (deney amaçlı).

İki uç nokta da on sınıfın olasılıklarını döndürür. Hangisinin kullanılacağını uygulama seçer.

Ham ses yolu (/predict_raw):
    PCM16 -> float -> pencere başına RMS eşitleme (raw_audio.py) -> CNN14'ün STFT/log-Mel'i -> CNN14.
    Model: 10 katlı koşunun Fold 10 ağırlıkları (results_10fold_server/models/fold10/model_state.pth).
    Eşitleme hedefi ve alt sınır: on_egitimli_denemeleri_server/ON_KAYIT.md.

Olay döngüsü: çıkarım tek işçili ayrı bir iş parçacığında, CSV ve ekran çıktısı başka bir iş
parçacığında çalışır; /ping yanıtı çıkarımı beklemez (ölçüm: measure_ping_under_load.py).

Çalıştırma:
    pip install -r requirements.txt
    python server.py
    python server.py --delay-ms 200 --jitter-ms 20     # yapay gecikmeyle başlat
    python server.py --dump-dir KLASOR                 # gelen ham sesi kaydet (ses doğrulaması için; varsayılan kapalı)

Yapay gecikme (ağ koşulu emülasyonu):
    /ping, /predict ve /predict_raw yanıtları, ayarlanan süre kadar geciktirilir; telefonun ölçtüğü RTT ve
    cloud çıkarım gecikmesi aynı miktarda artar. Sunucu çalışırken tarayıcıdan değiştirilebilir:
        http://<sunucu-ip>:8000/netem                          (mevcut ayarı gösterir)
        http://<sunucu-ip>:8000/netem?delay_ms=200&jitter_ms=20
        http://<sunucu-ip>:8000/netem?delay_ms=0&jitter_ms=0   (kapatır)
    delay_ms: her yanıta eklenen sabit gecikme; jitter_ms: buna eklenen [0, jitter] aralığında
    düzgün dağılımlı rastgele gecikme. Uygulama katmanında gecikme ekler; paket kaybı ya da
    bant genişliği sınırı emüle etmez.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import os
import random
import re
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Optional

import numpy as np
import tensorflow as tf
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

import raw_audio

# ---------------------------------------------------------------------------
# Sabitler — train.py ve Android tarafıyla birebir aynı olmalı
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "model.tflite"
LABELS_PATH = BASE_DIR / "labels.txt"
NORM_PARAMS_PATH = BASE_DIR / "norm_params.json"
# EDGEASSIST_METRICS_CSV: testlerin gerçek ölçüm dosyasına yazmaması için
METRICS_CSV_PATH = Path(os.environ.get("EDGEASSIST_METRICS_CSV") or BASE_DIR / "server_metrics.csv")

# Ham ses yolu: CNN14, resmi 10 katın Fold 10 modeli
RAW_RUN_DIR = BASE_DIR / "results_10fold_server"
RAW_WEIGHTS_PATH = RAW_RUN_DIR / "models" / "fold10" / "model_state.pth"
RAW_TARGET_PATH = BASE_DIR / "results_10fold_server_rms" / "hedef_rms.json"

EXPECTED_MEL_BANDS = 64   # height
EXPECTED_TIME_FRAMES = 30  # width

# ---------------------------------------------------------------------------
# Yükleme
# ---------------------------------------------------------------------------
def _load_labels(path: Path) -> List[str]:
    with path.open("r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def _load_norm_params(path: Path):
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return float(data["x_min"]), float(data["x_max"])


print(f"[server] BASE_DIR = {BASE_DIR}")
print(f"[server] Model dosyası: {MODEL_PATH}")

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"model.tflite bulunamadı: {MODEL_PATH}")
if not LABELS_PATH.exists():
    raise FileNotFoundError(f"labels.txt bulunamadı: {LABELS_PATH}")
if not NORM_PARAMS_PATH.exists():
    raise FileNotFoundError(f"norm_params.json bulunamadı: {NORM_PARAMS_PATH}")

LABELS: List[str] = _load_labels(LABELS_PATH)
X_MIN, X_MAX = _load_norm_params(NORM_PARAMS_PATH)
NORM_RANGE = X_MAX - X_MIN

print(f"[server] Etiket sayısı: {len(LABELS)} -> {LABELS}")
print(f"[server] norm_params: x_min={X_MIN}, x_max={X_MAX}, range={NORM_RANGE:.6e}")
if abs(NORM_RANGE) < 1e-5:
    print("[server] UYARI: norm_params range neredeyse sıfır!")

# TFLite Interpreter — 4 thread (Android tarafıyla aynı)
interpreter = tf.lite.Interpreter(model_path=str(MODEL_PATH), num_threads=4)
interpreter.allocate_tensors()
INPUT_DETAILS = interpreter.get_input_details()
OUTPUT_DETAILS = interpreter.get_output_details()

print(f"[server] TFLite input  details: shape={INPUT_DETAILS[0]['shape'].tolist()}, "
      f"dtype={INPUT_DETAILS[0]['dtype']}")
print(f"[server] TFLite output details: shape={OUTPUT_DETAILS[0]['shape'].tolist()}, "
      f"dtype={OUTPUT_DETAILS[0]['dtype']}")

MEL_MODEL_SHA = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Ham ses modeli (CNN14, PyTorch)
# ---------------------------------------------------------------------------
class RawModel:
    """PCM16 pencere -> RMS eşitleme -> log-Mel -> CNN14 -> on olasılık. Çağrılar tek iş parçacığından gelir."""

    def __init__(self, threads: int):
        import torch
        import cnn14_server

        self.torch = torch
        ref = json.loads((RAW_RUN_DIR / "fold10.json").read_text(encoding="utf-8"))
        with np.load(RAW_RUN_DIR / "fold10_probs.npz") as z:
            names = [str(c) for c in z["class_names"]]
        if names != LABELS:
            raise RuntimeError(f"CNN14 sınıf sırası labels.txt ile aynı değil: {names}")
        self.sha256 = cnn14_server.file_digest(RAW_WEIGHTS_PATH, "sha256")
        if self.sha256 != ref["model_state_sha256"]:
            raise RuntimeError("CNN14 ağırlık dosyası resmi koşunun Fold 10 dosyası değil")
        self.target_rms = float(json.loads(RAW_TARGET_PATH.read_text(encoding="utf-8"))["target_rms"]["10"])
        torch.set_num_threads(threads)
        self.threads = threads
        self.model = cnn14_server.Cnn14(len(LABELS))
        self.model.load_state_dict(torch.load(RAW_WEIGHTS_PATH, map_location="cpu", weights_only=True), strict=True)
        self.model.eval()
        for _ in range(5):                                        # ısınma
            self.predict(np.zeros(raw_audio.WIN, dtype=np.int16))

    def predict(self, pcm: np.ndarray) -> dict:
        torch = self.torch
        t0 = time.perf_counter()
        x, rms, gain = raw_audio.rms_normalize(raw_audio.to_float(pcm), self.target_rms)
        with torch.no_grad():
            logmel = self.model.logmel(torch.from_numpy(x[None, :]))
            t1 = time.perf_counter()
            logits = self.model.fc_audioset(self.model.embed_logmel(logmel))
            probs = torch.softmax(logits, dim=1)[0].numpy()
        t2 = time.perf_counter()
        return {"probs": probs, "preprocess_ms": (t1 - t0) * 1e3, "inference_ms": (t2 - t1) * 1e3,
                "rms": float(rms), "gain": float(gain)}


RAW_MODEL: Optional[RawModel] = None
RAW_MODEL_ERROR: Optional[str] = None


def _load_raw_model(threads: int) -> None:
    """Yüklenemezse sunucu yine çalışır; /predict_raw 503 döner, uygulama cihazda çıkarıma düşer."""
    global RAW_MODEL, RAW_MODEL_ERROR
    try:
        RAW_MODEL = RawModel(threads)
        print(f"[server] CNN14 yüklendi: sha256={RAW_MODEL.sha256[:16]}, hedef RMS={RAW_MODEL.target_rms}, "
              f"RMS alt sınırı={raw_audio.RMS_FLOOR}, iş parçacığı={threads}")
    except Exception as exc:
        RAW_MODEL_ERROR = f"{type(exc).__name__}: {exc}"
        print(f"[server] UYARI: ham ses modeli yüklenemedi, /predict_raw 503 dönecek: {RAW_MODEL_ERROR}")


# ---------------------------------------------------------------------------
# Çıkarım ve log iş parçacıkları (olay döngüsü /ping için boş kalır)
# ---------------------------------------------------------------------------
INFERENCE_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="inference")
LOG_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="log")
OPTIONS = {"inline_inference": False, "dump_dir": None}


async def _run_inference(fn, *args):
    """fn(*args)'ı çıkarım iş parçacığında çalıştırır. Dönen: (kuyrukta bekleme ms, sonuç)."""
    submitted = time.perf_counter()

    def job():
        waited_ms = (time.perf_counter() - submitted) * 1000.0
        return waited_ms, fn(*args)

    if OPTIONS["inline_inference"]:       # yalnızca eski davranışla karşılaştırma ölçümü için
        return job()
    return await asyncio.get_running_loop().run_in_executor(INFERENCE_EXECUTOR, job)


# ---------------------------------------------------------------------------
# CSV metric logging
# ---------------------------------------------------------------------------
CSV_HEADER = [
    "timestamp",
    "request_bytes",
    "inference_ms",
    "total_handler_ms",
    "prediction",
    "confidence",
    "sim_delay_ms",
    # Aşağıdakiler 16 Aralık 2026'da sona eklendi. inference_ms yalnızca modelin süresidir.
    "endpoint",          # predict | predict_raw
    "model",             # model dosyasının sha256 başlangıcı
    "preprocess_ms",     # predict: boyutlama + normalizasyon; predict_raw: çözme sonrası RMS eşitleme + STFT/log-Mel
    "queue_ms",          # çıkarım iş parçacığını bekleme
    "session",           # telefonun kayıt kimliği (X-Session)
    "window_id",         # telefonun pencere numarası (X-Window-Id)
    "audio_rms",         # sunucuda çözülen sesin RMS'i (eşitlemeden önce)
    "gain",              # uygulanan kazanç
    "pcm_min",
    "pcm_max",
    "dc_offset",         # örneklerin ortalaması (int16 birimi)
    "pcm_check",         # ok | none (telefon özet göndermedi) | uyuşmayan alanlar
]


def _ensure_metrics_file() -> None:
    """Başlığı güncel olan bir server_metrics.csv hazırlar.

    Eski başlıklı (son sütunları olmayan) bir dosya varsa silinmez; zaman damgalı bir
    adla kenara alınır ve yeni dosya açılır.
    """
    if METRICS_CSV_PATH.exists():
        try:
            with METRICS_CSV_PATH.open("r", newline="", encoding="utf-8") as f:
                first_row = next(csv.reader(f), None)
        except Exception:
            first_row = None
        if first_row == CSV_HEADER:
            return
        backup = METRICS_CSV_PATH.with_name(
            f"server_metrics_{time.strftime('%Y%m%d_%H%M%S')}_eski.csv"
        )
        METRICS_CSV_PATH.rename(backup)
        print(f"[server] Eski başlıklı metrik dosyası {backup.name} olarak saklandı.")
    with METRICS_CSV_PATH.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(CSV_HEADER)
    print(f"[server] {METRICS_CSV_PATH.name} oluşturuldu (başlık yazıldı).")


_ensure_metrics_file()


def _append_metric(row: list) -> None:
    try:
        with METRICS_CSV_PATH.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)
    except Exception as exc:  # pragma: no cover
        print(f"[server] CSV log hatası: {exc}")


def _log(row: list, line: str) -> None:
    """CSV satırı ve ekran çıktısı; log iş parçacığında, istek sırasıyla."""
    def job():
        _append_metric(row)
        print(line)

    if OPTIONS["inline_inference"]:
        job()
    else:
        LOG_EXECUTOR.submit(job)


def _dump_window(session: str, window_id: str, received: float, body: bytes) -> None:
    """--dump-dir: kayıt başına <session>.pcm (pencereler art arda, 32 000'er bayt) ve <session>.csv (sıra, zaman)."""
    d = OPTIONS["dump_dir"]
    if d is None:
        return
    name = re.sub(r"[^A-Za-z0-9_-]", "_", session)[:64] or "oturumsuz"

    def job():
        try:
            idx = d / f"{name}.csv"
            new = not idx.exists()
            with (d / f"{name}.pcm").open("ab") as f:
                f.write(body)
            with idx.open("a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["window_id", "received"])
                w.writerow([window_id, f"{received:.6f}"])
        except Exception as exc:
            print(f"[server] ses kaydı hatası: {exc}")

    LOG_EXECUTOR.submit(job)


# ---------------------------------------------------------------------------
# Ağ koşulu emülasyonu (deney amaçlı)
# ---------------------------------------------------------------------------
def _env_float(name: str) -> float:
    try:
        return max(float(os.environ.get(name, "0") or 0), 0.0)
    except ValueError:
        return 0.0


# Yanıtlara eklenen yapay gecikme (ms). /netem ile çalışırken değiştirilebilir.
SIM = {
    "delay_ms": _env_float("EDGEASSIST_DELAY_MS"),
    "jitter_ms": _env_float("EDGEASSIST_JITTER_MS"),
}


def _draw_delay_ms() -> float:
    """Bu istek için hedeflenen yapay gecikme: delay + U(0, jitter)."""
    delay = SIM["delay_ms"]
    jitter = SIM["jitter_ms"]
    if jitter > 0:
        delay += random.uniform(0.0, jitter)
    return max(delay, 0.0)


async def _apply_sim_delay() -> float:
    """Yapay gecikmeyi uygular ve GERÇEKTE beklenen süreyi (ms) döndürür.

    İşletim sisteminin zamanlayıcı çözünürlüğü nedeniyle (özellikle Windows'ta ~15 ms)
    gerçek bekleme hedeften biraz uzun olabilir; loglara hedef değil ölçülen süre yazılır.
    """
    target_ms = _draw_delay_ms()
    if target_ms <= 0:
        return 0.0
    t0 = time.perf_counter()
    await asyncio.sleep(target_ms / 1000.0)
    return (time.perf_counter() - t0) * 1000.0


# ---------------------------------------------------------------------------
# FastAPI uygulaması
# ---------------------------------------------------------------------------
app = FastAPI(title="Edge-Assist Noise Classifier — Cloud Inference")


class PredictRequest(BaseModel):
    # Android: data class PredictRequest(val mfcc: Array<FloatArray>)
    # Gson 2D float array -> JSON: {"mfcc": [[...], [...], ...]}  (64 x T)
    mfcc: List[List[float]] = Field(..., description="Mel spectrogram (64 x T)")


def _preprocess(mel: List[List[float]]) -> np.ndarray:
    """Android `TFLiteClassifier.classifyWithModel` ile birebir aynı:
    - Beklenen shape: (64, 30). Daha küçükse 0 ile padlenir, daha büyükse kırpılır.
    - Normalizasyon: (x - x_min) / (x_max - x_min)
    - Çıkış shape: (1, 64, 30, 1) float32
    """
    out = np.zeros((EXPECTED_MEL_BANDS, EXPECTED_TIME_FRAMES), dtype=np.float32)
    rows = min(len(mel), EXPECTED_MEL_BANDS)
    for m in range(rows):
        row = mel[m]
        cols = min(len(row), EXPECTED_TIME_FRAMES)
        if cols:
            out[m, :cols] = row[:cols]

    if abs(NORM_RANGE) > 1e-6:
        out = (out - X_MIN) / NORM_RANGE
    # else: tüm değerler 0 olarak kalır (Android tarafı da bu durumda
    # geçerli bir çıktı üretmez; yalnızca güvenlik için)

    return out.reshape(1, EXPECTED_MEL_BANDS, EXPECTED_TIME_FRAMES, 1).astype(np.float32)


@app.get("/netem")
def netem(delay_ms: Optional[float] = None, jitter_ms: Optional[float] = None):
    """Yapay gecikmeyi gösterir; parametre verilirse değiştirir.

    Örnek: /netem?delay_ms=200&jitter_ms=20   |   kapatmak için /netem?delay_ms=0&jitter_ms=0
    """
    changed = False
    if delay_ms is not None:
        SIM["delay_ms"] = max(float(delay_ms), 0.0)
        changed = True
    if jitter_ms is not None:
        SIM["jitter_ms"] = max(float(jitter_ms), 0.0)
        changed = True
    if changed:
        print(f"[netem] yapay gecikme: delay={SIM['delay_ms']:.1f} ms, jitter={SIM['jitter_ms']:.1f} ms")
    return {"delay_ms": SIM["delay_ms"], "jitter_ms": SIM["jitter_ms"]}


@app.get("/ping")
async def ping():
    """RTT ölçümü için hızlı endpoint. ML kodu çalıştırmaz."""
    sim_ms = await _apply_sim_delay()
    return {"status": "ok", "timestamp": time.time(), "sim_delay_ms": round(sim_ms, 3)}


@app.get("/info")
async def info():
    """Uygulama her kaydın başında okur ve run.json'a yazar."""
    return {
        "mel_model": {"endpoint": "/predict", "file": MODEL_PATH.name, "sha256": MEL_MODEL_SHA, "threads": 4},
        "raw_model": None if RAW_MODEL is None else {
            "endpoint": "/predict_raw", "name": "cnn14_ince_ayar_fold10", "sha256": RAW_MODEL.sha256,
            "threads": RAW_MODEL.threads, "target_rms": RAW_MODEL.target_rms, "rms_floor": raw_audio.RMS_FLOOR},
        "raw_model_error": RAW_MODEL_ERROR,
        "sim": dict(SIM),
        "inline_inference": OPTIONS["inline_inference"],
        "server_time": time.time(),
    }


def _result(label_idx_probs: np.ndarray) -> tuple:
    top = int(np.argmax(label_idx_probs))
    return (LABELS[top] if top < len(LABELS) else f"class_{top}"), float(label_idx_probs[top])


def _infer_mel(x: np.ndarray) -> dict:
    t0 = time.perf_counter()
    interpreter.set_tensor(INPUT_DETAILS[0]["index"], x)
    interpreter.invoke()
    out = np.array(interpreter.get_tensor(OUTPUT_DETAILS[0]["index"]), dtype=np.float32).reshape(-1)
    return {"probs": out, "inference_ms": (time.perf_counter() - t0) * 1000.0}


def _check_pcm(pcm: np.ndarray, body: bytes, rms: float, headers) -> str:
    """Telefonun gönderdiği özetleri (CRC32, en küçük/büyük örnek, RMS, örnekleme hızı) çözülen sesle karşılaştırır."""
    crc = headers.get("x-pcm-crc32")
    if crc is None:
        return "none"
    bad = []
    try:
        if int(crc) != zlib.crc32(body):
            bad.append("crc32")
        if int(headers.get("x-pcm-min", "")) != int(pcm.min()):
            bad.append("min")
        if int(headers.get("x-pcm-max", "")) != int(pcm.max()):
            bad.append("max")
        if abs(float(headers.get("x-pcm-rms", "")) - rms) > max(1e-6, 1e-4 * rms):
            bad.append("rms")
        if int(headers.get("x-sample-rate", "")) != raw_audio.SR:
            bad.append("sample_rate")
    except ValueError:
        bad.append("header")
    return "+".join(bad) if bad else "ok"


@app.post("/predict_raw")
async def predict_raw(request: Request):
    """Gövde: 16 000 örnek, 16 kHz, tek kanal, little-endian PCM16 (32 000 bayt)."""
    body = await request.body()
    received = time.time()
    sim_ms = await _apply_sim_delay()
    handler_start = time.perf_counter()
    if RAW_MODEL is None:
        raise HTTPException(status_code=503, detail=f"ham ses modeli yüklü değil: {RAW_MODEL_ERROR}")
    try:
        pcm = raw_audio.decode_pcm16(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    queue_ms, r = await _run_inference(RAW_MODEL.predict, pcm)
    probs = r["probs"]
    label, confidence = _result(probs)
    check = _check_pcm(pcm, body, r["rms"], request.headers)
    session, window_id = request.headers.get("x-session", ""), request.headers.get("x-window-id", "")
    handler_ms = (time.perf_counter() - handler_start) * 1000.0

    _log([time.time(), len(body), f"{r['inference_ms']:.3f}", f"{handler_ms:.3f}", label, f"{confidence:.6f}",
          f"{sim_ms:.3f}", "predict_raw", RAW_MODEL.sha256[:16], f"{r['preprocess_ms']:.3f}", f"{queue_ms:.3f}",
          session, window_id, f"{r['rms']:.8f}", f"{r['gain']:.4f}", int(pcm.min()), int(pcm.max()),
          f"{float(pcm.mean()):.3f}", check],
         f"[predict_raw] #{window_id} rms={r['rms']:.5f} kazanç={r['gain']:.1f} ön={r['preprocess_ms']:.1f}ms "
         f"model={r['inference_ms']:.1f}ms kuyruk={queue_ms:.1f}ms sim={sim_ms:.1f}ms ses={check} "
         f"-> {label} ({confidence:.3f})")
    _dump_window(session, window_id, received, body)
    return {
        "label": label,
        "confidence": confidence,
        "inference_ms": int(round(r["inference_ms"])),
        "probabilities": [float(p) for p in probs],
        "preprocess_ms": round(r["preprocess_ms"], 3),
        "model_ms": round(r["inference_ms"], 3),
        "queue_ms": round(queue_ms, 3),
        "handler_ms": round(handler_ms, 3),
        "sim_delay_ms": round(sim_ms, 3),
        "pcm_check": check,
    }


@app.post("/predict")
async def predict(req: PredictRequest, request: Request):
    # Yapay gecikme, işlem süresi ölçümünün dışında tutulur (ayrı sütuna yazılır).
    sim_ms = await _apply_sim_delay()

    handler_start = time.perf_counter()

    # İstek boyutu (Android'in gönderdiği byte sayısıyla aynı şekilde ölç)
    try:
        content_length = int(request.headers.get("content-length", "0"))
    except ValueError:
        content_length = 0

    mel = req.mfcc
    if not mel or not isinstance(mel, list) or not isinstance(mel[0], list):
        raise HTTPException(status_code=400, detail="mfcc alanı 2D liste olmalı")

    prep_start = time.perf_counter()
    try:
        x = _preprocess(mel)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"preprocessing hatası: {exc}")
    prep_ms = (time.perf_counter() - prep_start) * 1000.0

    queue_ms, r = await _run_inference(_infer_mel, x)
    inf_ms, probs = r["inference_ms"], r["probs"]
    if probs.size == 0:
        raise HTTPException(status_code=500, detail="Model boş çıktı verdi")
    label, confidence = _result(probs)
    session, window_id = request.headers.get("x-session", ""), request.headers.get("x-window-id", "")
    handler_ms = (time.perf_counter() - handler_start) * 1000.0

    _log([time.time(), content_length, f"{inf_ms:.3f}", f"{handler_ms:.3f}", label, f"{confidence:.6f}",
          f"{sim_ms:.3f}", "predict", MEL_MODEL_SHA[:16], f"{prep_ms:.3f}", f"{queue_ms:.3f}", session, window_id,
          "", "", "", "", "", ""],
         f"[predict] bytes={content_length} inf={inf_ms:.2f}ms handler={handler_ms:.2f}ms sim={sim_ms:.1f}ms "
         f"-> {label} ({confidence:.3f})")

    # Android: inference_ms Long olarak parse ediliyor → integer döndür.
    return {
        "label": label,
        "confidence": confidence,
        "inference_ms": int(round(inf_ms)),
        "probabilities": [float(p) for p in probs],
        "preprocess_ms": round(prep_ms, 3),
        "model_ms": round(inf_ms, 3),
        "queue_ms": round(queue_ms, 3),
        "handler_ms": round(handler_ms, 3),
        "sim_delay_ms": round(sim_ms, 3),
    }


# ---------------------------------------------------------------------------
# Çalıştırma
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Edge-Assist cloud inference sunucusu")
    parser.add_argument("--host", default="0.0.0.0", help="yalnız bu bilgisayardan erişim için 127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--delay-ms", type=float, default=None,
                        help="Her yanıta eklenecek yapay gecikme (ms)")
    parser.add_argument("--jitter-ms", type=float, default=None,
                        help="Gecikmeye eklenecek [0, jitter] aralığında rastgele süre (ms)")
    parser.add_argument("--raw-threads", type=int, default=4, help="CNN14 iş parçacığı sayısı")
    parser.add_argument("--dump-dir", type=Path, default=None,
                        help="/predict_raw ile gelen ham sesi bu klasöre kaydet (ses doğrulaması için; varsayılan kapalı)")
    parser.add_argument("--inline-inference", action="store_true",
                        help="(yalnız ölçüm) çıkarımı eskisi gibi olay döngüsünde çalıştır")
    args = parser.parse_args()
    OPTIONS["inline_inference"] = args.inline_inference
    if args.dump_dir is not None:
        args.dump_dir.mkdir(parents=True, exist_ok=True)
        OPTIONS["dump_dir"] = args.dump_dir
        print(f"[server] Gelen ham ses kaydedilecek: {args.dump_dir}")
    if args.delay_ms is not None:
        SIM["delay_ms"] = max(args.delay_ms, 0.0)
    if args.jitter_ms is not None:
        SIM["jitter_ms"] = max(args.jitter_ms, 0.0)

    INFERENCE_EXECUTOR.submit(_load_raw_model, args.raw_threads).result()   # modeli çıkarımı yapacak iş parçacığında yükle
    print(f"[server] Yapay gecikme: delay={SIM['delay_ms']:.1f} ms, jitter={SIM['jitter_ms']:.1f} ms "
          f"(değiştirmek için /netem)")
    print(f"[server] http://{args.host}:{args.port} üzerinde başlatılıyor...")
    uvicorn.run(app, host=args.host, port=args.port)
