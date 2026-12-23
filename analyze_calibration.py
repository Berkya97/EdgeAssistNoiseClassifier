"""Kalibrasyon kaydının analizi: hoparlör -> oda -> telefon zincirinin gecikmesi, frekans yanıtı ve doğrusallığı.

    python analyze_calibration.py olcum_loglari/<tarih>_<senaryo>/cloud_<oturum> [--distance-cm 100] [--baseline-ms 70]

Girdi (run_measurement.py --calibration --dump-dir ... çıktısı):
    program_*.json / .csv           çalınan kalibrasyon sinyalinin bilgisayar saatindeki zamanları, saat farkı
    telefon/inference_log_*.csv     pencere zamanları ve pencere RMS değerleri (sessiz pencereler dahil)
    ses/<oturum>.pcm / .csv         telefonun sunucuya gönderdiği ham ses (sessiz pencereler gönderilmez)

Ölçülenler:
    gecikme       kısa cıvıltıların çalma anı ile telefona varışı arasındaki süre (başta ve sonda sekizer vuruş).
                  Çalma anı Windows'un sesi aygıta verdiği andır; kalan süre HDMI + TV işlemesi, havadaki yol ve
                  telefonun giriş gecikmesidir. Laptop hoparlöründe aynı süre yaklaşık 70 ms ölçüldü (--baseline-ms).
    frekans       üstel süpürmeden, kare kare: telefondaki temel bileşen gücü / çalınan güç; 2. ve 3. harmonik oranı
    doğrusallık   pembe gürültü basamakları: telefondaki düzey çalınan düzeyle 1'e 1 mi değişiyor (sıkıştırma, AGC)
    tonlar        düzeyin zamanla değişimi (yavaş kazanç ayarı) ve harmonik bozulma
    düzey         referans gürültü (ölçümlerle karşılaştırmak için), ortam gürültüsü, kırpılma

Çıktı (<klasör>/kalibrasyon/): kalibrasyon.json, yanit.csv, ozet.md, fig_kalibrasyon.png/pdf
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import calibration_signal as cal
import verify_raw_audio as vra

BASE = Path(__file__).resolve().parent
SR = 16000
NFFT, HOP = 4096, 512
GRID = 50.0 * 2 ** (np.arange(0, 44) / 6)                                   # 1/6 oktav, 50 Hz - 7,2 kHz
BAND_EDGES = [0, 177, 250, 354, 500, 707, 1000, 1414, 2000, 2828, 4000, 5657, 8000]   # diagnose_field_drop.py ile aynı
LAPTOP_RESPONSE = BASE / "analiz_ciktilari" / "saha_dusus_teshisi" / "frekans_yaniti.json"


def db(p):
    return 10 * np.log10(np.maximum(p, 1e-20))


# ---------------------------------------------------------------------------
# Girdi
# ---------------------------------------------------------------------------
def load_stream(folder: Path):
    """Ham ses pencerelerinden kesintisiz akış. Dönen: x, have (örnek gönderildi mi), E0 (akışın 0. örneğinin yeri), bilgi."""
    pcm_path = next((folder / "ses").glob("*.pcm"))
    raw = np.frombuffer(pcm_path.read_bytes(), "<i2").reshape(-1, SR)
    ids = np.array([int(r["window_id"]) for r in csv.DictReader(open(pcm_path.with_suffix(".csv"), encoding="utf-8"))])
    assert len(ids) == len(raw), "ses dosyası ile dizin uyuşmuyor"
    end = vra.window_end(ids).astype(int)
    e0 = int(end.min()) - SR
    x, have, mism = np.zeros(end.max() - e0), np.zeros(end.max() - e0, bool), 0
    for w, e in zip(raw, end - e0):
        seg = w.astype(np.float64) / 32768
        old = have[e - SR:e]
        mism += int((x[e - SR:e][old] != seg[old]).sum())
        x[e - SR:e], have[e - SR:e] = seg, True
    return x, have, e0, {"windows": int(len(ids)), "seconds_with_audio": round(float(have.sum() / SR), 1),
                         "overlap_mismatch_samples": mism, "clipped_samples": int((np.abs(raw) >= 32760).sum()),
                         "peak_dbfs": round(float(20 * np.log10(np.abs(raw).max() / 32768 + 1e-9)), 1)}


def load_run(folder: Path):
    import analyze_logs as al
    prog = json.loads(next(folder.glob("program_*.json")).read_text(encoding="utf-8"))
    sched = list(csv.DictReader(open(folder / prog["program"], encoding="utf-8")))
    d = al.load_log(next((folder / "telefon").glob("inference_log_*.csv")))
    env = dict(np.load(next(folder.glob("program_*_zarf.npz"))))
    return prog, sched, d, env


def timeline(d):
    """Akıştaki yer E (örnek) -> telefon saati (ms): t = a + b E. Zaman damgalarındaki sapmalara karşı dayanıklı doğru."""
    import analyze_logs as al
    E = vra.window_end(d["window_index"].astype(int).values).astype(float)
    t = al.window_end_ms(d)
    keep = np.isfinite(t)
    b = 1000.0 / SR
    a = float(np.median(t[keep] - b * E[keep]))
    for _ in range(4):
        res = t - (a + b * E)
        mad = 1.4826 * np.median(np.abs(res[keep] - np.median(res[keep])))
        keep = np.isfinite(t) & (np.abs(res - np.median(res[keep])) <= max(3 * mad, 3.0))
        b, a = np.polyfit(E[keep], t[keep], 1)
    res = t[keep] - (a + b * E[keep])
    return a, b, {"windows_used": int(keep.sum()), "windows": int(len(t)), "rate_ppm": round((b * SR / 1000 - 1) * 1e6, 1),
                  "residual_ms_p50": round(float(np.median(np.abs(res))), 2), "residual_ms_p95": round(float(np.percentile(np.abs(res), 95)), 2)}


# ---------------------------------------------------------------------------
# Gecikme
# ---------------------------------------------------------------------------
def _peak(c):
    """İlinti zarfının tepesi, örnek altı çözünürlükle."""
    from scipy.signal import hilbert
    e = np.abs(hilbert(c))
    k = int(np.argmax(e))
    if 0 < k < len(e) - 1:
        y0, y1, y2 = e[k - 1:k + 2]
        k = k + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-30)
    return float(k), float(e.max() / (np.median(e) + 1e-30))


def _cut(x, a, n):
    """x[a:a+n]; dışarıda kalan kısım sıfır."""
    out = np.zeros(n)
    lo, hi = max(a, 0), min(a + n, len(x))
    if hi > lo:
        out[lo - a:hi - a] = x[lo:hi]
    return out


def measure_lag(x, src, events, pos, ms_per_sample):
    """Vuruş dizileri: önce dizinin tümüyle kaba gecikme (-0,2 ... +1,5 sn), sonra vuruş vuruş ince gecikme."""
    from scipy.signal import fftconvolve
    bursts = [e for e in events if e["label"] == "_kal_vurus"]
    blocks = [bursts[i:i + cal.BURSTS] for i in range(0, len(bursts), cal.BURSTS)]
    out, per = [], []
    for bi, blk in enumerate(blocks):
        s0, s1 = blk[0]["s16"][0], blk[-1]["s16"][1]
        tpl = src[s0:s1]
        p0 = pos(blk[0]["start"])
        pre, post = int(0.2 * SR), int(1.5 * SR)
        seg = _cut(x, int(round(p0)) - pre, len(tpl) + pre + post)
        k, sharp = _peak(fftconvolve(seg, tpl[::-1], mode="valid"))
        coarse = k - pre + (int(round(p0)) - p0)                       # örnek
        lags = []
        for e in blk:
            tb = src[e["s16"][0]:e["s16"][1]]
            pe = pos(e["start"]) + coarse
            w = int(0.02 * SR)
            sg = _cut(x, int(round(pe)) - w, len(tb) + 2 * w)
            kk, sh = _peak(fftconvolve(sg, tb[::-1], mode="valid"))
            if sh > 4:
                lags.append((coarse + kk - w + (int(round(pe)) - pe)) * ms_per_sample)
        per += lags
        out.append({"block": "baş" if bi == 0 else "son", "bursts_found": len(lags), "train_peak_to_median": round(sharp, 1),
                    "lag_ms_median": round(float(np.median(lags)), 2) if lags else None,
                    "lag_ms_sd": round(float(np.std(lags)), 2) if len(lags) > 1 else None})
    return (float(np.median(per)) if per else np.nan), out, per


# ---------------------------------------------------------------------------
# Frekans yanıtı
# ---------------------------------------------------------------------------
def noise_psd(x, have, quiet):
    win = np.hanning(NFFT)
    ok = have & quiet
    fr = [np.abs(np.fft.rfft(x[o:o + NFFT] * win)) ** 2 for o in range(0, len(x) - NFFT, HOP) if ok[o:o + NFFT].all()]
    return (np.median(fr, axis=0) if fr else None), len(fr)


def sweep_response(src_seg, rec_seg, have_seg, noise):
    """Süpürmede kare kare: temel bileşenin kazancı ve 2., 3. harmoniğin temele oranı."""
    win = np.hanning(NFFT)
    f = np.fft.rfftfreq(NFFT, 1 / SR)
    rows = []
    for o in range(0, len(src_seg) - NFFT + 1, HOP):
        if not have_seg[o:o + NFFT].all():
            continue
        fa, fb = cal.sweep_frequency([o / SR, (o + NFFT) / SR])
        S, R = np.abs(np.fft.rfft(src_seg[o:o + NFFT] * win)) ** 2, np.abs(np.fft.rfft(rec_seg[o:o + NFFT] * win)) ** 2
        band = (f >= fa / 1.1) & (f <= fb * 1.1)
        ps, pr = S[band].sum(), R[band].sum()
        pn = noise[band].sum() if noise is not None else 0.0
        h = []
        for k in (2, 3):
            bk = (f >= k * fa / 1.05) & (f <= k * fb * 1.05)
            nk = noise[bk].sum() if noise is not None else 0.0
            h.append(db(max(R[bk].sum() - nk, 0.0) / pr) if k * fb * 1.05 < 7600 and R[bk].sum() > 2 * nk else np.nan)
        rows.append((np.sqrt(fa * fb), db(max(pr - pn, 0.0) / ps), h[0], h[1], pr > 4 * pn))
    return np.array(rows, dtype=float).reshape(-1, 5)


def on_grid(fc, v, ok=None):
    out = np.full(len(GRID), np.nan)
    for i, g in enumerate(GRID):
        m = (fc >= g / 2 ** (1 / 12)) & (fc < g * 2 ** (1 / 12)) & np.isfinite(v) & (ok if ok is not None else True)
        if m.any():
            out[i] = np.median(v[m])
    return out


def pink_response(src_seg, rec_seg, noise):
    from scipy.signal import welch
    f, ps = welch(src_seg, SR, nperseg=NFFT)
    _, pr = welch(rec_seg, SR, nperseg=NFFT)
    if noise is not None:                                               # aynı ölçekte gürültü: welch yoğunluk verir, noise kare başına güç
        pr = np.maximum(pr - noise / (SR * (np.hanning(NFFT) ** 2).sum()) * 2, 0)
    g = np.full(len(GRID), np.nan)
    for i, c in enumerate(GRID):
        m = (f >= c / 2 ** (1 / 12)) & (f < c * 2 ** (1 / 12))
        if m.any() and ps[m].sum() > 0:
            g[i] = db(pr[m].sum() / ps[m].sum())
    return g


def band_table(fc, gain, ok):
    out = []
    for lo, hi in zip(BAND_EDGES[:-1], BAND_EDGES[1:]):
        m = (fc >= lo) & (fc < hi) & ok & np.isfinite(gain)
        out.append(round(float(db(np.mean(10 ** (gain[m] / 10)))), 2) if m.sum() >= 2 else None)
    return out


# ---------------------------------------------------------------------------
# Tonlar
# ---------------------------------------------------------------------------
def tone_track(rec, have, f0):
    n, hop = 4000, 2000
    w = np.hanning(n)
    t = np.arange(n) / SR
    amp, hh = [], {2: [], 3: []}
    for o in range(0, len(rec) - n + 1, hop):
        if not have[o:o + n].all():
            continue
        a = abs(np.sum(rec[o:o + n] * w * np.exp(-2j * np.pi * f0 * t))) * 2 / w.sum()
        amp.append(a)
        for k in (2, 3):
            if k * f0 < 7600:
                hh[k].append(abs(np.sum(rec[o:o + n] * w * np.exp(-2j * np.pi * k * f0 * t))) * 2 / w.sum() / (a + 1e-12))
    if len(amp) < 4:
        return None
    lv = 20 * np.log10(np.array(amp) + 1e-12)
    core = lv[1:-1]                                                     # baş ve sondaki geçiş kareleri hariç
    return {"frames": len(lv), "level_db_median": round(float(np.median(core)), 2), "level_db_min": round(float(core.min()), 2),
            "level_db_max": round(float(core.max()), 2), "drift_db_last_minus_first_second": round(float(np.median(core[-7:]) - np.median(core[:7])), 2)
            if len(core) >= 16 else None, "largest_step_db": round(float(np.abs(np.diff(core)).max()), 2),
            "h2_db": round(float(20 * np.log10(np.median(hh[2]) + 1e-12)), 1) if hh[2] else None,
            "h3_db": round(float(20 * np.log10(np.median(hh[3]) + 1e-12)), 1) if hh[3] else None}


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--distance-cm", type=float, help="hoparlör ile telefon arası uzaklık (havadaki yol süresini ayırmak için)")
    ap.add_argument("--baseline-ms", type=float, default=70.0,
                    help="laptop hoparlöründe aynı yöntemle ölçülen gecikme (7.1 kayıtlarında zarf hizalamasıyla 65-75 ms)")
    a = ap.parse_args()
    import analyze_logs as al
    import play_known_sounds as pks
    from scipy.signal import resample_poly

    prog, sched, d, env = load_run(a.folder)
    if not prog.get("calibration"):
        raise SystemExit("Bu klasördeki program kalibrasyon sinyali değil")
    x48, events, _ = cal.build(pks.reference_noise(), pks.REF_LABEL)
    if hashlib.sha256(x48.tobytes()).hexdigest() != prog["audio_sha256"]:
        raise SystemExit("Kalibrasyon sinyali yeniden üretilemedi (calibration_signal.py değişmiş)")
    src = resample_poly(x48.astype(np.float64), 1, 3)
    for e in events:
        e["s16"] = (int(round(e["start"] / 3)), int(round(e["end"] / 3)))
    warnings = []
    pb = prog["playback"]
    if pb.get("ended_early") or pb.get("interrupted") or pb["played"] < len(x48):
        warnings.append(f"çalma tamamlanmadı ({pb['played'] / cal.SR:.1f} / {len(x48) / cal.SR:.0f} sn); sonraki bölümler eksik")
    events = [e for e in events if e["end"] <= pb["played"]]

    x, have, e0, stream_info = load_stream(a.folder)
    ta, tb, tl_info = timeline(d)
    offset = prog["clock_offset_ms"]

    def pos0(n48):
        """Program örneği -> akıştaki yer (gecikme 0 iken)."""
        return (pb["start_ms"] + n48 * pb["ms_per_sample"] + offset - ta) / tb - e0

    lag_ms, lag_blocks, lag_all = measure_lag(x, src, events, pos0, tb)
    w_end_pc = al.window_end_ms(d) - offset
    env_lag, env_corr = al.align(w_end_pc, d["rms"].values.astype(float), env)
    if not np.isfinite(lag_ms):
        warnings.append("vuruşlar bulunamadı; gecikme için zarf hizalaması kullanıldı")
        lag_ms = env_lag
    shift = lag_ms / tb

    def seg(e, skip0=0.0, skip1=0.0):
        """Olayın telefondaki karşılığı: (çalınan, kaydedilen, var mı)."""
        p = int(round(pos0(e["start"]) + shift))
        i0, i1 = int(skip0 * SR), (e["s16"][1] - e["s16"][0]) - int(skip1 * SR)
        s = src[e["s16"][0] + i0:e["s16"][0] + i1]
        return s, _cut(x, p + i0, len(s)), _cut(have.astype(float), p + i0, len(s)) > 0.5

    # Sessiz bölgeler: her olayın bitişinden 0,5 sn sonra, sonraki olaya 0,05 sn kalana kadar
    quiet = np.zeros(len(x), bool)
    ev = sorted(events, key=lambda e: e["start"])
    for e, nx in zip(ev, ev[1:] + [None]):
        if e["label"] == "_kal_sessizlik":
            continue
        q0 = int(pos0(e["end"]) + shift + 0.5 * SR)
        q1 = int(pos0(nx["start"]) + shift - 0.05 * SR) if nx is not None and nx["label"] != "_kal_sessizlik" else q0 + 3 * SR
        quiet[max(q0, 0):max(min(q1, len(x)), 0)] = True
    noise, n_noise = noise_psd(x, have, quiet)
    if noise is None:
        warnings.append("ses kaydında sessiz bölüm yok; gürültü düzeltmesi yapılmadı")

    # Olayların içine düşen log pencereleri (sessiz olup gönderilmeyenler dahil)
    E = vra.window_end(d["window_index"].astype(int).values).astype(float) - e0
    rms_log = d["rms"].values.astype(float)

    def log_level(e, skip0=0.0):
        p0, p1 = pos0(e["start"]) + shift + skip0 * SR, pos0(e["end"]) + shift
        m = (E - SR >= p0) & (E <= p1) & np.isfinite(rms_log)
        return (round(float(20 * np.log10(np.median(rms_log[m]) + 1e-9)), 2), int(m.sum())) if m.any() else (None, 0)

    res = {"folder": str(a.folder), "speaker": prog.get("speaker"), "position": prog.get("position"), "windows_volume": prog.get("volume"),
           "playback": {k: pb.get(k) for k in ("device", "device_channels", "wasapi_auto_convert", "clock_drift_ppm", "underflows", "ended_early")},
           "stream": stream_info, "timeline": tl_info, "clock_offset_ms": offset}
    if stream_info["clipped_samples"]:
        warnings.append(f"telefonda {stream_info['clipped_samples']} örnek kırpılmış (tepe {stream_info['peak_dbfs']} dBFS); TV sesi fazla yüksek")
    if stream_info["overlap_mismatch_samples"]:
        warnings.append("pencerelerin ortak bölümleri uyuşmuyor; ses akışında kayıp ya da yinelenme var")

    # --- gecikme
    acoustic = a.distance_cm / 34.3 if a.distance_cm else None
    res["lag"] = {"total_ms": round(lag_ms, 1), "bursts_used": len(lag_all), "blocks": lag_blocks,
                  "end_minus_start_ms": round(lag_blocks[-1]["lag_ms_median"] - lag_blocks[0]["lag_ms_median"], 2)
                  if len(lag_blocks) > 1 and all(b["lag_ms_median"] is not None for b in lag_blocks) else None,
                  "envelope_method_ms": env_lag, "envelope_corr": round(env_corr, 3) if np.isfinite(env_corr) else None,
                  "acoustic_path_ms": round(acoustic, 1) if acoustic else None, "laptop_baseline_ms": a.baseline_ms,
                  "added_by_hdmi_and_tv_ms": round(lag_ms - a.baseline_ms - (acoustic or 0.0), 1),
                  "note": "total: Windows'un sesi aygıta verdiği andan telefonun örneği okuduğu ana. added_by_hdmi_and_tv: bundan laptop "
                          "hoparlöründe ölçülen süre (telefonun giriş gecikmesini de içerir) ve havadaki yol çıkarıldı; ±10 ms kabadır."}
    if len(lag_all) < cal.BURSTS:
        warnings.append(f"16 vuruşun yalnızca {len(lag_all)} tanesi bulundu")
    if np.isfinite(env_lag) and abs(env_lag - lag_ms) > 30:
        warnings.append(f"vuruş gecikmesi ({lag_ms:.0f} ms) ile zarf hizalaması ({env_lag:.0f} ms) uyuşmuyor")

    # --- frekans yanıtı
    sweeps = []
    for e in (e for e in events if e["label"] == "_kal_supurme"):
        s, r, h = seg(e)
        sweeps.append(sweep_response(s, r, h, noise))
    pinks = [e for e in events if e["label"] == "_kal_pembe"]
    g_sw = [on_grid(t[:, 0], t[:, 1], t[:, 4] > 0) for t in sweeps if len(t)]
    h2 = [on_grid(t[:, 0], t[:, 2]) for t in sweeps if len(t)]
    h3 = [on_grid(t[:, 0], t[:, 3]) for t in sweeps if len(t)]
    ref_pink = next((e for e in pinks if cal.params(e)["db"] == -20.0), None)
    g_pink = np.full(len(GRID), np.nan)
    if ref_pink is not None:
        s, r, h = seg(ref_pink, 0.3, 0.2)
        if h.mean() > 0.98:
            g_pink = pink_response(s, r, noise)
    g_mean = np.nanmean(g_sw, axis=0) if g_sw else np.full(len(GRID), np.nan)
    mid = (GRID >= 1000) & (GRID < 2000)
    ref_gain = float(np.nanmean(g_mean[mid])) if np.isfinite(g_mean[mid]).any() else np.nan
    wide = (GRID >= 500) & (GRID < 4000)                                # tek bir çukura bağlı kalmamak için geniş referans
    ref_wide = float(np.nanmean(g_mean[wide])) if np.isfinite(g_mean[wide]).any() else np.nan
    allrows = np.concatenate(sweeps) if sweeps and sum(len(t) for t in sweeps) else np.zeros((0, 5))
    bands = band_table(allrows[:, 0], allrows[:, 1], allrows[:, 4] > 0)
    laptop = json.loads(LAPTOP_RESPONSE.read_text(encoding="utf-8"))["gain_db"] if LAPTOP_RESPONSE.exists() else None

    def rel(v, i0=4, i1=10):                                            # 500-4000 Hz bantlarının ortalamasına göre
        r0 = [q for q in v[i0:i1] if q is not None]
        return [None if q is None else round(q - float(np.mean(r0)), 1) + 0.0 for q in v] if r0 else [None] * len(v)

    usable = np.isfinite(g_mean)
    lowest = None                                                       # 1 kHz'den aşağı inerken yanıtın ilk kez 10 dB'den fazla düştüğü yerin üstü
    for i in np.where(GRID <= 1000)[0][::-1]:
        if not usable[i] or g_mean[i] < ref_wide - 10:
            break
        lowest = round(float(GRID[i]))
    res["response"] = {"grid_hz": [round(float(g), 1) for g in GRID],
                       "sweep_gain_db": [[None if not np.isfinite(v) else round(float(v), 2) for v in g] for g in g_sw],
                       "pink_gain_db": [None if not np.isfinite(v) else round(float(v), 2) for v in g_pink],
                       "gain_1_2khz_db": round(ref_gain, 2) if np.isfinite(ref_gain) else None,
                       "gain_500_4000hz_db": round(ref_wide, 2) if np.isfinite(ref_wide) else None,
                       "low_limit_hz_within_10db_of_500_4000hz": lowest,
                       "sweep_repeat_diff_db_p95": round(float(np.nanpercentile(np.abs(g_sw[0] - g_sw[1]), 95)), 2) if len(g_sw) == 2 else None,
                       "sweep_vs_pink_diff_db_p95": round(float(np.nanpercentile(np.abs(g_mean - g_pink), 95)), 2)
                       if np.isfinite(g_pink).any() and usable.any() else None,
                       "half_octave_bands": {"edges_hz": BAND_EDGES, "gain_db": bands, "relative_to_500_4000hz_db": rel(bands),
                                             "laptop_estimate_relative_db": rel(laptop) if laptop else None},
                       "thd_h2_db": [None if not np.isfinite(v) else round(float(v), 1) for v in (np.nanmean(h2, axis=0) if h2 else [])],
                       "thd_h3_db": [None if not np.isfinite(v) else round(float(v), 1) for v in (np.nanmean(h3, axis=0) if h3 else [])]}
    if len(g_sw) == 2 and res["response"]["sweep_repeat_diff_db_p95"] > 2:
        warnings.append("iki süpürmenin yanıtı 2 dB'den fazla ayrışıyor; ortam değişmiş ya da telefon oynamış olabilir")

    # --- düzey doğrusallığı
    npow = None
    sil = next((e for e in events if e["label"] == "_kal_sessizlik"), None)
    amb_db, amb_n = log_level(sil, 0.3) if sil is not None else (None, 0)
    if amb_db is not None:
        npow = 10 ** (amb_db / 10)
    steps = []
    for e in pinks:
        played = cal.params(e)["db"]
        s, r, h = seg(e, 0.5, 0.2)
        aud = db(max(np.mean(r ** 2) - (npow or 0.0), 1e-20)) if h.mean() > 0.98 else None
        first = db(np.mean(r[:SR] ** 2)) if h[:SR].mean() > 0.98 else None
        last = db(np.mean(r[-SR:] ** 2)) if h[-SR:].mean() > 0.98 else None
        lg, n = log_level(e, 0.5)
        lg_c = db(max(10 ** (lg / 10) - (npow or 0.0), 1e-20)) if lg is not None else None
        best = aud if aud is not None else lg_c
        steps.append({"played_dbfs": played, "received_db_audio": None if aud is None else round(float(aud), 2),
                      "received_db_log": lg, "log_windows": n, "gain_db": None if best is None else round(float(best - played), 2),
                      "last_minus_first_second_db": None if first is None or last is None else round(float(last - first), 2),
                      "above_ambient_db": None if lg is None or amb_db is None else round(lg - amb_db, 1)})
    fit = [s for s in steps[:-1] if s["gain_db"] is not None and (s["above_ambient_db"] is None or s["above_ambient_db"] >= 10)]
    slope = float(np.polyfit([s["played_dbfs"] for s in fit], [s["gain_db"] + s["played_dbfs"] for s in fit], 1)[0]) if len(fit) >= 3 else None
    gains = [s["gain_db"] for s in fit]
    rep = [s for s in steps if s["played_dbfs"] == -40.0 and s["gain_db"] is not None]
    res["linearity"] = {"steps": steps, "slope_db_per_db": None if slope is None else round(slope, 3), "steps_used": len(fit),
                        "gain_spread_db": round(max(gains) - min(gains), 2) if gains else None,
                        "repeat_minus_first_at_-40_db": round(rep[1]["gain_db"] - rep[0]["gain_db"], 2) if len(rep) == 2 else None,
                        "ambient_dbfs": amb_db, "ambient_windows": amb_n}
    if slope is not None and abs(slope - 1) > 0.05:
        warnings.append(f"düzey doğrusal değil: {slope:.2f} dB/dB (sıkıştırma ya da otomatik kazanç)".replace(".", ","))

    # --- tonlar
    tones = []
    for e in (e for e in events if e["label"] == "_kal_ton"):
        p = cal.params(e)
        s, r, h = seg(e, 0.1, 0.1)
        tr = tone_track(r, h, p["f"])
        lg, _ = log_level(e, 0.2)
        tones.append({"f_hz": p["f"], "played_dbfs": p["db"], "long": bool(p.get("uzun")), "window_rms_db_log": lg,
                      "gain_db": None if tr is None else round(tr["level_db_median"] - p["db"], 2), **(tr or {"frames": 0})})
    res["tones"] = tones
    hi_lo = [t for t in tones if t["f_hz"] == 1000.0 and not t["long"] and t.get("gain_db") is not None]
    if len(hi_lo) == 2:
        res["linearity"]["tone_1khz_gain_difference_db"] = round(hi_lo[0]["gain_db"] - hi_lo[1]["gain_db"], 2)
    for t in tones:
        loud = amb_db is None or (t.get("level_db_median") is not None and t["level_db_median"] >= amb_db + 25)   # gürültüye yakın tonlarda oynama olağan
        if loud and t.get("largest_step_db") is not None and t["largest_step_db"] > 1.5:
            warnings.append(f"{t['f_hz']:g} Hz tonunda düzey bir anda {t['largest_step_db']} dB değişti (kazanç ayarı ya da koruma devresi)".replace(".", ","))

    # --- referans gürültü
    refs = []
    for e in (e for e in events if e["label"] == pks.REF_LABEL):
        s, r, h = seg(e, 0.3, 0.2)
        lg, _ = log_level(e, 0.2)
        refs.append({"audio_dbfs": round(float(db(np.mean(r ** 2))), 2) if h.mean() > 0.98 else None, "log_window_dbfs": lg})
    res["reference_noise"] = refs
    if len(refs) == 2 and None not in (refs[0]["log_window_dbfs"], refs[1]["log_window_dbfs"]) \
            and abs(refs[0]["log_window_dbfs"] - refs[1]["log_window_dbfs"]) > 2:
        warnings.append("baştaki ve sondaki referans gürültü 2 dB'den fazla farklı; düzey ya da konum değişmiş")
    res["warnings"] = warnings

    out = a.folder / "kalibrasyon"
    out.mkdir(exist_ok=True)
    (out / "kalibrasyon.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with open(out / "yanit.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["f_hz", "supurme_1_db", "supurme_2_db", "pembe_db", "h2_db", "h3_db"])
        for i, g in enumerate(GRID):
            cell = lambda v: "" if v is None or not np.isfinite(v) else f"{v:.2f}"      # noqa: E731
            w.writerow([f"{g:.1f}", cell(g_sw[0][i]) if g_sw else "", cell(g_sw[1][i]) if len(g_sw) > 1 else "", cell(g_pink[i]),
                        cell(np.nanmean([h[i] for h in h2])) if h2 else "", cell(np.nanmean([h[i] for h in h3])) if h3 else ""])
    figure(res, g_sw, g_pink, out)
    md = summary(res)
    (out / "ozet.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


def figure(res, g_sw, g_pink, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import analyze_logs as al
    al.setup_style()
    c1, c2 = al.PATH_COLORS["edge"], al.PATH_COLORS["cloud"]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(al.SINGLE_COL_IN * 2.05, 2.4), gridspec_kw={"width_ratios": [1.6, 1]})
    for i, g in enumerate(g_sw):
        ax.plot(GRID, g, color=c1, lw=2 if i == 0 else 1, alpha=1 if i == 0 else 0.6, label="Süpürme" if i == 0 else "Süpürme (yineleme)")
    if np.isfinite(g_pink).any():
        ax.plot(GRID, g_pink, color=c2, lw=1.2, label="Pembe gürültü (−20 dBFS)")
    ax.set_xscale("log")
    ax.set_xticks([63, 125, 250, 500, 1000, 2000, 4000])
    ax.set_xticklabels(["63", "125", "250", "500", "1k", "2k", "4k"])
    ax.minorticks_off()
    ax.set_xlim(50, 7300)
    ax.set_xlabel("Frekans (Hz)")
    ax.set_ylabel("Kazanç (dB)")
    ax.set_title("Hoparlör → telefon frekans yanıtı", loc="left")
    ax.legend(loc="lower right")
    st = [s for s in res["linearity"]["steps"] if s["gain_db"] is not None]
    if st:
        px, py = np.array([s["played_dbfs"] for s in st]), np.array([s["gain_db"] + s["played_dbfs"] for s in st])
        ref = next((s for s in st if s["played_dbfs"] == -20.0), st[len(st) // 2])
        bx.plot(px, px + ref["gain_db"], color=al.INK2, lw=0.8, ls="--", label="1'e 1")
        bx.plot(px[:-1], py[:-1], "o-", color=c1, ms=4.5, lw=1.2, mec="white", mew=0.8, label="Ölçülen")
        bx.plot(px[-1:], py[-1:], "o", color=c2, ms=4.5, mec="white", mew=0.8, label="−40, yüksek düzeyden sonra")
        bx.legend(loc="lower right")
    bx.set_xlabel("Çalınan düzey (dBFS)")
    bx.set_ylabel("Telefondaki düzey (dBFS)")
    bx.set_title("Düzey doğrusallığı", loc="left")
    fig.tight_layout()
    al.save(fig, out, "fig_kalibrasyon")


def summary(res) -> str:
    f = lambda v, u="": "–" if v is None else f"{v + 0.0:g}{u}".replace(".", ",").replace("-", "−")          # noqa: E731
    lag, rp, ln = res["lag"], res["response"], res["linearity"]
    sp = res.get("speaker") or {}
    L = ["# Kalibrasyon özeti", "",
         f"Hoparlör: {sp.get('brand') or '?'} {sp.get('model') or ''} ({sp.get('connection') or res['playback']['device']}), "
         f"TV ses düzeyi {f(sp.get('tv_volume'))}, Windows %{(res.get('windows_volume') or {}).get('percent', '?')}; konum: {res.get('position')}", "",
         "## Gecikme", "",
         f"- Çalma anından telefona varışa: **{f(lag['total_ms'], ' ms')}** ({lag['bursts_used']} vuruş; "
         + ", ".join(f"{b['block']} {f(b['lag_ms_median'], ' ms')} ±{f(b['lag_ms_sd'])}" for b in lag["blocks"]) + ")",
         f"- Sonda − başta: {f(lag['end_minus_start_ms'], ' ms')}; zarf hizalamasıyla {f(lag['envelope_method_ms'], ' ms')}",
         f"- Laptop hoparlörüne göre HDMI + TV'nin eklediği: yaklaşık **{f(lag['added_by_hdmi_and_tv_ms'], ' ms')}** "
         f"(laptop {f(lag['laptop_baseline_ms'], ' ms')}, havadaki yol {f(lag['acoustic_path_ms'], ' ms')})", "",
         "## Frekans yanıtı (500–4000 Hz ortalamasına göre, dB)", "",
         "| Bant (Hz) | " + " | ".join(f"{a}–{b}" for a, b in zip(BAND_EDGES[:-1], BAND_EDGES[1:])) + " |",
         "|---|" + "---|" * (len(BAND_EDGES) - 1),
         "| Bu hoparlör (ölçüm) | " + " | ".join(f(v) for v in rp["half_octave_bands"]["relative_to_500_4000hz_db"]) + " |"]
    if rp["half_octave_bands"]["laptop_estimate_relative_db"]:
        L.append("| Laptop hoparlörü (kestirim) | " + " | ".join(f(v) for v in rp["half_octave_bands"]["laptop_estimate_relative_db"]) + " |")
    L += ["", f"- 500–4000 Hz ortalama kazancı {f(rp['gain_500_4000hz_db'], ' dB')} (1–2 kHz: {f(rp['gain_1_2khz_db'], ' dB')}); 1 kHz'den aşağı "
              f"inerken yanıt bu ortalamanın 10 dB altına {f(rp['low_limit_hz_within_10db_of_500_4000hz'], ' Hz')} altında düşüyor",
          "- En alt bant yalnızca gürültünün üstünde kalan kareleri içerir; süpürmenin gürültüye gömüldüğü frekanslar tabloda yoktur",
          f"- İki süpürme arasındaki fark (%95): {f(rp['sweep_repeat_diff_db_p95'], ' dB')}; süpürme ile pembe gürültü arasındaki "
          f"fark (%95): {f(rp['sweep_vs_pink_diff_db_p95'], ' dB')}", "",
          "## Düzey doğrusallığı (pembe gürültü)", "",
          "| Çalınan (dBFS) | Telefonda (dB) | Kazanç (dB) | Son − ilk saniye (dB) | Ortamın üstünde (dB) |", "|---|---|---|---|---|"]
    for s in ln["steps"]:
        got = s["received_db_audio"] if s["received_db_audio"] is not None else s["received_db_log"]
        L.append(f"| {f(s['played_dbfs'])} | {f(got)} | {f(s['gain_db'])} | {f(s['last_minus_first_second_db'])} | {f(s['above_ambient_db'])} |")
    L += ["", f"- Eğim: **{f(ln['slope_db_per_db'], ' dB/dB')}** ({ln['steps_used']} basamak; 1 = doğrusal); kazanç yayılımı "
              f"{f(ln['gain_spread_db'], ' dB')}; −40 dBFS yinelenince fark {f(ln['repeat_minus_first_at_-40_db'], ' dB')}",
          f"- Ortam gürültüsü {f(ln['ambient_dbfs'], ' dBFS')} (sessizlik kapısı −70,5 dBFS)", "",
          "## Tonlar", "", "| Ton (Hz) | Çalınan (dBFS) | Kazanç (dB) | En düşük – en yüksek (dB) | En büyük ani değişim (dB) | 2. harmonik (dB) | 3. harmonik (dB) |",
          "|---|---|---|---|---|---|---|"]
    for t in res["tones"]:
        rng = "–" if t.get("level_db_min") is None else f"{f(t['level_db_min'])} … {f(t['level_db_max'])}"
        L.append(f"| {f(t['f_hz'])}{' (10 sn)' if t['long'] else ''} | {f(t['played_dbfs'])} | {f(t.get('gain_db'))} | {rng} | "
                 f"{f(t.get('largest_step_db'))} | {f(t.get('h2_db'))} | {f(t.get('h3_db'))} |")
    L += ["", "## Düzey", "",
          "- Referans gürültü (telefonda, pencere RMS): " + ", ".join(f(r["log_window_dbfs"], " dBFS") for r in res["reference_noise"])
          + " (laptop hoparlörüyle 7.1'de −37 … −40 dBFS)",
          f"- Kırpılan örnek: {res['stream']['clipped_samples']}; tepe {f(res['stream']['peak_dbfs'], ' dBFS')}",
          f"- Ham ses: {res['stream']['windows']} pencere, {f(res['stream']['seconds_with_audio'], ' sn')}; zaman doğrusunda kalan hata "
          f"(ortanca) {f(res['timeline']['residual_ms_p50'], ' ms')}", "", "## Uyarılar", ""]
    L += [f"- {w}" for w in res["warnings"]] or ["- yok"]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    sys.exit(main())
