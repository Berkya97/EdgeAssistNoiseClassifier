import json, sys, numpy as np, pandas as pd; from pathlib import Path
sys.path.insert(0, "."); import play_known_sounds as p, analyze_logs as al
D = Path("olcum_loglari/2026-12-17_saha_deneme"); prog = al.load_program(next(D.glob("program_*.csv")))
d = al.load_log(D / "telefon/inference_log_20261217_211333.csv"); d = d[d.session_id == 1797532752832].copy()
off, lag = prog["meta"]["clock_offset_ms"], 65.0; we = al.window_end_ms(d) - off - lag; ws = we - 1000
env = prog["env"]; t0, st = float(env["start_ms"]), float(env["step_ms"]); cum = np.r_[0, np.cumsum(env["rms"].astype(float) ** 2)]; grid = t0 + st * np.arange(len(cum))
pw = 10 * np.log10(np.maximum((np.interp(we, grid, cum) - np.interp(ws, grid, cum)) * st / 1000, 1e-12)); ph = 20 * np.log10(np.maximum(d.rms.values, 1e-9))
s = prog["sched"]; i = np.clip(np.searchsorted(s.end_ms.values, ws, side="right"), 0, len(s) - 1)
ok = (np.minimum(we, s.end_ms.values[i]) - np.maximum(ws, s.start_ms.values[i])) >= 0.85 * np.minimum(s.end_ms.values[i] - s.start_ms.values[i], 1000)
loss = pd.DataFrame({"label": s.label.values[i][ok], "clip": i[ok], "cal": pw[ok], "tel": ph[ok]}); loss["kayip"] = loss.tel - loss.cal
pc = loss[loss.tel > -80].groupby(["label", "clip"]).kayip.median(); print("hoparlor->telefon kaybi (dB, calinan duzeye gore), kayit basina medyan:\n", pc.round(1).to_string()); cl = pc.drop("_referans", level=0); print("kayitlar: medyan %.1f, en az %.1f, en cok %.1f | ozgun dosyaya gore -3 dB daha" % (cl.median(), cl.max(), cl.min()))
G = 20 * np.log10(3e-4)                                  # sessizlik kapisi
for pcs, seed in ((10, 1),):
    clips = p.choose_clips(10, pcs, seed); rows = []
    for c in clips:
        x = p.load_clip(c["slice_file_name"], 10) * 10 ** (-3 / 20); n = p.SR
        w = [x] if len(x) <= n else [x[a: a + n] for a in range(0, len(x) - n + 1, n // 4)]
        lv = np.array([10 * np.log10(max((v ** 2).sum() / n, 1e-12)) for v in w])
        # sinifin denemedeki kaybi; siniflar arasi belirsizlik icin en kotu sinif da denenir
        rows.append((c["class"], lv, cl[c["class"]].median(), cl.min()))
    for name, up in (("%70 (simdiki)", 0.0), ("%80", None), ("%100", 5.33)):
        if up is None: continue
        for tag, k in (("sinif kaybi", 2), ("en kotu kayip", 3)):
            sil = [(c, float((lv + r + up < G).mean())) for (c, lv, r) in ((q[0], q[1], q[k]) for q in rows)]
            full = [c for c, f in sil if f == 1]; print(f"{name:14s} {tag:14s}: tum pencereleri sessiz kayit {len(full)}/100 {pd.Series(full).value_counts().to_dict()}, sessiz pencere payi %{100 * np.mean([f for _, f in sil]):.1f}")
q = d[(ph < -80)]; print("sessiz aralik: medyan %.1f dB, %%95 %.1f dB, kapi %.1f dB" % (np.median(ph[ph < -80]), np.percentile(ph[ph < -80], 95), G))
