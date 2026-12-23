"""
16 bit'e yuvarlamanın ve işlemcide çalıştırmanın saklanan (float32, ekran kartı) Fold 10 olasılıklarına etkisi.
Yalnızca sayısal tutarlılık; doğruluk hesaplanmaz. Eşitleme yok.
Çıktı: olcum_loglari/2026-12-16_ham_ses_on_olcumler/int16_etkisi.txt
"""
import sys, numpy as np; sys.path.insert(0, ".")
import torch, cnn14_server as c
torch.set_num_threads(4)
W = np.load(c.WAVE_DIR / "fold10_W.npy"); ref = np.load("results_10fold_server/fold10_probs.npz")["test_window_probs"]
m = c.Cnn14(10); m.load_state_dict(torch.load("results_10fold_server/models/fold10/model_state.pth", map_location="cpu", weights_only=True)); m.eval()
print("pencere", len(W), "| |x|>1 olan ornek iceren pencere:", int((np.abs(W).max(1) > 32767/32768).sum()))
ii = np.sort(np.random.default_rng(0).choice(len(W), 1000, replace=False))
def run(x): return np.concatenate([torch.softmax(m(torch.from_numpy(x[k:k+1])), 1).numpy() for k in range(len(x))])
with torch.no_grad():
    for t, x in (("islemci, float", W[ii]), ("islemci, 16 bit", (np.clip(np.round(W[ii] * 32768.0), -32768, 32767) / 32768.0).astype(np.float32))):
        d = np.abs(run(x) - ref[ii]).max(1); p = run(x)
        print(f"{t}: ayni karar {(p.argmax(1)==ref[ii].argmax(1)).sum()}/1000 | fark medyan {np.median(d):.1e} %99 {np.percentile(d,99):.1e} en buyuk {d.max():.1e}")
