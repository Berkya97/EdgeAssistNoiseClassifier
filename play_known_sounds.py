"""Bilinen seslerle saha doğruluğu: UrbanSound8K Fold 10 kayıtlarını hoparlörden çalar ve programı yazar.

    python play_known_sounds.py --out olcum_loglari/2026-12-18_saha_edge --position "masa, hoparlöre 30 cm, ekran yukarı" \
        --volume 60 --per-class 10 --seed 1 --wait-recording

Betik programı hazırlar, telefonda kayıt başlamasını bekler (--wait-recording), çalar ve iki dosya yazar:
    program_<zaman>.csv   start_ms,end_ms,label,file,... (bilgisayar saati); analyze_logs.py --schedule bunu okur
    program_<zaman>.json  ses düzeyi, telefonun konumu, saat farkı, tohum, zamanlama denetimi
    program_<zaman>_zarf.npz  çalınan sesin 10 ms'lik RMS zarfı (analizde zaman hizalamasını denetlemek için)

Program
    - Her sınıftan --per-class kayıt. Her on kayıtlık blokta her sınıf bir kez, blok içi sıra rastgele:
      çalma yarıda kesilse de sınıflar dengeli kalır. Seçim ve sıra yalnızca --seed'e bağlıdır.
    - Sınıf içinde önce farklı kaynak kayıtlardan (fsID) birer tane alınır; aynı kaynaktan ikinci kayıt
      ancak kaynaklar bitince gelir.
    - Kayıtlar kendi düzeyleriyle çalınır (tek tek yükseltilmez); hepsine aynı --gain-db uygulanır.
    - Kayıtlar arasında --gap saniye sessizlik vardır (1 sn'lik pencere iki kayda birden değmesin).
    - Başta ve sonda 3 sn'lik aynı gürültü (label = _referans) çalınır: telefonun bu sıradaki RMS değeri,
      ses düzeyi ile konumun ölçümler arasında aynı kalıp kalmadığını gösterir. Doğruluğa katılmaz.

Zaman
    Ses tek kesintisiz akış olarak verilir. Her örneğin hoparlöre çıkış anı, ses kartının bildirdiği çıkış
    zamanlarından doğrusal uydurmayla bulunur (ses kartı saati ile bilgisayar saatinin kayması da böylece
    düzelir). Telefon - bilgisayar saat farkı çalmadan önce ve sonra adb ile ölçülür.

Windows ses düzeyi okunur ama değiştirilmez; --volume verilen değerle aynı değilse betik başlamaz.
"""
import argparse
import csv
import ctypes
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import warnings
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore", message="A NumPy version")     # SciPy sürüm uyarısı; yeniden örnekleme denetlendi

BASE = Path(__file__).resolve().parent
DATA = BASE / "UrbanSound8K"
SR = 48000
ENV_MS = 10
REF_LABEL = "_referans"
REF_SECONDS, REF_DBFS, REF_BAND = 3.0, -20.0, (300.0, 6000.0)
LEAD_SECONDS = 2.0                  # baştaki sessizlik ve referanstan sonraki boşluk
PHONE_METRICS = "/sdcard/Android/data/com.edgeassist.noiseclassifier/files/metrics"


# ---------------------------------------------------------------------------
# Saat
# ---------------------------------------------------------------------------
def wall_ms() -> float:
    """Bilgisayar saati (ms, Unix). Windows'ta time.time() 15,6 ms adımlıdır; burada hassas saat okunur."""
    if os.name != "nt":
        return time.time() * 1000.0
    ft = ctypes.c_ulonglong()
    ctypes.windll.kernel32.GetSystemTimePreciseAsFileTime(ctypes.byref(ft))
    return ft.value / 1e4 - 11644473600000.0


def find_adb() -> str:
    p = Path(os.environ.get("LOCALAPPDATA", "")) / "Android/Sdk/platform-tools/adb.exe"
    return str(p) if p.exists() else "adb"


def clock_offset(adb: list[str], n: int = 50) -> dict:
    """Telefon saati - bilgisayar saati (ms). Tek adb kabuğunda n kez sorulur, en kısa gidiş-dönüş alınır."""
    p = subprocess.Popen(adb + ["shell"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
    rows = []
    try:
        for _ in range(n):
            t0 = wall_ms()
            p.stdin.write(b"echo $EPOCHREALTIME\n")
            line = p.stdout.readline()
            t1 = wall_ms()
            if not line:
                raise RuntimeError("adb kabuğu yanıt vermedi (telefon bağlı mı?)")
            rows.append((t1 - t0, float(line.decode().strip().replace(",", ".")) * 1000.0 - (t0 + t1) / 2.0))
            time.sleep(0.02)
    finally:
        p.kill()
    rows.sort()
    return {"offset_ms": round(rows[0][1], 2), "max_error_ms": round(rows[0][0] / 2, 2), "n": n,
            "median_of_best_10_ms": round(float(np.median([r[1] for r in rows[:10]])), 2), "at_pc_ms": round(wall_ms())}


# ---------------------------------------------------------------------------
# Windows ses düzeyi (yalnızca okur)
# ---------------------------------------------------------------------------
VOLUME_PS = r"""
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume {
  int a(); int b(); int c(); int d();
  int SetMasterVolumeLevelScalar(float v, Guid g);
  int GetMasterVolumeLevel(out float db);
  int GetMasterVolumeLevelScalar(out float v);
  int e(); int f(); int g(); int h(); int i();
  int GetMute([MarshalAs(UnmanagedType.Bool)] out bool m);
}
[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice { int Activate(ref Guid id, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator { int x(); int GetDefaultAudioEndpoint(int flow, int role, out IMMDevice d); }
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator {}
public static class Vol { public static string Get() {
  var en = (IMMDeviceEnumerator)(new MMDeviceEnumerator()); IMMDevice d; Marshal.ThrowExceptionForHR(en.GetDefaultAudioEndpoint(0, 0, out d));
  var id = typeof(IAudioEndpointVolume).GUID; object o; Marshal.ThrowExceptionForHR(d.Activate(ref id, 23, IntPtr.Zero, out o));
  var v = (IAudioEndpointVolume)o; float s, db; bool m; v.GetMasterVolumeLevelScalar(out s); v.GetMasterVolumeLevel(out db); v.GetMute(out m);
  return string.Format(System.Globalization.CultureInfo.InvariantCulture, "{0} {1} {2}", s, db, m); } }
'@
[Vol]::Get()
"""


def windows_volume() -> dict:
    """Varsayılan çıkışın ses düzeyi: yüzde (Windows'un gösterdiği), dB ve sessize alma."""
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", VOLUME_PS], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip():
        raise RuntimeError("Windows ses düzeyi okunamadı: " + r.stderr.strip()[:300])
    s, db, mute = r.stdout.split()
    return {"percent": round(float(s) * 100), "db": round(float(db), 2), "muted": mute == "True"}


# ---------------------------------------------------------------------------
# Program
# ---------------------------------------------------------------------------
def choose_clips(fold: int, per_class: int, seed: int) -> list[dict]:
    with open(DATA / "metadata/UrbanSound8K.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if int(r["fold"]) == fold]
    rows.sort(key=lambda r: r["slice_file_name"])
    rng = np.random.default_rng(seed)
    chosen = {}
    for c in sorted({r["class"] for r in rows}):
        by_source: dict[str, list] = {}
        for r in rows:
            if r["class"] == c:
                by_source.setdefault(r["fsID"], []).append(r)
        for v in by_source.values():
            rng.shuffle(v)
        sources = [by_source[k] for k in rng.permutation(sorted(by_source))]
        order = [v[i] for i in range(max(map(len, sources))) for v in sources if i < len(v)]
        if len(order) < per_class:
            raise SystemExit(f"{c}: Fold {fold}'da {len(order)} kayıt var, {per_class} istendi")
        chosen[c] = order[:per_class]
    program = []
    for block in range(per_class):
        for c in rng.permutation(sorted(chosen)):
            program.append({"block": block, **chosen[c][block]})
    return program


def load_clip(name: str, fold: int) -> np.ndarray:
    import soundfile as sf
    from scipy.signal import resample_poly
    x, sr = sf.read(DATA / f"audio/fold{fold}/{name}", dtype="float64", always_2d=True)
    x = x.mean(axis=1)                                  # tek kanala indirme eğitimdekiyle aynı
    if sr != SR:
        g = np.gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g)
    return x


def reference_noise() -> np.ndarray:
    """Her ölçümde birebir aynı olan bant sınırlı gürültü."""
    n = int(REF_SECONDS * SR)
    s = np.fft.rfft(np.random.default_rng(0).standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    s[(f < REF_BAND[0]) | (f > REF_BAND[1])] = 0
    x = np.fft.irfft(s, n)
    return x / np.sqrt(np.mean(x ** 2)) * 10 ** (REF_DBFS / 20)


def build_program(clips: list[dict], fold: int, gap: float, gain_db: float, repeat: int):
    """Dönen: (float32 tek kanal ses, olaylar [start, end örnek], kırpılan örnek sayısı)."""
    parts, events, pos, clipped = [], [], 0, 0
    gain = 10 ** (gain_db / 20)

    def silence(sec):
        nonlocal pos
        parts.append(np.zeros(int(sec * SR), np.float32))
        pos += len(parts[-1])

    def sound(x, info):
        nonlocal pos, clipped
        clipped += int((np.abs(x) > 1).sum())
        parts.append(np.clip(x, -1, 1).astype(np.float32))
        events.append({"start": pos, "end": pos + len(x), **info})
        pos += len(x)

    ref = reference_noise()
    cache = {c["slice_file_name"]: load_clip(c["slice_file_name"], fold) * gain for c in clips}
    silence(LEAD_SECONDS)
    sound(ref, {"label": REF_LABEL, "file": "", "fsID": "", "salience": "", "block": "", "repeat": ""})
    silence(LEAD_SECONDS)
    for r in range(repeat):
        for c in clips:
            sound(cache[c["slice_file_name"]], {"label": c["class"], "file": c["slice_file_name"], "fsID": c["fsID"],
                                                "salience": c["salience"], "block": c["block"], "repeat": r})
            silence(gap)
    silence(max(0.0, LEAD_SECONDS - gap))
    sound(ref, {"label": REF_LABEL, "file": "", "fsID": "", "salience": "", "block": "", "repeat": ""})
    silence(LEAD_SECONDS)
    return np.concatenate(parts), events, clipped


def envelope(x: np.ndarray) -> np.ndarray:
    h = SR * ENV_MS // 1000
    n = len(x) // h
    return np.sqrt((x[: n * h].reshape(n, h).astype(np.float64) ** 2).mean(axis=1)).astype(np.float32)


# ---------------------------------------------------------------------------
# Çalma
# ---------------------------------------------------------------------------
def play(x: np.ndarray, device, silent: bool) -> dict:
    """Sesi çalar. Dönen: örnek -> bilgisayar saati doğrusu ve zamanlama denetimi."""
    import sounddevice as sd
    if device is None and os.name == "nt":
        wasapi = next((h for h in sd.query_hostapis() if "WASAPI" in h["name"]), None)
        device = wasapi["default_output_device"] if wasapi else None
    info = sd.query_devices(device, "output")
    pos, marks, underflows, stop = 0, [], [], False

    def callback(out, frames, t, status):
        nonlocal pos
        now = wall_ms()
        if status.output_underflow:
            underflows.append(pos)
        marks.append((pos, now + (t.outputBufferDacTime - t.currentTime) * 1000.0))
        chunk = x[pos: pos + frames]
        out[:] = 0
        if not silent:
            out[: len(chunk)] = chunk[:, None]
        pos += len(chunk)
        if stop or len(chunk) < frames:
            raise sd.CallbackStop

    if os.name == "nt":                                 # çalma sürerken bilgisayar uykuya geçmesin
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)   # ekran da açık kalsın: HDMI sesi ekranla birlikte kapanır
    interrupted = False
    kw = dict(samplerate=SR, device=device, channels=2, dtype="float32", latency="high", callback=callback)
    auto_convert = False
    try:
        sd.check_output_settings(device=device, channels=2, dtype="float32", samplerate=SR)
    except sd.PortAudioError:                           # ör. 8 kanallı HDMI çıkışı: iki kanalı ön sol/sağa Windows eşler
        kw["extra_settings"], auto_convert = sd.WasapiSettings(auto_convert=True), True
    try:
        with sd.OutputStream(**kw) as s:
            latency = s.latency
            try:
                while s.active:
                    time.sleep(0.1)
            except KeyboardInterrupt:
                interrupted, stop = True, True
                while s.active:
                    time.sleep(0.05)
    finally:
        if os.name == "nt":
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    n, w = np.array(marks, dtype=np.float64).T
    keep = np.arange(len(n)) >= min(5, len(n) // 4)     # ilk birkaç çağrıda çıkış zamanı henüz oturmamış olabilir
    b, a = np.polyfit(n[keep] - n[keep][0], w[keep], 1)
    a -= b * n[keep][0]
    resid = w[keep] - (a + b * n[keep])
    return {"start_ms": a, "ms_per_sample": b, "played": pos, "planned": len(x), "interrupted": interrupted,
            "ended_early": bool(pos < len(x) and not interrupted),      # akış kendiliğinden durdu (ör. HDMI aygıtı yeniden kuruldu)
            "device": info["name"], "device_channels": int(info["max_output_channels"]), "wasapi_auto_convert": auto_convert,
            "stream_latency_s": round(float(latency), 4),
            "clock_drift_ppm": round((b * SR / 1000.0 - 1) * 1e6, 1),
            "timing_residual_ms": {"p50": round(float(np.median(np.abs(resid))), 2), "max": round(float(np.abs(resid).max()), 2)},
            "underflows": len(underflows), "underflow_at_samples": underflows[:50]}


def wait_for_recording(adb: list[str], timeout_s: float = 900.0) -> str:
    """Telefonda yeni bir run_*.json oluşana kadar bekler (uygulama her kaydın başında yazar)."""
    def runs():
        r = subprocess.run(adb + ["shell", f"ls {PHONE_METRICS} 2>/dev/null | grep '^run_'"], capture_output=True, text=True)
        return set(r.stdout.split())
    before, t0 = runs(), time.time()
    print("Telefonda kaydı başlat; çalma kendiliğinden başlayacak...", flush=True)
    while time.time() - t0 < timeout_s:
        new = runs() - before
        if new:
            print(f"Kayıt görüldü: {sorted(new)[-1]}", flush=True)
            return sorted(new)[-1]
        time.sleep(1.0)
    raise SystemExit("Süre doldu: telefonda yeni kayıt görülmedi")


def output_device_name(device) -> str:
    import sounddevice as sd
    if device is None and os.name == "nt":
        wasapi = next((h for h in sd.query_hostapis() if "WASAPI" in h["name"]), None)
        device = wasapi["default_output_device"] if wasapi else None
    return sd.query_devices(device, "output")["name"]


SPEAKER_REQUIRED = ("brand", "model", "tv_volume")


def load_speaker(path, tv_volume=None, strict=True) -> dict:
    """Harici hoparlörün (ör. HDMI ile bağlı TV) kayda geçecek bilgisi. Eksik alan varsa ölçüm başlamaz."""
    sp = json.loads(Path(path).read_text(encoding="utf-8"))
    if tv_volume is not None:
        sp["tv_volume"] = tv_volume
    missing = [k for k in SPEAKER_REQUIRED if sp.get(k) in (None, "")]
    if strict and missing:
        raise SystemExit(f"{path}: eksik alan {missing}. TV'nin markası, modeli ve ses düzeyi sayısı yazılmadan ölçüm başlamaz "
                         "(ses düzeyi --tv-volume ile de verilebilir).")
    return sp


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="ölçüm klasörü")
    ap.add_argument("--position", help="telefonun konumu (ör. 'masa, hoparlöre 30 cm, ekran yukarı')")
    ap.add_argument("--volume", type=int, help="beklenen Windows ses düzeyi (%%); farklıysa başlamaz")
    ap.add_argument("--per-class", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--fold", type=int, default=10)
    ap.add_argument("--gap", type=float, default=1.5, help="kayıtlar arası sessizlik (sn, en az 1,2)")
    ap.add_argument("--gain-db", type=float, default=-3.0, help="tüm kayıtlara uygulanan ortak kazanç")
    ap.add_argument("--repeat", type=int, default=1, help="aynı sırayı art arda çalma sayısı (uzun ölçümler için)")
    ap.add_argument("--device", type=int, help="sounddevice aygıt numarası (varsayılan: Windows varsayılan çıkışı)")
    ap.add_argument("--wait-recording", action="store_true", help="telefonda kayıt başlayınca çal (adb)")
    ap.add_argument("--start-delay", type=float, default=3.0, help="kayıt görüldükten (ya da başlatıldıktan) sonra bekleme, sn")
    ap.add_argument("--serial", help="adb seri numarası (birden çok cihaz varsa)")
    ap.add_argument("--no-phone", action="store_true", help="adb kullanma (saat farkı ölçülmez)")
    ap.add_argument("--note", default="")
    ap.add_argument("--list", action="store_true", help="yalnızca programı göster, çalma")
    ap.add_argument("--silent-test", action="store_true", help="aygıta sessizlik ver (zamanlama denemesi)")
    ap.add_argument("--render", type=Path, help="çalmak yerine WAV yaz; zamanlar 0'dan başlar")
    ap.add_argument("--calibration", action="store_true", help="kayıtlar yerine kalibrasyon sinyalini çal (calibration_signal.py)")
    ap.add_argument("--speaker-file", type=Path, help="harici hoparlör bilgisi (JSON); aygıt adı ve Windows ses düzeyi buna göre denetlenir")
    ap.add_argument("--tv-volume", type=int, help="TV'nin ses düzeyi sayısı (hoparlör dosyasındakinin yerine geçer)")
    a = ap.parse_args()
    if a.gap < 1.2:
        ap.error("--gap en az 1,2 sn olmalı: 1 sn'lik pencere iki kayda birden değmemeli")
    real = not (a.list or a.silent_test or a.render)
    if real and (not a.position or a.volume is None):
        ap.error("--position ve --volume gerekli (her ölçümde aynı olmalı ve kayda geçmeli)")

    speaker = load_speaker(a.speaker_file, a.tv_volume, strict=real) if a.speaker_file else None
    if real and speaker and speaker.get("windows_volume") is not None and speaker["windows_volume"] != a.volume:
        ap.error(f"--volume {a.volume}, hoparlör dosyasında Windows ses düzeyi %{speaker['windows_volume']}")
    if a.calibration:
        import calibration_signal as cal
        clips, sources = [], {}
        x, events, clipped = cal.build(reference_noise(), REF_LABEL)
        print(f"Kalibrasyon sinyali, {len(x) / SR:.0f} sn; kırpılan örnek {clipped}")
    else:
        clips = choose_clips(a.fold, a.per_class, a.seed)
        x, events, clipped = build_program(clips, a.fold, a.gap, a.gain_db, a.repeat)
        sources = {c: len({k["fsID"] for k in clips if k["class"] == c}) for c in sorted({k["class"] for k in clips})}
        short = sum(e["end"] - e["start"] < SR for e in events if e["label"] != REF_LABEL)
        print(f"{len(clips)} kayıt x {a.repeat}, {len(x) / SR / 60:.1f} dk; 1 sn'den kısa {short}; kırpılan örnek {clipped}")
        print("sınıf başına farklı kaynak:", ", ".join(f"{k} {v}" for k, v in sources.items()))
    if a.list:
        for e in events:
            print(f"{e['start'] / SR:8.2f} {e['end'] / SR:8.2f}  {e['label']:17s} {e['file']}")
        return

    a.out.mkdir(parents=True, exist_ok=True)
    adb = [find_adb()] + (["-s", a.serial] if a.serial else ["-d"])
    use_phone = not (a.no_phone or a.render)
    volume = windows_volume() if os.name == "nt" and not a.render else None
    if real and volume and (volume["percent"] != a.volume or volume["muted"]):
        raise SystemExit(f"Windows ses düzeyi %{volume['percent']}{' (sessizde)' if volume['muted'] else ''}, "
                         f"beklenen %{a.volume}. Ses düzeyini ayarlayıp yeniden başlat.")
    if not a.render:
        dev_name = output_device_name(a.device)
        print(f"Çıkış aygıtı: {dev_name}")
        want = (speaker or {}).get("windows_device")
        if want and want not in dev_name and not a.silent_test:
            raise SystemExit(f"Çıkış aygıtı '{dev_name}', hoparlör dosyasında '{want}' bekleniyor. Windows'ta varsayılan çıkışı değiştir.")
    before = clock_offset(adb) if use_phone else None
    if before:
        print(f"Saat farkı (telefon - bilgisayar): {before['offset_ms']} ms (en çok ±{before['max_error_ms']} ms)")
    run_file = wait_for_recording(adb) if a.wait_recording and use_phone else None
    if not a.render:
        time.sleep(a.start_delay)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = a.out / f"program_{stamp}"
    if a.render:
        with wave.open(str(a.render), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
            w.writeframes((x * 32767).astype("<i2").tobytes())
        t = {"start_ms": 0.0, "ms_per_sample": 1000.0 / SR, "played": len(x), "interrupted": False, "rendered": str(a.render)}
    else:
        print("Çalıyor..." if not a.silent_test else "Sessiz deneme...", flush=True)
        t = play(x, a.device, a.silent_test)
    after, after_error = None, None
    if use_phone:
        try:
            after = clock_offset(adb)
        except Exception as e:                          # program yine de yazılsın
            after_error = str(e)
    volume_after = windows_volume() if volume else None

    done = [e for e in events if e["end"] <= t["played"]]
    with open(f"{base}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["start_ms", "end_ms", "label", "file", "fsID", "salience", "block", "repeat"])
        for e in done:
            w.writerow([f"{t['start_ms'] + e['start'] * t['ms_per_sample']:.1f}", f"{t['start_ms'] + e['end'] * t['ms_per_sample']:.1f}",
                        e["label"], e["file"], e["fsID"], e["salience"], e["block"], e["repeat"]])
    np.savez_compressed(f"{base}_zarf.npz", rms=envelope(x[: t["played"]]), start_ms=t["start_ms"],
                        step_ms=t["ms_per_sample"] * SR * ENV_MS / 1000.0)
    offsets = [o["offset_ms"] for o in (before, after) if o]
    info = {
        "program": f"{base.name}.csv", "position": a.position, "volume": volume, "volume_after": volume_after,
        "note": a.note, "silent_test": a.silent_test, "calibration": a.calibration, "speaker": speaker,
        "seed": a.seed, "fold": a.fold, "per_class": a.per_class, "repeat": a.repeat, "gap_s": a.gap, "gain_db": a.gain_db,
        "clips_planned": len(clips) * a.repeat, "clips_played": sum(e["label"] != REF_LABEL for e in done),
        "sources_per_class": sources, "audio_sha256": hashlib.sha256(x.tobytes()).hexdigest(), "clipped_samples": clipped,
        "phone_run_file": run_file,
        "clock_offset_ms": round(float(np.mean(offsets)), 2) if offsets else None,
        "clock_before": before, "clock_after": after, "clock_after_error": after_error,
        "playback": {k: (round(v, 8) if isinstance(v, float) else v) for k, v in t.items()},
        "computer": platform.node(), "command": sys.argv[1:],
    }
    Path(f"{base}.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    what = "kalibrasyon sinyali çalındı" if a.calibration else f"{info['clips_played']} kayıt çalındı"
    print(f"Bitti: {what}{' (yarıda kesildi)' if t['interrupted'] or t.get('ended_early') else ''}. Telefonda kaydı durdurabilirsin.")
    print(f"{base}.csv")
    if t.get("ended_early"):
        print(f"UYARI: çalma {t['played'] / SR:.1f}. saniyede kendiliğinden durdu ({len(x) / SR:.0f} sn olmalıydı); ses aygıtı kapanmış "
              "ya da yeniden kurulmuş olabilir. Bu kayıt eksik, yinelenmeli.")
    if t.get("underflows"):
        print(f"UYARI: ses akışı {t['underflows']} kez boş kaldı; programdaki zamanlar kaymış olabilir.")
    if volume_after and volume_after != volume:
        print(f"UYARI: ses düzeyi çalma sırasında değişti: {volume} -> {volume_after}")
    if before and after and abs(after["offset_ms"] - before["offset_ms"]) > 50:
        print(f"UYARI: saat farkı çalma sırasında {after['offset_ms'] - before['offset_ms']:.0f} ms değişti")


if __name__ == "__main__":
    main()
