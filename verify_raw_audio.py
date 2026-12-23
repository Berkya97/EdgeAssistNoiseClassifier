"""Telefonun gönderdiği ham sesin sunucuda doğru çözüldüğünü denetler (ton testi ve pencere sürekliliği).

1. Ton dosyasını üret ve hoparlörden çal (440, 1000 ve 3000 Hz, onar saniye):
       python verify_raw_audio.py --make-tones tonlar.wav
2. Sunucuyu gelen sesi kaydederek başlat:  python server.py --dump-dir KLASOR
3. Telefonda Cloud modu + "Ham ses (CNN14)" ile kayıt al, tonları çal, kaydı durdur.
4. Denetle (OTURUM.pcm ile OTURUM.csv aynı klasörde olmalı):
       python verify_raw_audio.py KLASOR/OTURUM.pcm --tones 440,1000,3000 --out sonuc.json

Denetimler:
  - ton: 1 sn'lik pencerenin en güçlü frekansı, çalınan tona ±2 Hz yakın mı. Örnekleme hızı yanlış
    olsaydı (ör. 44,1 kHz yerine 16 kHz) tepe oranla kayar; bayt sırası yanlış olsaydı tek tepe kalmazdı.
  - süreklilik: pencerelerin kayıttaki yeri sıra numarasından bellidir (window_end); ortak bölümleri bit
    düzeyinde aynı olmalı. Uygulama sesi 1 024 örneklik parçalarla okuyup pencereyi parça sınırında
    kestiği için art arda iki pencerenin arası 3 072 ya da 4 096 örnektir (ortalaması 4 000).
    Sessiz pencereler gönderilmez; aradaki pencere eksikse ortak bölüm buna göre kısalır.
  - hız: pencere sayısı ile geçen süre uyuşuyor mu (kayıp ya da yinelenen örnek yok).

Yalnızca numpy gerekir.
"""
import argparse
import csv
import json
import wave
from pathlib import Path

import numpy as np

SR = 16000
WIN = 16000
STRIDE = 4000
CHUNK = 1024            # AudioRecorder.kt: readChunkSize
TOL_HZ = 2.0
TONE_SHARE = 0.5        # pencerenin enerjisinin en az bu kadarı tepede ise "tek ton" sayılır


def make_tones(path: Path, tones: list[float], seconds: float, sr: int = 48000) -> None:
    parts = []
    for f in tones:
        t = np.arange(int(seconds * sr)) / sr
        x = 0.5 * np.sin(2 * np.pi * f * t)
        ramp = int(0.02 * sr)
        x[:ramp] *= np.linspace(0, 1, ramp)
        x[-ramp:] *= np.linspace(1, 0, ramp)
        parts += [x, np.zeros(sr)]
    pcm = (np.concatenate(parts) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    print(f"{path}: {len(pcm) / sr:.0f} sn, {sr} Hz, tonlar {tones}")


def window_end(i):
    """i. pencerenin son örneğinin kayıttaki yeri: (i+1)*STRIDE dolduktan sonraki ilk parça sınırı."""
    return -(-(np.asarray(i) + 1) * STRIDE // CHUNK) * CHUNK


def peak(x: np.ndarray) -> tuple[float, float]:
    """(tepe frekansı Hz, tepenin çevresindeki ±5 Hz'in toplam enerjideki payı). 60 Hz altı yok sayılır."""
    s = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(len(x)))) ** 2
    s[: int(60 * len(x) / SR)] = 0
    k = int(s.argmax())
    if s.sum() <= 0 or k == 0 or k == len(s) - 1:
        return 0.0, 0.0
    a, b, c = np.log(s[k - 1: k + 2] + 1e-30)
    shift = 0.5 * (a - c) / (a - 2 * b + c)
    return (k + shift) * SR / len(x), float(s[max(0, k - 5): k + 6].sum() / s.sum())


def verify(pcm: Path, tones: list[float]) -> dict:
    W = np.fromfile(pcm, dtype="<i2")
    assert len(W) % WIN == 0, f"{pcm}: {len(W)} örnek, {WIN} katı değil"
    W = W.reshape(-1, WIN)
    with open(pcm.with_suffix(".csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ids = np.array([int(r["window_id"]) for r in rows])
    t = np.array([float(r["received"]) for r in rows])
    assert len(ids) == len(W), f"{len(ids)} satır, {len(W)} pencere"
    assert (np.diff(ids) > 0).all(), "pencere sıra numaraları artmıyor (dosyada birden çok kayıt olabilir)"

    gap = np.diff(ids)
    shift = np.diff(window_end(ids))
    pairs = np.flatnonzero(shift < WIN)                  # ortak bölümü olan çiftler
    same = [bool(np.array_equal(W[i][shift[i]:], W[i + 1][: WIN - shift[i]])) for i in pairs]

    peaks = [peak(w.astype(np.float64)) for w in W]
    hz = np.array([p[0] for p in peaks])
    share = np.array([p[1] for p in peaks])
    pure = share >= TONE_SHARE
    per_tone = {}
    explained = np.zeros(len(W), dtype=bool)
    for f in tones:
        m = pure & (np.abs(hz - f) <= max(20.0, 0.05 * f))          # bu tona ait sayılan pencereler (geniş aralık)
        explained |= m
        per_tone[f"{f:g}"] = {
            "windows": int(m.sum()),
            "median_hz": round(float(np.median(hz[m])), 3) if m.any() else None,
            "max_error_hz": round(float(np.abs(hz[m] - f).max()), 3) if m.any() else None,
            "ok": bool(m.any() and np.abs(hz[m] - f).max() <= TOL_HZ),
        }
    elapsed = t[-1] - t[0]
    expected = (ids[-1] - ids[0]) * STRIDE / SR
    rms = np.sqrt(((W.astype(np.float64) / 32768) ** 2).mean(axis=1))
    result = {
        "file": pcm.name,
        "windows": len(W),
        "window_id_range": [int(ids[0]), int(ids[-1])],
        "missing_window_ids": int((gap - 1).sum()),
        "overlap_pairs": len(pairs),
        "overlap_identical": int(sum(same)),
        "overlap_shift_samples": {str(k): int((shift[pairs] == k).sum()) for k in sorted(set(shift[pairs].tolist()))},
        "overlap_ok": bool(len(pairs) and all(same)),
        "seconds_by_windows": round(float(expected), 3),
        "seconds_by_clock": round(float(elapsed), 3),
        "rate_ratio": round(float(expected / elapsed), 5) if elapsed > 0 else None,
        "rate_ok": bool(elapsed > 0 and abs(expected - elapsed) <= max(0.5, 0.01 * elapsed)),
        "tones": per_tone,
        "other_pure_tone_windows": int((pure & ~explained).sum()),
        "other_pure_tone_hz": sorted({round(float(h), 1) for h in hz[pure & ~explained]})[:20],
        "pcm_min": int(W.min()), "pcm_max": int(W.max()),
        "rms_median": round(float(np.median(rms)), 6),
        "clipped_samples": int((np.abs(W.astype(np.int32)) >= 32767).sum()),
    }
    result["ok"] = bool(result["overlap_ok"] and result["rate_ok"] and all(v["ok"] for v in per_tone.values()))
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pcm", type=Path, nargs="?")
    ap.add_argument("--tones", default="", help="çalınan tonlar, Hz, virgülle")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--make-tones", type=Path, metavar="WAV")
    ap.add_argument("--seconds", type=float, default=10.0, help="ton başına süre (--make-tones)")
    a = ap.parse_args()
    tones = [float(x) for x in a.tones.split(",") if x]
    if a.make_tones:
        make_tones(a.make_tones, tones or [440.0, 1000.0, 3000.0], a.seconds)
        return
    if a.pcm is None:
        ap.error("pcm dosyası ya da --make-tones gerekli")
    r = verify(a.pcm, tones)
    text = json.dumps(r, ensure_ascii=False, indent=2)
    print(text)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    raise SystemExit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
