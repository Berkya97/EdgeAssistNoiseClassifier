"""Kalibrasyon sinyali: hoparlör -> oda -> telefon zincirini ölçmek için, yaklaşık 2 dakika.

Ölçüm kayıtlarından ÖNCE, aynı hoparlör, ses düzeyi ve konumla bir kez çalınır (Cloud modu, sunucu --dump-dir ile).
Sinyal tümüyle yapaydır; UrbanSound8K'dan hiçbir kayıt içermez, yani ayar yaparken test katına bakılmış olmaz.

Bölümler ve ölçtükleri (analyze_calibration.py):
    _referans         ölçümlerdeki 3 sn'lik referans gürültü (başta ve sonda): düzey ölçümlerle karşılaştırılır
    _kal_vurus        8 kısa cıvıltı (başta ve sonda): çalma anı ile telefona varış arasındaki gecikme (HDMI + TV + yol)
    _kal_supurme      50 Hz -> 7,8 kHz üstel süpürme, iki kez: frekans yanıtı ve harmonik bozulma
    _kal_pembe        pembe gürültü, -50 ... -16 dBFS basamakları ve sonda yeniden -40: düzey doğrusallığı (sıkıştırma, AGC)
    _kal_ton          100, 200, 440, 1000, 3000 Hz tonları; 10 sn'lik 1 kHz; düşük düzeyde 1 kHz: bozulma, zamanla kazanç değişimi
    _kal_sessizlik    3 sn sessizlik: ortam gürültüsü

Dönen olayların "file" alanı bölümün parametrelerini taşır (ör. "db=-20" ya da "f=1000;db=-12").
"""
import numpy as np

SR = 48000
BURST_MS = 50
BURST_BAND = (800.0, 6000.0)
BURST_DB = -6.0
BURSTS = 8
SWEEP = {"f0": 50.0, "f1": 7800.0, "seconds": 12.0, "db": -12.0}
PINK_BAND = (50.0, 8000.0)
PINK_STEPS_DB = [-50.0, -40.0, -30.0, -20.0, -16.0, -40.0]      # RMS; sondaki -40 yüksek düzeyden sonra kazancın geri dönüşü için
PINK_SECONDS = 4.0
TONES_HZ = [100.0, 200.0, 440.0, 1000.0, 3000.0]
TONE_DB = -12.0
TONE_SECONDS = 3.0
LONG_TONE = {"f": 1000.0, "seconds": 10.0, "db": -12.0}
LOW_TONE = {"f": 1000.0, "seconds": 3.0, "db": -32.0}
SILENCE_SECONDS = 3.0


def _fade(x: np.ndarray, ms: float = 20.0) -> np.ndarray:
    n = int(ms * SR / 1000)
    x = x.copy()
    x[:n] *= np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    return x


def sweep_frequency(t, f0=SWEEP["f0"], f1=SWEEP["f1"], seconds=SWEEP["seconds"]):
    """Süpürmenin t anındaki (sn) anlık frekansı."""
    return f0 * np.exp(np.asarray(t, dtype=float) / seconds * np.log(f1 / f0))


def sweep(f0=SWEEP["f0"], f1=SWEEP["f1"], seconds=SWEEP["seconds"], db=SWEEP["db"]) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    k = np.log(f1 / f0)
    return _fade(10 ** (db / 20) * np.sin(2 * np.pi * f0 * seconds / k * (np.exp(t / seconds * k) - 1)))


def burst() -> np.ndarray:
    """Kısa doğrusal cıvıltı; kendi ilintisi tek ve dar tepelidir."""
    n = int(BURST_MS * SR / 1000)
    t = np.arange(n) / SR
    f0, f1 = BURST_BAND
    ph = 2 * np.pi * (f0 * t + (f1 - f0) / (2 * BURST_MS / 1000) * t ** 2)
    return 10 ** (BURST_DB / 20) * np.sin(ph) * np.hanning(n)


def burst_gaps(seed: int) -> list:
    """Vuruşlar arası sessizlik (sn); düzensiz, böylece dizinin ilintisinde yan tepe kalmaz."""
    return [float(v) for v in np.random.default_rng(seed).uniform(0.45, 0.80, BURSTS)]


def pink(seconds: float, db_rms: float, seed: int) -> np.ndarray:
    n = int(seconds * SR)
    s = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    s[(f < PINK_BAND[0]) | (f > PINK_BAND[1])] = 0
    s[1:] /= np.sqrt(f[1:])
    x = np.fft.irfft(s, n)
    return _fade(x / np.sqrt(np.mean(x ** 2)) * 10 ** (db_rms / 20))


def tone(f: float, seconds: float, db: float) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    return _fade(10 ** (db / 20) * np.sin(2 * np.pi * f * t))


def build(reference: np.ndarray, ref_label: str = "_referans"):
    """Dönen: (float32 tek kanal ses, olaylar [start, end örnek, label, file], kırpılan örnek sayısı)."""
    parts, events, pos, clipped = [], [], 0, 0

    def silence(sec):
        nonlocal pos
        parts.append(np.zeros(int(sec * SR), np.float32))
        pos += len(parts[-1])

    def sound(x, label, params=""):
        nonlocal pos, clipped
        clipped += int((np.abs(x) > 1).sum())
        parts.append(np.clip(x, -1, 1).astype(np.float32))
        events.append({"start": pos, "end": pos + len(x), "label": label, "file": params, "fsID": "", "salience": "", "block": "", "repeat": ""})
        pos += len(x)

    def bursts(seed):
        b = burst()
        for g in burst_gaps(seed):
            sound(b, "_kal_vurus", f"db={BURST_DB:g}")
            silence(g)

    silence(2.0)
    sound(reference, ref_label)
    silence(1.5)
    bursts(1)
    silence(1.5)
    for _ in range(2):
        sound(sweep(), "_kal_supurme", f"f0={SWEEP['f0']:g};f1={SWEEP['f1']:g};db={SWEEP['db']:g}")
        silence(2.0)
    for i, db in enumerate(PINK_STEPS_DB):
        sound(pink(PINK_SECONDS, db, 100 + i), "_kal_pembe", f"db={db:g}")
        silence(1.5)
    for f in TONES_HZ:
        sound(tone(f, TONE_SECONDS, TONE_DB), "_kal_ton", f"f={f:g};db={TONE_DB:g}")
        silence(1.0)
    sound(tone(LONG_TONE["f"], LONG_TONE["seconds"], LONG_TONE["db"]), "_kal_ton", f"f={LONG_TONE['f']:g};db={LONG_TONE['db']:g};uzun=1")
    silence(1.0)
    sound(tone(LOW_TONE["f"], LOW_TONE["seconds"], LOW_TONE["db"]), "_kal_ton", f"f={LOW_TONE['f']:g};db={LOW_TONE['db']:g}")
    silence(1.0)
    events.append({"start": pos, "end": pos + int(SILENCE_SECONDS * SR), "label": "_kal_sessizlik", "file": "", "fsID": "", "salience": "",
                   "block": "", "repeat": ""})
    silence(SILENCE_SECONDS)
    silence(1.0)
    bursts(2)
    silence(1.0)
    sound(reference, ref_label)
    silence(2.0)
    return np.concatenate(parts), events, clipped


def params(e: dict) -> dict:
    """Olayın "file" alanındaki parametreler."""
    return {k: float(v) for k, v in (p.split("=") for p in str(e.get("file") or "").split(";") if "=" in p)}
