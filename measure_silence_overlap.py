"""
İki sessizlik ölçütünün (RMS < 0,0003 ve ortalama Mel < -65 dB) örtüşmesi: UrbanSound8K pencereleri ve
15 Aralık 2026 telefon kaydı (logcat). 5. bölüm planı için; yalnızca okur, model çalıştırmaz.
Çıktı: olcum_loglari/2026-12-16_ham_ses_on_olcumler/sessizlik_ortusmesi.txt (standart çıktı yönlendirilerek).
"""
import re, numpy as np
R, M = 3e-4, -65.0
names = open("labels.txt", encoding="utf-8").read().split()
rms, mel, y, zf = [], [], [], []
for f in range(1, 11):
    with np.load(f"cache_10fold_v2/fold{f}.npz") as z:
        X = z["X"]; yc = z["y_clip"]; ci = z["clip_idx"]
        mel.append(X.reshape(len(X), -1).mean(1, dtype=np.float64)); y.append(yc[ci])
    W = np.load(f"cache_10fold_wave/fold{f}_W.npy", mmap_mode="r")
    for i in range(0, len(W), 2000):
        b = np.asarray(W[i:i+2000]); q = np.clip(np.round(b * 32768.0), -32768, 32767)
        rms.append(np.sqrt(((q / 32768.0) ** 2).mean(1))); zf.append((q == 0).mean(1))
rms = np.concatenate(rms); mel = np.concatenate(mel); y = np.concatenate(y); zf = np.concatenate(zf)
def tab(r, m, t):
    a, b = r < R, m < M
    print(f"{t}: n={len(r)} | ikisi de {(a&b).sum()} | yalniz RMS {(a&~b).sum()} | yalniz Mel {(~a&b).sum()} | hicbiri {(~a&~b).sum()}")
    return a, b
print("=== UrbanSound8K, 10 kat, tum 1 sn pencereler (16 bit'e yuvarlanmis) ===")
a, b = tab(rms, mel, "US8K")
o = ~a & b
for c in range(10):
    k = y == c
    print(f"  {names[c]:17s} n={k.sum():6d} RMS<esik {(a&k).sum():4d} | yalniz Mel {(o&k).sum():4d}")
if o.any(): print("yalniz Mel: RMS medyan %.4f [min %.5f max %.4f] | sifir ornek orani medyan %.2f" % (np.median(rms[o]), rms[o].min(), rms[o].max(), np.median(zf[o])))
if (a&~b).any(): print("yalniz RMS: Mel medyan %.1f | RMS medyan %.6f | tumu sifir pencere %d" % (np.median(mel[a&~b]), np.median(rms[a&~b]), (zf[a&~b] == 1).sum()))
print("RMS yuzdelikleri (5/25/50/75/95):", np.round(np.percentile(rms, [5,25,50,75,95]), 5).tolist())
print("Mel ort. yuzdelikleri (0.1/1/5/50/95):", np.round(np.percentile(mel, [.1,1,5,50,95]), 1).tolist())
print("=== Telefon, 15 Aralik logcat ===")
num = lambda s: float(s.replace(",", "."))
rows, cur = [], None
for line in open("olcum_loglari/2026-12-15_model_dogrulama/logcat.txt", encoding="utf-8", errors="replace"):
    p = line.split(); tid = p[3] if len(p) > 3 else ""
    if (m := re.search(r"Raw PCM min=(-?\d+) max=(-?\d+), RMS=([\d.,]+), samples", line)):
        cur = dict(t=p[1], lo=int(m[1]), hi=int(m[2]), rms=num(m[3].rstrip(",")), mel=None, gate=False); rows.append(cur)
    elif (m := re.search(r"Silence gate: rms=([\d.,]+) mel=(-?[\d.,]+), skipping", line)) and cur: cur["mel"] = num(m[2]); cur["gate"] = True
    elif (m := re.search(r"\[MEL in\] shape=\S+ min=\S+ max=\S+ mean=(-?[\d.,]+)", line)) and cur and cur["mel"] is None: cur["mel"] = num(m[1])
ok = [r for r in rows if r["mel"] is not None]
print("pencere", len(rows), "| Mel degeri eslesen", len(ok), "| kapinin eledigi", sum(r["gate"] for r in rows))
pr = np.array([r["rms"] for r in ok]); pm = np.array([r["mel"] for r in ok]); g = np.array([r["gate"] for r in ok])
tab(pr, pm, "telefon")
print("sesli pencereler RMS (5/25/50/75/95):", np.round(np.percentile(pr[~g], [5,25,50,75,95]), 5).tolist(), "| en buyuk |PCM| medyan", np.median([max(-r["lo"], r["hi"]) for r, k in zip(ok, g) if not k]))
print("sessiz pencereler RMS (5/50/95):", np.round(np.percentile(pr[g], [5,50,95]), 6).tolist(), "| Mel ort. araligi", pm.min(), pm.max())
