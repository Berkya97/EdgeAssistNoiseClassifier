"""Saha doğruluğundaki düşüşün teşhisi: hoparlör -> oda -> telefon zincirinin frekans yanıtı ve dosyadan yeniden değerlendirme.

Yeni kayıt gerektirmez; 7.1'deki üç kaydın loglarını kullanır. Modeller ve tarifler değişmez.

    python  diagnose_field_drop.py response     # frekans yanıtı, AGC / gürültü bastırma izleri, ton kaydı   [Python 3.12]
    python  diagnose_field_drop.py spectra      # dört sınıfın ortalama spektrumu (kaynak ve telefondaki tahmin)
    py -3.9 diagnose_field_drop.py mel          # filtreli pencerelerin Mel özellikleri                       [Python 3.9, librosa]
    python  diagnose_field_drop.py models       # iki model, filtreli dosyalarla                              [TensorFlow + PyTorch]
    python  diagnose_field_drop.py report       # sahayla karşılaştırma, ozet.md

Aynı sınama telefonun gerçek pencere zamanlarıyla (kısa kayıtlarda pencerenin sessizlik içermesi gibi protokol
farklarını hoparlörün etkisinden ayırmak için):
    python  diagnose_field_drop.py stream        # çalınan akış, koşul başına; telefonun pencere konumları
    py -3.9 diagnose_field_drop.py stream-mel    # Edge kaydının pencereleri için Mel
    python  diagnose_field_drop.py stream-models # telefon modeli (Edge kaydı), CNN14 (Cloud kaydı)
    python  diagnose_field_drop.py stream-report # pencere pencere sahayla karşılaştırma, ozet_akis.md

Kaybın bölümlere ayrılması (19 Aralık kararı: 350 Hz altı telefonun sınırı sayıldı). mel, models, report ve stream*
komutlarına --set alt350 eklenir; çıktılar alt350/ klasörüne yazılır, yukarıdaki sonuçlara dokunulmaz:
    düz yanıt | yalnız 350 Hz altı kayıp (laptop kestirimi ve TV ölçümü) | yalnız 350-700 Hz kaybı | tüm yanıt

Yöntem (response)
    Kayıtlarda telefonun sesi saklanmadı; elde yalnızca her pencerenin RMS değeri var. Çalınan ses ise örnek örnek
    biliniyor. Her pencere için çalınan sesin bant güçleri P_b hesaplanır ve telefonun ölçtüğü güç
        P_tel = toplam_b g_b * P_b + n0
    modeliyle (g_b > 0, n0 > 0; dB düzeyinde en küçük kareler) bant kazançları g_b bulunur. Bu, zincirin bant
    çözünürlüğündeki genlik yanıtıdır; bant içindeki ayrıntıyı ve fazı vermez. Uyum, hesaba katılmayan bir kayıtla
    (17 Aralık denemesi, Fold 9'dan başka 20 kayıt) sınanır.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
OUT = BASE / "analiz_ciktilari" / "saha_dusus_teshisi"
FIELD = BASE / "analiz_ciktilari" / "rtt_esigi"
RUNS = {
    "edge": BASE / "olcum_loglari/2026-12-17_rtt_esigi/edge_1797533508787",
    "cloud": BASE / "olcum_loglari/2026-12-19_rtt_esigi/cloud_1797680905420",
    "adaptive": BASE / "olcum_loglari/2026-12-19_rtt_esigi/adaptive_1797681483308",
}
TRIAL = BASE / "olcum_loglari/2026-12-17_saha_deneme"                 # Fold 9; yalnızca yanıtın sınanması için
TONES = BASE / "olcum_loglari/2026-12-17_telefon_ton_testi"
BAND_EDGES = [0, 177, 250, 354, 500, 707, 1000, 1414, 2000, 2828, 4000, 5657, 8000]   # Hz; yarım oktav, 8 kHz üstü telefona ulaşmaz
SR_PLAY, SR = 48000, 16000
FOCUS = ["air_conditioner", "engine_idling", "dog_bark", "drilling"]
GAIN_DB = -3.0                                                        # çalma betiğinin ortak kazancı
CONDITIONS = ["ozgun", "duzey", "yanit", "yanit_duz_alcak"]
RES = OUT                                                             # frekans_yaniti.* hep buradan okunur
TV_CAL = BASE / "olcum_loglari/2026-12-19_tv_kalibrasyon/cloud_1797686502894/kalibrasyon/kalibrasyon.json"
SETS = {"alt350": ["duz_ref", "alt350", "alt350_tv", "bant_350_700", "yanit"]}
TITLES = {  # koşul: (dosyadan, uzun; dosyadan, kısa; gerçek pencere zamanlarıyla)
    "ozgun": ("Dosyadan, özgün", "Özgün", ""),
    "protokol": ("", "", "Yalnız pencere zamanları"),
    "duzey": ("Yalnız düzey + gürültü + 16 bit", "Düzey", "+ düzey ve gürültü"),
    "yanit": ("Ölçülen frekans yanıtı", "Frekans yanıtı", "+ ölçülen frekans yanıtı"),
    "yanit_duz_alcak": ("Yanıt, 1 kHz altı kayıpsız", "1 kHz altı kayıpsız", "Yanıt, 1 kHz altı kayıpsız"),
    "duz_ref": ("Düz yanıt + gürültü", "Düz yanıt", "Düz yanıt + gürültü"),
    "alt350": ("Yalnız 350 Hz altı kayıp (laptop kestirimi)", "350 Hz altı", "Yalnız 350 Hz altı kayıp"),
    "alt350_tv": ("Yalnız 350 Hz altı kayıp (TV ölçümü)", "350 Hz altı (TV)", "350 Hz altı kayıp (TV ölçümü)"),
    "bant_350_700": ("Yalnız 350–700 Hz kaybı", "350–700 Hz", "Yalnız 350–700 Hz kaybı"),
}


# ---------------------------------------------------------------------------
# Ortak
# ---------------------------------------------------------------------------
def band_centers():
    e = np.array(BAND_EDGES, float)
    return np.sqrt(np.maximum(e[:-1], 88.0) * e[1:])


def band_powers(seg: np.ndarray, sr: int) -> np.ndarray:
    """Parçanın bant güçleri (ortalama kare; toplamları 0-8 kHz gücünü verir)."""
    s = np.abs(np.fft.rfft(seg)) ** 2
    f = np.fft.rfftfreq(len(seg), 1 / sr)
    p = np.array([s[(f >= lo) & (f < hi)].sum() for lo, hi in zip(BAND_EDGES[:-1], BAND_EDGES[1:])])
    return 2 * p / len(seg) ** 2


def load_field_run(folder: Path, mode: str, lag_ms: float):
    """Pencere başına: telefondaki güç, çalınan sesin bant güçleri, kayıt ve sınıf."""
    import analyze_logs as al
    import pandas as pd
    import play_known_sounds as pks
    meta = json.loads(next(folder.glob("program_*.json")).read_text(encoding="utf-8"))
    sched = pd.read_csv(next(folder.glob("program_*.csv")))
    clips = pks.choose_clips(meta["fold"], meta["per_class"], meta["seed"])
    x, _, _ = pks.build_program(clips, meta["fold"], meta["gap_s"], meta["gain_db"], meta["repeat"])
    import hashlib
    assert hashlib.sha256(x.tobytes()).hexdigest() == meta["audio_sha256"], "çalınan ses yeniden üretilemedi"
    logs = list((folder / "telefon").glob("inference_log_*.csv"))
    d = al.load_log(logs[-1])
    d = d[d["session_id"] == float(json.loads(next((folder / "telefon").glob("run_*.json")).read_text(encoding="utf-8"))["session_id"])] \
        if len(d["session_id"].dropna().unique()) > 1 else d
    we = al.window_end_ms(d) - meta["clock_offset_ms"] - lag_ms                       # bilgisayar saatinde, hoparlörden çıkış anı
    n1 = np.round((we - meta["playback"]["start_ms"]) / meta["playback"]["ms_per_sample"]).astype(int)
    ok = (n1 - SR_PLAY >= 0) & (n1 <= len(x)) & np.isfinite(d["rms"].values)
    P = np.array([band_powers(x[n - SR_PLAY:n].astype(np.float64), SR_PLAY) for n in n1[ok]])
    crest = np.array([20 * np.log10(np.abs(x[n - SR_PLAY:n]).max() / (np.sqrt(np.mean(x[n - SR_PLAY:n].astype(np.float64) ** 2)) + 1e-12) + 1e-12)
                      for n in n1[ok]])
    ws = we[ok] - 1000.0
    k = np.clip(np.searchsorted(sched["end_ms"].values, ws, side="right"), 0, len(sched) - 1)
    ov = np.minimum(we[ok], sched["end_ms"].values[k]) - np.maximum(ws, sched["start_ms"].values[k])
    inside = ov >= 0.85 * np.minimum(sched["end_ms"].values[k] - sched["start_ms"].values[k], 1000.0)
    return {"mode": mode, "x": x, "n1": n1[ok], "raw": d["raw_prediction"].astype(str).values[ok], "path": d["path"].astype(str).values[ok],
            "conf": d["confidence"].values[ok].astype(float), "crest_db": crest,
            "sched": sched, "P": P, "y": d["rms"].values[ok].astype(float) ** 2, "clip": np.where(inside, k, -1),
            "label": np.where(inside, sched["label"].values[k], ""), "t_in_clip": (ws - sched["start_ms"].values[k]) / 1000.0,
            "clip_len": (sched["end_ms"].values[k] - sched["start_ms"].values[k]) / 1000.0}


def fit_response(P, y, smooth: float = 0.01):
    """dB düzeyinde en küçük kareler: 10 log10(P g + n0) ~ 10 log10(y), g ve n0 pozitif.

    Komşu bantların dB kazançları arasındaki ikinci fark hafifçe cezalandırılır (az uyarılan bantlar savrulmasın).
    Uç değerlere karşı soft-L1 kayıp kullanılır.
    """
    from scipy.optimize import least_squares
    ydb = 10 * np.log10(y)
    nb = P.shape[1]
    flat = np.median(ydb) - 10 * np.log10(np.median(P.sum(axis=1)) + 1e-30)

    def resid(th):
        g, n0 = 10 ** (th[:nb] / 10), 10 ** (th[nb] / 10)
        r = 10 * np.log10(P @ g + n0) - ydb
        return np.r_[r, np.sqrt(smooth * len(y)) * np.diff(th[:nb], 2)] if nb > 2 else r

    th0 = np.r_[np.full(nb, flat), np.percentile(ydb, 2)]
    sol = least_squares(resid, th0, loss="soft_l1", f_scale=3.0, bounds=(np.r_[np.full(nb, -150.0), -110.0], np.r_[np.full(nb, 20.0), -60.0]))
    return 10 ** (sol.x[:nb] / 10), 10 ** (sol.x[nb] / 10)


def predict_db(P, g, n0):
    return 10 * np.log10(P @ g + n0)


def lags():
    import pandas as pd
    out = {m: float(pd.read_csv(FIELD / m / "field_sessions.csv")["align_used_ms"].iloc[0]) for m in RUNS}
    out["trial"] = 65.0                                                # SONUCLAR.md, 17 Aralık denemesi
    return out


# ---------------------------------------------------------------------------
# response
# ---------------------------------------------------------------------------
def tone_recording():
    """17 Aralık ton kaydı (telefonun sesi saklı): ton düzeyinin zamanla değişimi, harmonikler, ortam spektrumu."""
    import csv
    pcm = np.frombuffer((TONES / "ses/1797531444318.pcm").read_bytes(), "<i2").reshape(-1, SR).astype(np.float64) / 32768
    ids = np.array([int(r["window_id"]) for r in csv.DictReader(open(TONES / "ses/1797531444318.csv"))])
    end = -(-(ids + 1) * 4000 // 1024) * 1024                         # verify_raw_audio.window_end
    x = np.zeros(end.max())
    have = np.zeros(end.max(), bool)
    for w, e in zip(pcm, end):
        x[e - SR:e], have[e - SR:e] = w, True
    res = {"tones": {}}
    hop = SR // 10
    t = np.arange(0, len(x) - SR // 5, hop)
    f = np.fft.rfftfreq(SR // 5, 1 / SR)
    S = np.array([np.abs(np.fft.rfft(x[i:i + SR // 5] * np.hanning(SR // 5))) for i in t]) * 4 / (SR // 5)     # tepe genliği
    full = np.array([have[i:i + SR // 5].all() for i in t])
    for tone in (440, 1000, 3000):
        a = S[:, np.abs(f - tone) <= 10].max(axis=1)
        on = full & (a > 0.3 * a[full].max())
        seg = 20 * np.log10(a[on])
        h2, h3 = (S[on][:, np.abs(f - k * tone) <= 15].max(axis=1) if k * tone < SR / 2 else None for k in (2, 3))
        res["tones"][tone] = {
            "seconds": round(on.sum() * 0.1, 1), "level_db_median": round(float(np.median(seg)), 1),
            "level_db_min": round(float(seg.min()), 1), "level_db_max": round(float(seg.max()), 1),
            "drift_db_first_to_last_2s": round(float(np.median(seg[-20:]) - np.median(seg[:20])), 2),
            "h2_db": None if h2 is None else round(float(np.median(20 * np.log10(h2 / a[on]))), 1),
            "h3_db": None if h3 is None else round(float(np.median(20 * np.log10(h3 / a[on]))), 1)}
    quiet = full & (S.max(axis=1) < 3 * np.median(S.max(axis=1)[full & (S.max(axis=1) < 1e-3)]))
    amb = np.array([band_powers(x[i:i + SR // 5], SR) for i in t[quiet]])
    res["ambient_band_power_db"] = [round(float(v), 1) for v in 10 * np.log10(np.median(amb, axis=0) + 1e-20)]
    res["ambient_rms_db"] = round(float(10 * np.log10(np.median(amb.sum(axis=1)))), 1)
    res["ambient_seconds"] = round(quiet.sum() * 0.1, 1)
    return res


def cmd_response(_):
    import pandas as pd
    OUT.mkdir(parents=True, exist_ok=True)
    lg = lags()
    R = {m: load_field_run(f, m, lg[m]) for m, f in RUNS.items()}
    T = load_field_run(TRIAL, "trial", lg["trial"])
    P, y = np.concatenate([r["P"] for r in R.values()]), np.concatenate([r["y"] for r in R.values()])
    g, n0 = fit_response(P, y)
    res = {"band_edges_hz": BAND_EDGES, "band_centers_hz": [round(float(c)) for c in band_centers()],
           "gain_db": [round(float(v), 2) for v in 10 * np.log10(g)],
           "noise_floor_db": round(float(10 * np.log10(n0)), 1), "windows": int(len(y)), "fits": {}}
    # Uyumun niteliği: toplu, kayıt başına, ve hesaba katılmayan deneme kaydı
    def err(r, pred):
        loud = r["y"] > 4 * n0                                         # gürültü tabanının 6 dB üstündeki pencereler
        e = 10 * np.log10(r["y"][loud]) - pred(r["P"][loud])
        return {"windows": int(loud.sum()), "rmse_db": round(float(np.sqrt(np.mean(e ** 2))), 2), "bias_db": round(float(np.mean(e)), 2)}
    flat, nf = fit_response(P.sum(axis=1, keepdims=True), y)          # karşılaştırma: frekanstan bağımsız tek kazanç
    res["flat_gain_db"] = round(float(10 * np.log10(flat[0])), 2)
    res["flat_fit"] = {}
    for m, r in list(R.items()) + [("trial_fold9_not_used_in_fit", T)]:
        res["fits"][m] = err(r, lambda q: predict_db(q, g, n0))
        res["flat_fit"][m] = err(r, lambda q: 10 * np.log10(q.sum(axis=1) * flat[0] + nf))
    for m, r in R.items():
        gm, _ = fit_response(r["P"], r["y"])
        res["fits"][m]["own_fit_gain_db"] = [round(float(v), 1) for v in 10 * np.log10(gm)]

    # AGC izi: kalan hata çalınan düzeye bağlı mı (sıkıştırma varsa yüksek düzeyde eksi, düşük düzeyde artı olur)
    loud = y > 4 * n0
    pred, meas = predict_db(P[loud], g, n0), 10 * np.log10(y[loud])
    slope = np.polyfit(pred, meas, 1)
    res["level_linearity"] = {"slope_db_per_db": round(float(slope[0]), 3), "range_db": [round(float(pred.min()), 1), round(float(pred.max()), 1)],
                              "residual_by_level_db": {f"{lo}..{lo + 10}": round(float(np.mean((meas - pred)[(pred >= lo) & (pred < lo + 10)])), 2)
                                                       for lo in range(-75, -25, 10) if ((pred >= lo) & (pred < lo + 10)).sum() >= 20}}
    # Aynı sınama kayıt içinde: spektrum aşağı yukarı sabitken düzey değişir, frekans yanıtındaki hata eğimi bozmaz
    sl = []
    for r in R.values():
        for k in np.unique(r["clip"][r["clip"] >= 0]):
            s_ = (r["clip"] == k) & (r["y"] > 4 * n0)
            if s_.sum() >= 8:
                xp, yp = predict_db(r["P"][s_], g, n0), 10 * np.log10(r["y"][s_])
                if xp.max() - xp.min() >= 6:
                    sl.append(np.polyfit(xp, yp, 1)[0])
    res["level_linearity"]["within_clip_slope"] = {"clips": len(sl), "median": round(float(np.median(sl)), 3),
                                                   "p25": round(float(np.percentile(sl, 25)), 3), "p75": round(float(np.percentile(sl, 75)), 3)}
    # Yavaş otomatik kazanç izi: aynı referans gürültü, sessizlikten sonra (başta) ve kayıtlardan sonra (sonda)
    import pandas as pd
    fs = pd.concat([pd.read_csv(FIELD / m / "field_sessions.csv") for m in RUNS])
    res["reference_noise_db"] = {m: [round(float(a), 2), round(float(b), 2)] for m, a, b in zip(fs["mode"], fs["ref_start_db"], fs["ref_end_db"])}
    # Gürültü bastırma izi: durağan 4 sn'lik kayıtlarda telefondaki düzey zamanla düşüyor mu
    ns = {}
    for cls in ("air_conditioner", "engine_idling", "_referans", "drilling", "jackhammer"):
        tt, ee = [], []
        for r in R.values():
            s = (r["label"] == cls) & (r["y"] > 4 * n0) & (r["clip_len"] >= (2.9 if cls == "_referans" else 3.9))
            tt.append(r["t_in_clip"][s])
            ee.append(10 * np.log10(r["y"][s]) - predict_db(r["P"][s], g, n0))
        tt, ee = np.concatenate(tt), np.concatenate(ee)
        if len(tt) >= 30:
            ns[cls] = {"windows": int(len(tt)), "trend_db_per_s": round(float(np.polyfit(tt, ee, 1)[0]), 2),
                       "first_second_db": round(float(ee[tt < 1.0].mean()), 2), "last_second_db": round(float(ee[tt > tt.max() - 1.0].mean()), 2)}
    res["stationary_level_over_time"] = ns
    # Doğrusal modelin açıklamadığı kısım: sınıfa ve tepe faktörüne göre kalan düzey farkı (ölçülen - beklenen, dB)
    lab = np.concatenate([r["label"] for r in R.values()])
    cr = np.concatenate([r["crest_db"] for r in R.values()])
    e_all = 10 * np.log10(y) - predict_db(P, g, n0)
    res["residual_by_class_db"] = {c: {"windows": int(((lab == c) & loud).sum()), "mean": round(float(e_all[(lab == c) & loud].mean()), 2),
                                       "sd": round(float(e_all[(lab == c) & loud].std()), 2)}
                                   for c in sorted(set(lab)) if c and ((lab == c) & loud).sum() >= 20}
    res["residual_by_crest_db"] = {f"{lo}..{hi}": {"windows": int((loud & (cr >= lo) & (cr < hi)).sum()),
                                                   "mean": round(float(e_all[loud & (cr >= lo) & (cr < hi)].mean()), 2)}
                                   for lo, hi in ((0, 10), (10, 15), (15, 20), (20, 25), (25, 60)) if (loud & (cr >= lo) & (cr < hi)).sum() >= 20}
    res["tone_recording"] = tone_recording()
    (OUT / "frekans_yaniti.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    np.savez(OUT / "frekans_yaniti.npz", g=g, n0=n0, edges=np.array(BAND_EDGES, float))
    pd.DataFrame({"band_lo_hz": BAND_EDGES[:-1], "band_hi_hz": BAND_EDGES[1:], "gain_db": res["gain_db"]}).to_csv(OUT / "frekans_yaniti.csv", index=False)
    print(json.dumps(res, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# Filtre: bant kazançlarından sürekli genlik yanıtı
# ---------------------------------------------------------------------------
def variant_gains_db(variant: str = "yanit") -> np.ndarray:
    """Bant kazançları (dB). "yanit": kestirilen yanıtın tümü; diğerleri onun bölümleri ya da karşı deneyler."""
    z = np.load(RES / "frekans_yaniti.npz")
    gdb = 10 * np.log10(np.maximum(z["g"], 1e-12))
    c = band_centers()
    if variant == "yanit_duz_alcak":                                   # karşı deney: 1 kHz altı kayıp olmasaydı
        ref = gdb[(c >= 1000) & (c < 2000)].mean()
        gdb = np.where(c < 1000, ref, gdb)
    elif variant in ("duz_ref", "alt350", "alt350_tv", "bant_350_700"):
        ref = gdb[(c >= 707) & (c < 4000)].mean()                      # kaybın olmadığı bölge
        low, mid = c < 354, (c >= 354) & (c < 707)
        new = np.full_like(gdb, ref)
        if variant == "alt350":                                        # 7.1 kayıtlarından kestirilen değerler
            new[low] = gdb[low]
        elif variant == "alt350_tv":                                   # TV kalibrasyonunda ölçülen değerler (500-4000 Hz ortalamasına göre)
            tv = json.loads(TV_CAL.read_text(encoding="utf-8"))["response"]["half_octave_bands"]["relative_to_500_4000hz_db"]
            new[low] = ref + np.array(tv[:int(low.sum())], float)
        elif variant == "bant_350_700":                                # laptop kestiriminde olup TV'de olmayan kısım
            new[mid] = gdb[mid]
        gdb = new
    elif variant != "yanit":
        raise ValueError(variant)
    return gdb


def response_curve(freqs: np.ndarray, variant: str = "yanit") -> np.ndarray:
    """Genlik kazancı (doğrusal). Bant merkezleri arasında log-frekansta doğrusal ara değer (dB); uçlarda sabit."""
    gdb, c = variant_gains_db(variant), band_centers()
    out = np.interp(np.log2(np.maximum(freqs, 1.0)), np.log2(c), np.maximum(gdb, -120.0))
    return 10 ** (out / 20)


def apply_response(x: np.ndarray, variant: str = "yanit") -> np.ndarray:
    """Tüm kayda sıfır fazlı genlik filtresi (16 kHz)."""
    n = len(x)
    X = np.fft.rfft(x, 2 * n)                                           # dairesel taşma olmasın
    H = response_curve(np.fft.rfftfreq(2 * n, 1 / SR), variant)
    return np.fft.irfft(X * H, 2 * n)[:n]


def clips_of_program():
    """7.1'de çalınan 100 kaydın Fold 10 önbelleğindeki pencereleri; her kayıt pencerelerinden yeniden kurulur."""
    import pandas as pd
    files = [f for f in pd.read_csv(next(RUNS["edge"].glob("program_*.csv")))["file"].dropna().unique() if f]
    with np.load(BASE / "cache_10fold_v2/fold10.npz", allow_pickle=True) as z:
        names, ci, st, yc = [str(n) for n in z["names"]], z["clip_idx"], z["start_sample"], z["y_clip"]
    W = np.load(BASE / "cache_10fold_wave/fold10_W.npy", mmap_mode="r")
    out = []
    for f in files:
        i = names.index(f)
        idx = np.flatnonzero(ci == i)
        n = int(st[idx].max()) + SR
        x = np.zeros(n)
        for k in idx:
            x[st[k]:st[k] + SR] = W[k]
        out.append({"file": f, "label": int(yc[i]), "idx": idx, "starts": st[idx].astype(int), "x": x})
    return out


def channel(x: np.ndarray, cond: str, rng) -> np.ndarray:
    """Dosyadan telefona: ortak kazanç, (varsa) frekans yanıtı, ortam gürültüsü, 16 bit."""
    import raw_audio as ra
    z = np.load(RES / "frekans_yaniti.npz")
    if cond == "ozgun":
        return ra.to_float(ra.quantize_pcm16(x))
    y = x * 10 ** (GAIN_DB / 20)
    if cond == "duzey":
        flat = json.loads((RES / "frekans_yaniti.json").read_text(encoding="utf-8"))["flat_gain_db"]
        y = y * 10 ** (flat / 20)
    else:
        y = apply_response(y, cond)
    y = y + rng.standard_normal(len(y)) * np.sqrt(float(z["n0"]))       # ölçülen gürültü tabanı (beyaz varsayıldı)
    return ra.to_float(ra.quantize_pcm16(y))


def build_windows():
    """Koşul başına pencereler (N, 16000) float32; sıra clips_of_program'daki sırayla aynı."""
    clips = clips_of_program()
    out = {}
    for cond in CONDITIONS:
        rng = np.random.default_rng(0)
        w = []
        for c in clips:
            y = channel(c["x"], cond, rng)
            if len(y) < SR:
                y = np.pad(y, (0, SR - len(y)))
            w += [y[s:s + SR] for s in c["starts"]]
        out[cond] = np.asarray(w, dtype=np.float32)
    meta = {"files": [c["file"] for c in clips], "labels": [c["label"] for c in clips],
            "clip_of_window": np.concatenate([np.full(len(c["idx"]), k) for k, c in enumerate(clips)]),
            "cache_index": np.concatenate([c["idx"] for c in clips])}
    return out, meta


# ---------------------------------------------------------------------------
# spectra
# ---------------------------------------------------------------------------
def cmd_spectra(_):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import analyze_logs as al
    import pandas as pd
    names = [s.strip() for s in (BASE / "labels.txt").read_text(encoding="utf-8").split("\n") if s.strip()]
    clips = clips_of_program()
    nfft = 2048
    f = np.fft.rfftfreq(nfft, 1 / SR)

    def psd(x):
        n = (len(x) - nfft) // (nfft // 2) + 1
        if n < 1:
            x, n = np.pad(x, (0, nfft - len(x))), 1
        fr = np.array([x[i * nfft // 2:i * nfft // 2 + nfft] for i in range(n)]) * np.hanning(nfft)
        return (np.abs(np.fft.rfft(fr, axis=1)) ** 2).mean(axis=0) / (np.hanning(nfft) ** 2).sum()

    H2 = response_curve(f) ** 2
    rows, spec = [], {}
    for cls in names:
        ps = [psd(c["x"] * 10 ** (GAIN_DB / 20)) for c in clips if names[c["label"]] == cls]
        src = np.mean(ps, axis=0)                                       # sınıfın 10 kaydının ortalama güç spektrumu
        rec = src * H2
        spec[cls] = (src, rec)
        tot_s, tot_r = src.sum(), rec.sum()
        lo = f < 500
        rows.append({"class": cls, "source_share_below_500hz": float(src[lo].sum() / tot_s), "phone_share_below_500hz": float(rec[lo].sum() / tot_r),
                     "source_centroid_hz": float((f * src).sum() / tot_s), "phone_centroid_hz": float((f * rec).sum() / tot_r),
                     "level_loss_db": float(10 * np.log10(tot_r / tot_s)),
                     "source_power_half_below_hz": float(f[np.searchsorted(np.cumsum(src) / tot_s, 0.5)]),
                     "phone_power_half_below_hz": float(f[np.searchsorted(np.cumsum(rec) / tot_r, 0.5)])})
    pd.DataFrame(rows).round(3).to_csv(OUT / "sinif_spektrum_ozeti.csv", index=False, encoding="utf-8")

    al.setup_style()
    # Üçte bir oktav yumuşatma: çizimde dar tepeler yerine bölgeler okunsun
    fc = 2 ** np.arange(np.log2(63), np.log2(8000), 1 / 6)

    def smooth(p):
        return np.array([p[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].mean() for c in fc])

    fig, axes = plt.subplots(2, 2, figsize=(al.SINGLE_COL_IN * 2.05, 4.2), sharex=True, sharey=True)
    c_src, c_rec = al.INK2, al.PATH_COLORS["cloud"]
    for ax, cls in zip(axes.ravel(), FOCUS):
        src, rec = (10 * np.log10(smooth(p) + 1e-20) for p in spec[cls])
        ax.plot(fc, src, color=c_src, lw=2, label="Kaynak dosya (çalınan)")
        ax.plot(fc, rec, color=c_rec, lw=2, label="Telefonda (ölçülen yanıtla tahmin)")
        ax.set_xscale("log")
        ax.set_title(cls, loc="left", color=al.INK)
        ax.set_xticks([125, 250, 500, 1000, 2000, 4000, 8000])
        ax.set_xticklabels(["125", "250", "500", "1k", "2k", "4k", "8k"])
        ax.minorticks_off()
    for ax in axes[1]:
        ax.set_xlabel("Frekans (Hz)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Güç yoğunluğu (dB)")
    lo = min(10 * np.log10(smooth(spec[c][1]) + 1e-20).min() for c in FOCUS)
    hi = max(10 * np.log10(smooth(spec[c][0]) + 1e-20).max() for c in FOCUS)
    axes[0, 0].set_ylim(max(lo, hi - 95) - 3, hi + 5)
    axes[0, 0].set_xlim(63, 8000)
    axes[0, 0].legend(loc="lower left", fontsize=6.5)
    fig.tight_layout()
    al.save(fig, OUT, "fig_sinif_spektrumlari")

    fig, ax = plt.subplots(figsize=(al.SINGLE_COL_IN, 2.2))
    z = np.load(OUT / "frekans_yaniti.npz")
    gdb = 10 * np.log10(np.maximum(z["g"], 1e-12))
    ax.plot(fc, 20 * np.log10(response_curve(fc)), color=c_rec, lw=1, alpha=0.6)
    ok = gdb > -110
    ax.plot(band_centers()[ok], gdb[ok], "o", color=c_rec, ms=4.5, mec="white", mew=0.8)
    ax.set_xscale("log")
    ax.set_xticks([125, 250, 500, 1000, 2000, 4000, 8000])
    ax.set_xticklabels(["125", "250", "500", "1k", "2k", "4k", "8k"])
    ax.minorticks_off()
    ax.set_xlim(63, 8000)
    ax.set_ylim(gdb[ok].max() - 60, gdb[ok].max() + 5)
    ax.set_xlabel("Frekans (Hz)")
    ax.set_ylabel("Kazanç (dB)")
    al.save(fig, OUT, "fig_frekans_yaniti")
    print(pd.DataFrame(rows).round(2).to_string(index=False))


# ---------------------------------------------------------------------------
# mel (Python 3.9), models, report
# ---------------------------------------------------------------------------
def cmd_mel(_):
    from train import extract_mel_spectrogram
    W, meta = build_windows()
    with np.load(BASE / "cache_10fold_v2/fold10.npz", allow_pickle=True) as z:
        ref = z["X"][meta["cache_index"]]
    Wo = np.load(BASE / "cache_10fold_wave/fold10_W.npy", mmap_mode="r")
    same = max(float(np.abs(np.asarray(extract_mel_spectrogram(np.asarray(Wo[i])), dtype=np.float32) - ref[k]).max())
               for k, i in enumerate(meta["cache_index"][:40]))
    print("özgün pencerelerde önbellekle en büyük Mel farkı:", same)
    if same != 0.0:
        raise SystemExit("Mel önbelleği yeniden üretilemedi")
    np.savez(OUT / "mel.npz", **{c: np.stack([np.asarray(extract_mel_spectrogram(w.astype(np.float32)), dtype=np.float32) for w in W[c]])
                                 for c in CONDITIONS})
    print({c: W[c].shape for c in CONDITIONS})


def cmd_models(_):
    import raw_audio as ra
    W, meta = build_windows()
    res = {}
    # Telefon modeli: telefondaki model.tflite (sha b7a96b36...), Mel -> norm_params
    import hashlib
    import tensorflow as tf
    sha = hashlib.sha256((BASE / "model.tflite").read_bytes()).hexdigest()
    nrm = json.loads((BASE / "norm_params.json").read_text(encoding="utf-8"))
    lo, hi = float(nrm["x_min"]), float(nrm["x_max"])
    it = tf.lite.Interpreter(model_path=str(BASE / "model.tflite"), num_threads=4)
    it.allocate_tensors()
    i_in, i_out = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]
    mel = np.load(OUT / "mel.npz")

    def tfl(X):
        out = []
        for m in X:
            it.set_tensor(i_in, (((m - lo) / (hi - lo)).astype(np.float32))[None, ..., None])
            it.invoke()
            out.append(it.get_tensor(i_out)[0].copy())
        return np.array(out)
    res["edge"] = {c: tfl(mel[c]) for c in CONDITIONS}
    with np.load(BASE / "results_10fold_v2/fold10_probs.npz") as z:
        ref = z["test_window_probs_tflite"][meta["cache_index"]]
    # "ozgun" koşulu 16 bit'e yuvarlanmış girdidir; saklanan olasılıklar float girdiyle hesaplandı, küçük fark beklenir
    with np.load(BASE / "cache_10fold_v2/fold10.npz") as z:
        d_edge = float(np.abs(tfl(z["X"][meta["cache_index"]]) - ref).max())
    # Sunucu modeli: CNN14 Fold 10, pencere başına RMS eşitleme (sunucudaki ön işleme)
    import torch
    import cnn14_server as c
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    sd = BASE / "results_10fold_server/models/fold10/model_state.pth"
    model = c.Cnn14(10)
    model.load_state_dict(torch.load(sd, map_location="cpu", weights_only=True), strict=True)
    model.to(dev).eval()
    target = json.loads((BASE / "results_10fold_server_rms/hedef_rms.json").read_text(encoding="utf-8"))["target_rms"]["10"]
    res["cloud"] = {cnd: c.predict(model, ra.rms_normalize(W[cnd], target)[0], dev) for cnd in CONDITIONS}
    with np.load(BASE / "results_10fold_server_rms/esitlemeli_ozgun/fold10_probs.npz") as z:
        d_cloud = float(np.abs(res["cloud"]["ozgun"] - z["test_window_probs"][meta["cache_index"]]).max())
    rms = {cnd: ra.window_rms(W[cnd]) for cnd in CONDITIONS}
    np.savez_compressed(OUT / "olasiliklar.npz", clip_of_window=meta["clip_of_window"], labels=np.array(meta["labels"]),
                        files=np.array(meta["files"]), **{f"{m}_{cnd}": res[m][cnd] for m in res for cnd in CONDITIONS},
                        **{f"rms_{cnd}": rms[cnd] for cnd in CONDITIONS})
    chk = {"phone_model_sha256": sha, "edge_max_abs_diff_vs_stored_tflite_probs": d_edge,
           "cloud_ozgun_max_abs_diff_vs_stored_probs": d_cloud, "device": str(dev), "cnn14_target_rms": target,
           "windows": int(len(meta["clip_of_window"])), "clips": len(meta["files"])}
    (OUT / "model_denetim.json").write_text(json.dumps(chk, indent=2) + "\n", encoding="utf-8")
    print(chk)
    if d_edge > 1e-4 or d_cloud > 1e-3:
        raise SystemExit("saklanan olasılıklar yeniden üretilemedi")


def cmd_report(_):
    import analyze_logs as al
    import pandas as pd
    import raw_audio as ra
    names = [s.strip() for s in (BASE / "labels.txt").read_text(encoding="utf-8").split("\n") if s.strip()]
    z = np.load(OUT / "olasiliklar.npz", allow_pickle=True)
    cw, labels = z["clip_of_window"], z["labels"]
    rows = []
    for m in ("edge", "cloud"):
        for cnd in CONDITIONS:
            P, silent = z[f"{m}_{cnd}"], z[f"rms_{cnd}"] < ra.RMS_FLOOR          # telefonda sessizlik kapısı: çıkarım yapılmaz
            for k, lab in enumerate(labels):
                s = (cw == k) & ~silent
                votes = pd.DataFrame({"raw_prediction": [names[a] for a in P[s].argmax(1)], "confidence": P[s].max(1)})
                rows.append({"mode": m, "condition": cnd, "label": names[lab], "windows": int(s.sum()),
                             "windows_silent": int(((cw == k) & silent).sum()),
                             "windows_correct": int((votes["raw_prediction"] == names[lab]).sum()),
                             "vote": al.clip_vote(votes) if len(votes) else "",
                             "correct": int(len(votes) > 0 and al.clip_vote(votes) == names[lab])})
    C = pd.DataFrame(rows)
    C.to_csv(OUT / "kayit_bazinda.csv", index=False, encoding="utf-8")
    acc = C.groupby(["mode", "condition", "label"]).agg(clip_acc=("correct", "mean"), windows=("windows", "sum"),
                                                        windows_correct=("windows_correct", "sum")).reset_index()
    tot = C.groupby(["mode", "condition"]).agg(clip_acc=("correct", "mean"), windows=("windows", "sum"), windows_correct=("windows_correct", "sum"),
                                               no_decision=("vote", lambda v: int((v == "").sum()))).reset_index()
    tot["window_acc"] = tot["windows_correct"] / tot["windows"]
    F = pd.read_csv(FIELD / "saha_dogrulugu.csv")
    F = F[F["source"] == "saha"]
    L = ["# Saha doğruluğundaki düşüşün teşhisi", "", "## Toplam (100 kayıt, çoğunluk oyu)", "",
         "| Mod | Sahada | " + " | ".join(TITLES[c][0] for c in CONDITIONS) + " |", "|---|" + "---|" * (len(CONDITIONS) + 1)]
    comp = []
    for m in ("edge", "cloud"):
        fa = F[(F["mode"] == m) & (F["label"] == "ALL")].iloc[0]
        t = tot[tot["mode"] == m].set_index("condition")
        L.append(f"| {m} | %{100 * fa['clip_acc']:.0f} | " + " | ".join(f"%{100 * t.loc[c, 'clip_acc']:.0f}" for c in CONDITIONS) + " |")
    L += ["", "## Sınıf bazında kayıt doğruluğu (%)", ""]
    for m in ("edge", "cloud"):
        L += [f"**{m}**", "", "| Sınıf | Sahada | " + " | ".join(TITLES[c][1] for c in CONDITIONS) + " |", "|---|" + "---|" * (len(CONDITIONS) + 1)]
        for cls in names:
            fa = F[(F["mode"] == m) & (F["label"] == cls)]["clip_acc"].iloc[0]
            a = acc[(acc["mode"] == m) & (acc["label"] == cls)].set_index("condition")["clip_acc"]
            L.append(f"| {cls} | {100 * fa:.0f} | " + " | ".join(f"{100 * a[c]:.0f}" for c in CONDITIONS) + " |")
            comp.append({"mode": m, "label": cls, "field": fa, **{c: a[c] for c in CONDITIONS}})
        L.append("")
    K = pd.DataFrame(comp)
    K.round(3).to_csv(OUT / "sinif_karsilastirma.csv", index=False, encoding="utf-8")
    L += ["## Sahadaki sınıf örüntüsü yeniden üretiliyor mu", "",
          "| Mod | Koşul | Sınıf doğruluklarının sahayla ilintisi | Ortalama mutlak fark (puan) |", "|---|---|---|---|"]
    stats = {}
    for m in ("edge", "cloud"):
        k = K[K["mode"] == m]
        for c in CONDITIONS:
            r = float(np.corrcoef(k["field"], k[c])[0, 1]) if k[c].std() > 0 else float("nan")
            mad = float(100 * np.abs(k["field"] - k[c]).mean())
            stats[f"{m}_{c}"] = {"r": r, "mean_abs_diff_points": mad}
            L.append(f"| {m} | {c} | {r:.2f} | {mad:.0f} |")
    (OUT / "ozet.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "karsilastirma.json").write_text(json.dumps({"totals": tot.round(4).to_dict("records"), "pattern": stats}, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print("\n".join(L))


# ---------------------------------------------------------------------------
# Aynı sınama, telefonun gerçek pencere zamanlarıyla
# ---------------------------------------------------------------------------
STREAM_CONDITIONS = ["protokol", "duzey", "yanit", "yanit_duz_alcak"]
STREAM_DIR = OUT / "_akis"                                              # büyük ara dosyalar; yeniden üretilebilir, saklanmaz


def stream_channel(x16: np.ndarray, cond: str) -> np.ndarray:
    """Çalınan akış (16 kHz, ortak kazanç içinde) -> telefondaki akış, 16 bit."""
    import raw_audio as ra
    import scipy.fft as sf
    z = np.load(RES / "frekans_yaniti.npz")
    if cond == "protokol":                                             # hoparlör yok: yalnızca pencere zamanları sahadaki gibi
        return ra.quantize_pcm16(x16)
    if cond == "duzey":
        y = x16 * 10 ** (json.loads((RES / "frekans_yaniti.json").read_text(encoding="utf-8"))["flat_gain_db"] / 20)
    else:
        n = sf.next_fast_len(len(x16) + SR, real=True)
        H = response_curve(sf.rfftfreq(n, 1 / SR), cond)
        y = sf.irfft(sf.rfft(x16, n) * H, n)[:len(x16)]
    y = y + np.random.default_rng(0).standard_normal(len(y)) * np.sqrt(float(z["n0"]))
    return ra.quantize_pcm16(y)


def cmd_stream(_):
    from scipy.signal import resample_poly
    STREAM_DIR.mkdir(parents=True, exist_ok=True)
    lg = lags()
    x16 = None
    for m in ("edge", "cloud"):
        r = load_field_run(RUNS[m], m, lg[m])
        if x16 is None:
            x16 = resample_poly(r["x"].astype(np.float64), 1, 3)
            for c in STREAM_CONDITIONS:
                np.save(STREAM_DIR / f"akis_{c}.npy", stream_channel(x16, c))
        else:
            assert len(resample_poly(r["x"][:48000].astype(np.float64), 1, 3)) == SR                 # aynı program (aynı tohum)
        inferred = (r["clip"] >= 0) & (r["path"] != "none") & (r["label"] != "_referans")
        e16 = np.round(r["n1"] / 3).astype(int)
        np.savez(OUT / f"akis_pencereler_{m}.npz", end16=e16[inferred], clip=r["clip"][inferred], label=r["label"][inferred].astype(str),
                 field_raw=r["raw"][inferred], field_path=r["path"][inferred], field_conf=r["conf"][inferred], field_rms=np.sqrt(r["y"][inferred]),
                 clip_file=r["sched"]["file"].astype(str).values[r["clip"][inferred]], duration_s=r["clip_len"][inferred])
        print(m, "çıkarım yapılan ve bir kayda düşen pencere:", int(inferred.sum()), "| yollar:", dict(zip(*np.unique(r["path"][inferred], return_counts=True))))


def stream_windows(mode: str, cond: str) -> np.ndarray:
    import raw_audio as ra
    s = np.load(STREAM_DIR / f"akis_{cond}.npy", mmap_mode="r")
    e = np.load(OUT / f"akis_pencereler_{mode}.npz")["end16"]
    return np.stack([ra.to_float(np.asarray(s[i - SR:i])) for i in e]).astype(np.float32)


def cmd_stream_mel(_):
    from train import extract_mel_spectrogram
    np.savez(OUT / "akis_mel_edge.npz", **{c: np.stack([np.asarray(extract_mel_spectrogram(w), dtype=np.float32) for w in stream_windows("edge", c)])
                                           for c in STREAM_CONDITIONS})
    print("Mel hazır")


def cmd_stream_models(_):
    import raw_audio as ra
    import tensorflow as tf
    nrm = json.loads((BASE / "norm_params.json").read_text(encoding="utf-8"))
    lo, hi = float(nrm["x_min"]), float(nrm["x_max"])
    it = tf.lite.Interpreter(model_path=str(BASE / "model.tflite"), num_threads=4)
    it.allocate_tensors()
    i_in, i_out = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]
    mel = np.load(OUT / "akis_mel_edge.npz")
    out = {}
    for c in STREAM_CONDITIONS:
        pr = []
        for m in mel[c]:
            it.set_tensor(i_in, (((m - lo) / (hi - lo)).astype(np.float32))[None, ..., None])
            it.invoke()
            pr.append(it.get_tensor(i_out)[0].copy())
        out[f"edge_{c}"] = np.array(pr)
    import torch
    import cnn14_server as cs
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = cs.Cnn14(10)
    model.load_state_dict(torch.load(BASE / "results_10fold_server/models/fold10/model_state.pth", map_location="cpu", weights_only=True), strict=True)
    model.to(dev).eval()
    target = json.loads((BASE / "results_10fold_server_rms/hedef_rms.json").read_text(encoding="utf-8"))["target_rms"]["10"]
    for c in STREAM_CONDITIONS:
        W = stream_windows("cloud", c)
        out[f"cloud_{c}"] = cs.predict(model, ra.rms_normalize(W, target)[0], dev)
        out[f"cloud_rms_{c}"] = ra.window_rms(W)
    np.savez_compressed(OUT / "akis_olasiliklar.npz", **out)
    print({k: v.shape for k, v in out.items()})


def cmd_stream_report(_):
    import analyze_logs as al
    import pandas as pd
    names = [s.strip() for s in (BASE / "labels.txt").read_text(encoding="utf-8").split("\n") if s.strip()]
    Pz = np.load(OUT / "akis_olasiliklar.npz")
    L = ["# Aynı sınama, telefonun gerçek pencere zamanlarıyla", "",
         "Her modda yalnızca sahada çıkarım yapılmış ve bir kayda düşen pencereler; benzetimde aynı pencereler, aynı çoğunluk oyu.", ""]
    rows, summ = [], {}
    for mode in ("edge", "cloud"):
        w = np.load(OUT / f"akis_pencereler_{mode}.npz", allow_pickle=True)
        fc = pd.read_csv(FIELD / mode / "field_clips.csv")
        fc = fc[fc["label"] != "_referans"] if "_referans" in set(fc["label"]) else fc
        preds = {"saha": w["field_raw"].astype(str)}
        preds.update({c: np.array(names)[Pz[f"{mode}_{c}"].argmax(1)] for c in STREAM_CONDITIONS})
        conf = {"saha": w["field_conf"]}
        conf.update({c: Pz[f"{mode}_{c}"].max(1) for c in STREAM_CONDITIONS})
        clips = pd.DataFrame({"clip": w["clip"], "label": w["label"].astype(str)}).drop_duplicates("clip")
        n_clips = int((fc["recorded"]).sum())
        for src in preds:
            for _, c in clips.iterrows():
                s = w["clip"] == c["clip"]
                v = al.clip_vote(pd.DataFrame({"raw_prediction": preds[src][s], "confidence": conf[src][s]}))
                rows.append({"mode": mode, "source": src, "clip": int(c["clip"]), "label": c["label"], "windows": int(s.sum()),
                             "windows_correct": int((preds[src][s] == c["label"]).sum()), "vote": v, "correct": int(v == c["label"])})
        R = pd.DataFrame([q for q in rows if q["mode"] == mode])
        # Sahada hiç çıkarım yapılmayan kayıtlar her iki tarafta da yanlış sayılır (analyze_logs ile aynı kural)
        per = R.groupby(["source", "label"])["correct"].sum().unstack(0) / 10.0
        tot = R.groupby("source").agg(correct=("correct", "sum"), windows=("windows", "sum"), windows_correct=("windows_correct", "sum"))
        cols = ["saha"] + STREAM_CONDITIONS
        L += [f"## {mode} ({'telefon modeli' if mode == 'edge' else 'CNN14'}; {len(w['clip'])} pencere, {len(clips)} kayıt, çalınan {n_clips})", "",
              "| Sınıf | Sahada | " + " | ".join(TITLES[c][2] for c in STREAM_CONDITIONS) + " |", "|---|" + "---|" * (len(STREAM_CONDITIONS) + 1)]
        for cls in names:
            L.append(f"| {cls} | " + " | ".join(f"{100 * per.loc[cls, c]:.0f}" for c in cols) + " |")
        L.append("| **Toplam (kayıt, %)** | " + " | ".join(f"**{tot.loc[c, 'correct'] / n_clips * 100:.0f}**" for c in cols) + " |")
        L.append("| Pencere doğruluğu (%) | " + " | ".join(f"{100 * tot.loc[c, 'windows_correct'] / tot.loc[c, 'windows']:.1f}" for c in cols) + " |")
        agree = {c: float((preds[c] == preds["saha"]).mean()) for c in STREAM_CONDITIONS}
        L.append("| Sahadaki kararla aynı pencere (%) | – | " + " | ".join(f"{100 * agree[c]:.1f}" for c in STREAM_CONDITIONS) + " |")
        pat = {c: {"r": float(np.corrcoef(per["saha"], per[c])[0, 1]), "mean_abs_diff_points": float(100 * np.abs(per["saha"] - per[c]).mean())}
               for c in STREAM_CONDITIONS}
        L.append("| Sınıf doğruluklarının sahayla ilintisi | – | " + " | ".join(f"{pat[c]['r']:.2f}" for c in STREAM_CONDITIONS) + " |")
        L.append("| Sınıf başına ortalama mutlak fark (puan) | – | " + " | ".join(f"{pat[c]['mean_abs_diff_points']:.0f}" for c in STREAM_CONDITIONS) + " |")
        L.append("")
        summ[mode] = {"clips_played": n_clips, "windows": int(len(w["clip"])),
                      "clip_acc": {c: float(tot.loc[c, "correct"] / n_clips) for c in cols},
                      "window_acc": {c: float(tot.loc[c, "windows_correct"] / tot.loc[c, "windows"]) for c in cols},
                      "window_agreement_with_field": agree, "pattern": pat}
    pd.DataFrame(rows).to_csv(OUT / "akis_kayit_bazinda.csv", index=False, encoding="utf-8")
    (OUT / "akis_karsilastirma.json").write_text(json.dumps(summ, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "ozet_akis.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cmds = {"response": cmd_response, "spectra": cmd_spectra, "mel": cmd_mel, "models": cmd_models, "report": cmd_report,
            "stream": cmd_stream, "stream-mel": cmd_stream_mel, "stream-models": cmd_stream_models, "stream-report": cmd_stream_report}
    ap.add_argument("cmd", choices=list(cmds))
    ap.add_argument("--set", choices=list(SETS), help="başka bir koşul kümesi; çıktılar <çıktı klasörü>/<küme>/ altına yazılır")
    ap.add_argument("--out", type=Path, help="çıktı klasörü (yalnızca sınama için; frekans_yaniti.* yine özgün klasörden okunur)")
    a = ap.parse_args()
    global OUT, STREAM_DIR, CONDITIONS, STREAM_CONDITIONS
    if a.out:
        OUT = a.out
    if a.set:
        if a.cmd in ("response", "spectra"):
            raise SystemExit("--set yalnızca mel, models, report ve stream* komutlarıyla kullanılır")
        OUT, CONDITIONS, STREAM_CONDITIONS = OUT / a.set, ["ozgun"] + SETS[a.set], ["protokol"] + SETS[a.set]
        OUT.mkdir(parents=True, exist_ok=True)
    STREAM_DIR = OUT / "_akis"
    if a.set:
        gains = {c: [round(float(v), 1) for v in variant_gains_db(c)] for c in SETS[a.set]}
        (OUT / "kosullar.json").write_text(json.dumps({"band_edges_hz": BAND_EDGES, "gain_db": gains}, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    cmds[a.cmd](None)


if __name__ == "__main__":
    sys.exit(main())
