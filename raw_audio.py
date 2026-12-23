"""
Ham ses (PCM16) çözme ve pencere başına RMS eşitleme: sunucu modelinin (CNN14) girdi hattı.

server.py ve eval_server_rms.py aynı işlevleri kullanır; böylece 10 katta ölçülen ön işleme ile sunucuda
çalışan ön işleme aynı koddur. Tanım ve sabitler: on_egitimli_denemeleri_server/ON_KAYIT.md,
"Pencere başına RMS eşitleme" bölümü (16 Aralık 2026; eşitlemeli test sonuçları görülmeden yazıldı).

Yalnızca numpy kullanır (TensorFlow ya da PyTorch içe aktarmaz).
"""

import numpy as np

SR = 16000
WIN = 16000                       # 1 sn
PCM_BYTES = 2 * WIN               # 16 bit, tek kanal, little-endian
PCM_SCALE = 32768.0               # uygulamadaki AudioRecorder ile aynı bölen

# Kazanç sınırı: RMS bu değerin altındaysa kazanç hedef / RMS_FLOOR değerinde kalır. Değer, uygulamanın
# sessizlik kapısı eşiğiyle aynıdır (RMS < 0,0003 olan pencereler telefondan hiç gönderilmez).
RMS_FLOOR = 3e-4


def decode_pcm16(body: bytes) -> np.ndarray:
    """32 000 baytlık little-endian PCM16 gövde -> int16 dizi (16 000)."""
    if len(body) != PCM_BYTES:
        raise ValueError(f"gövde {len(body)} bayt; beklenen {PCM_BYTES} (1 sn, 16 kHz, 16 bit, tek kanal)")
    return np.frombuffer(body, dtype="<i2")


def to_float(pcm: np.ndarray) -> np.ndarray:
    """int16 -> float32, [-1, 1). 1/32768 ikinin kuvveti olduğu için dönüşüm kayıpsızdır."""
    return pcm.astype(np.float32) / np.float32(PCM_SCALE)


def quantize_pcm16(x: np.ndarray) -> np.ndarray:
    """float -> int16: en yakın tam sayıya yuvarlama, sınırlarda kırpma (telefonun gönderdiği biçim)."""
    return np.clip(np.round(np.asarray(x, dtype=np.float64) * PCM_SCALE), -32768, 32767).astype("<i2")


def window_rms(x: np.ndarray) -> np.ndarray:
    """Son eksen üzerinde karekök ortalama kare (float64). Ortalama (DC) çıkarılmaz: uygulamadaki sessizlik
    kapısının RMS tanımıyla aynı."""
    x = np.asarray(x, dtype=np.float64)
    return np.sqrt(np.mean(x * x, axis=-1))


def rms_gain(rms, target: float, floor: float = RMS_FLOOR):
    return target / np.maximum(rms, floor)


def rms_normalize(x: np.ndarray, target: float, floor: float = RMS_FLOOR):
    """Her pencereyi (son eksen) hedef RMS'e getirir. Dönen: (float32 dizi, rms, kazanç). Sonuç kırpılmaz."""
    rms = window_rms(x)
    gain = rms_gain(rms, target, floor)
    y = np.asarray(x, dtype=np.float32) * np.asarray(gain, dtype=np.float32)[..., None]
    return y, rms, gain
