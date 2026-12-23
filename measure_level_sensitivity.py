"""
CNN14'ün (Fold 10 modeli) ses düzeyine duyarlılığı, YALNIZCA doğrulama verisinde (Fold 1-9'dan ayrılan pencereler).
5. bölüm planı için yapıldı; RMS eşitleme kararından ÖNCEDİR. Buradaki eşitleme denemesinde alt sınır 1e-5'tir;
kullanılan son tanım raw_audio.py ve ON_KAYIT.md içindedir. Ekran kartı gerekir.
Çıktı: olcum_loglari/2026-12-16_ham_ses_on_olcumler/duzey_duyarliligi.txt
"""
import re, sys, numpy as np
sys.path.insert(0, ".")
import torch, cnn14_server as c, train_10fold_v2 as base
dev = "cuda"
metas = [np.load(c.MEL_DIR / f"fold{f}.npz") for f in range(1, 10)]
wy = np.concatenate([m["y_clip"][m["clip_idx"]] for m in metas]); wf = np.concatenate([m["fsid"][m["clip_idx"]] for m in metas])
vm, _ = base.group_val_split(wf, wy, 10, np.random.default_rng(52), c.VALIDATION_SPLIT)
X, tr_rms, o = [], [], 0
for f, m in zip(range(1, 10), metas):
    n = len(m["clip_idx"]); W = np.load(c.WAVE_DIR / f"fold{f}_W.npy", mmap_mode="r"); v = vm[o:o+n]; X.append(np.asarray(W[np.flatnonzero(v)]))
    for i in range(0, n, 2000):
        b = np.asarray(W[i:i+2000]); tr_rms.append(np.sqrt((b ** 2).mean(1))[~v[i:i+2000]])
    o += n
X = np.concatenate(X); tr_rms = np.concatenate(tr_rms); y = wy[vm]
z = np.load("results_10fold_server/fold10_probs.npz"); clip = z["val_window_clip"].astype(int); yc = z["val_clip_label"].astype(int)
assert np.array_equal(z["val_window_label"], y) and np.array_equal(z["val_window_fsid"], wf[vm])
model = c.Cnn14(10); model.load_state_dict(torch.load("results_10fold_server/models/fold10/model_state.pth", map_location="cpu", weights_only=True)); model.to(dev).eval()
def ev(x, t):
    p = c.predict(model, x.astype(np.float32), dev); s = np.zeros((len(yc), 10)); np.add.at(s, clip, p)
    print(f"{t:62s} pencere {100*(p.argmax(1)==y).mean():6.2f} | kayit {100*(s.argmax(1)==yc).mean():6.2f} | ozgunle ayni karar {100*(p.argmax(1)==p0.argmax(1)).mean():6.2f}" if p0 is not None else f"{t}: {100*(p.argmax(1)==y).mean():.2f}"); return p
p0 = None; p0 = ev(X, "ozgun"); print("saklanan dogrulama olasiliklariyla en buyuk fark: %.2e" % np.abs(p0 - z["val_window_probs"]).max())
q = lambda x: np.clip(np.round(x * 32768.0), -32768, 32767) / 32768.0
rms = lambda x: np.sqrt((x ** 2).mean(1, keepdims=True))
vr = float(np.median(rms(X))); T = float(np.median(tr_rms)); ph = 0.0026
print("RMS medyan: dogrulama %.4f | egitim %.4f | telefon (sesli) %.4f -> telefon/egitim %.1f dB" % (vr, T, ph, 20*np.log10(ph/T)))
ev(X, "ozgun duzey"); ev(q(X), "ozgun duzey, 16 bit")
for db in (-10, -20, -26, -30): ev(q(X * 10 ** (db / 20)), f"{db} dB, 16 bit")
g = 10 ** (-26 / 20); L = q(X * g)
ev(L / g, "-26 dB, 16 bit, sunucuda sabit +26 dB kazanc")
ev(L / np.maximum(rms(L), 1e-5) * T, "-26 dB, 16 bit, pencere basina RMS esitleme")
ev(X / np.maximum(rms(X), 1e-5) * T, "ozgun duzey, pencere basina RMS esitleme")
