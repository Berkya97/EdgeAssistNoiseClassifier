"""
Sunucu modeli adayı 2 (seçenek B): PANNs CNN14 (16 kHz), uçtan uca ince ayar. PyTorch.
Ön kayıt: on_egitimli_denemeleri_server/ON_KAYIT.md

Ağırlıklar: pretrained_models/panns/Cnn14_16k_mAP=0.438.pth (Zenodo 3987831, CC BY 4.0; AudioSet).
Mimari, qiuqiangkong/audioset_tagging_cnn (MIT) deposundaki Cnn14_16k tanımını izler; o depo
`torchlibrosa` ister (kurulu değil), bu yüzden model burada aynı parametre adlarıyla yeniden
tanımlanır ve kontrol noktası strict=True ile yüklenir. Ön işleme (STFT ve Mel süzgeçleri)
kontrol noktasının içindeki tensörlerle yapılır: STFT 512 / adım 160 (Hann, ortalanmış, yansıtmalı
dolgu), güç spektrumu, 64 Mel bandı (50-8000 Hz), 10*log10.

Veri ve ayrım telefon tarif denemesiyle aynıdır (train_10fold_v2.run_fold ile aynı sırada aynı
rastgele çekilişler): aynı kaynak bazlı doğrulama kümesi, aynı eğitim pencereleri (özgün + çoğaltılmış
kopya), aynı mixup eşleşmeleri ve λ değerleri (burada dalga biçimi üzerinde).

Alt komutlar:
    check                 kontrol noktası yükleme ve AudioSet etiketleri denetimi (eğitim katlarından)
    train --val-only ...  doğrulama denemesi: Fold 10 ayrımının eğitim katları, test katı yüklenmez
    train --folds ...     resmi 10 kat: her katta diğer 9 katla ince ayar, sonra test katında değerlendirme
                          (tek orta pencere, pencere oylaması, pencere bazında); tarif --val-only ile aynı.
                          --expect-val-from ile Fold 10'un doğrulama eğrisi denemeyle karşılaştırılır.
    time --run KLASOR     işlemcide pencere başına uçtan uca çıkarım süresi
"""

import argparse
import gc
import hashlib
import json
import os
import pickle
import platform
import re
import sys
import time
import types
import warnings
from pathlib import Path

import numpy as np

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import torch                       # noqa: E402
import torch.nn as nn              # noqa: E402
import torch.nn.functional as F    # noqa: E402

import train_10fold_v2 as base     # noqa: E402  (üst düzeyde yalnızca numpy içe aktarır)

BASE_DIR = Path(__file__).resolve().parent
PANNS_DIR = BASE_DIR / "pretrained_models" / "panns"
CKPT = PANNS_DIR / "Cnn14_16k_mAP=0.438.pth"
CKPT_MD5 = "362fc5ff18f1d6ad2f6d464b45893f2c"      # Zenodo kaydındaki değer
WAVE_DIR = BASE_DIR / "cache_10fold_wave"
MEL_DIR = BASE_DIR / "cache_10fold_v2"             # yalnızca eşleşme dizileri okunur (etiket, fsID, kayıt adı)

# --- Tarif (ON_KAYIT.md; sonuçlar görülmeden sabitlendi) ---
EPOCHS = 10
WARMUP_EPOCHS = 2
PEAK_LR = 1e-4
BATCH_SIZE = 64
LABEL_SMOOTHING = 0.1
MIXUP_ALPHA = 0.1
VALIDATION_SPLIT = 0.1
NUM_CLASSES = 10
ALL_FOLDS = list(range(1, 11))
TEST_FOLD = 10                                     # varsayılan kat (doğrulama denemesi ve sunucu adayı: Fold 1-9 eğitim)
# Fold 10 denetimi (resmi koşu, koşudan önce sabitlendi): yapısal alanlar birebir aynı olmalı; son epoch'ta
# pencere ya da kayıt bazında doğrulama doğruluğu denemeden bu kadar puandan fazla ayrılırsa koşu durur.
VAL_CHECK_TOL_POINTS = 2.0
SR, WIN = 16000, 16000
N_FFT, HOP, MEL_BINS = 512, 160, 64


def check_shared_constants():
    """train.py içe aktarılamaz (TensorFlow ve PyTorch aynı süreçte); ortak sabitler metinden denetlenir."""
    src = (BASE_DIR / "train.py").read_text(encoding="utf-8")
    want = {"BATCH_SIZE": BATCH_SIZE, "LABEL_SMOOTHING": LABEL_SMOOTHING, "MIXUP_ALPHA": MIXUP_ALPHA,
            "VALIDATION_SPLIT": VALIDATION_SPLIT}
    for k, v in want.items():
        m = re.search(rf"^{k}\s*=\s*([0-9.eE+-]+)", src, flags=re.M)
        assert m and float(m.group(1)) == float(v), f"train.py {k} = {m.group(1) if m else None}, burada {v}"
    assert base.SR == SR and base.WIN == WIN and base.SEED_BASE == 42


# ---------------------------------------------------------------------------
# Model (parametre adları PANNs kontrol noktasıyla aynı)
# ---------------------------------------------------------------------------
class _STFT(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv_real = nn.Conv1d(1, N_FFT // 2 + 1, N_FFT, stride=HOP, padding=0, bias=False)
        self.conv_imag = nn.Conv1d(1, N_FFT // 2 + 1, N_FFT, stride=HOP, padding=0, bias=False)

    def forward(self, x):                                       # (B, T)
        x = F.pad(x[:, None, :], (N_FFT // 2, N_FFT // 2), mode="reflect")
        return self.conv_real(x), self.conv_imag(x)             # (B, F, kare)


class _Spectrogram(nn.Module):
    def __init__(self):
        super().__init__()
        self.stft = _STFT()

    def forward(self, x):
        real, imag = self.stft(x)
        return (real ** 2 + imag ** 2).transpose(1, 2)[:, None]  # (B, 1, kare, F), güç spektrumu


class _Logmel(nn.Module):
    def __init__(self):
        super().__init__()
        self.melW = nn.Parameter(torch.zeros(N_FFT // 2 + 1, MEL_BINS), requires_grad=False)

    def forward(self, x):
        return 10.0 * torch.log10(torch.clamp(torch.matmul(x, self.melW), min=1e-10))


class ConvBlock(nn.Module):
    def __init__(self, cin, cout):
        super().__init__()
        self.conv1 = nn.Conv2d(cin, cout, 3, 1, 1, bias=False)
        self.conv2 = nn.Conv2d(cout, cout, 3, 1, 1, bias=False)
        self.bn1 = nn.BatchNorm2d(cout)
        self.bn2 = nn.BatchNorm2d(cout)

    def forward(self, x, pool):
        x = F.relu_(self.bn1(self.conv1(x)))
        x = F.relu_(self.bn2(self.conv2(x)))
        return F.avg_pool2d(x, kernel_size=pool)


class Cnn14(nn.Module):
    def __init__(self, classes_num=527):
        super().__init__()
        self.spectrogram_extractor = _Spectrogram()
        self.logmel_extractor = _Logmel()
        self.bn0 = nn.BatchNorm2d(MEL_BINS)
        ch = [1, 64, 128, 256, 512, 1024, 2048]
        for i in range(6):
            setattr(self, f"conv_block{i + 1}", ConvBlock(ch[i], ch[i + 1]))
        self.fc1 = nn.Linear(2048, 2048)
        self.fc_audioset = nn.Linear(2048, classes_num)          # ince ayarda 10 sınıflı katmanla değiştirilir
        for p in self.spectrogram_extractor.parameters():        # PANNs'te de dondurulmuş
            p.requires_grad = False

    def logmel(self, wave):                                      # (B, 16000) -> (B, 1, kare, mel); server.py süreyi ayrı ölçer
        return self.logmel_extractor(self.spectrogram_extractor(wave))

    def embed(self, wave):                                       # (B, 16000) -> (B, 2048), dropout uygulanmış
        return self.embed_logmel(self.logmel(wave))

    def embed_logmel(self, x):                                   # (B, 1, kare, mel) -> (B, 2048)
        x = self.bn0(x.transpose(1, 3)).transpose(1, 3)
        for i in range(6):
            x = getattr(self, f"conv_block{i + 1}")(x, (2, 2) if i < 5 else (1, 1))
            x = F.dropout(x, p=0.2, training=self.training)
        x = torch.mean(x, dim=3)
        x = torch.max(x, dim=2)[0] + torch.mean(x, dim=2)
        x = F.dropout(x, p=0.5, training=self.training)
        x = F.relu_(self.fc1(x))
        return F.dropout(x, p=0.5, training=self.training)       # PANNs Transfer_Cnn14: yeni katman bunun üstünde

    def forward(self, wave):
        return self.fc_audioset(self.embed(wave))                # logit


def file_digest(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


class _RestrictedUnpickler(pickle.Unpickler):
    """Kontrol noktası eski (zip olmayan) PyTorch biçiminde ve 'sampler' alanında NumPy dizileri taşıyor;
    torch.load(weights_only=True) bunları reddediyor. weights_only=False ise dosyadaki her türü
    çalıştırırdı. Bunun yerine yalnızca dosyada gerçekten geçen (pickletools ile, çalıştırılmadan
    listelenen) sekiz zararsız kurucuya izin verilir; başka bir ad çıkarsa yükleme durur."""
    ALLOWED = {("collections", "OrderedDict"), ("torch._utils", "_rebuild_tensor_v2"),
               ("torch", "FloatStorage"), ("torch", "LongStorage"),
               ("numpy.core.multiarray", "_reconstruct"), ("numpy", "ndarray"), ("numpy", "dtype"),
               ("_codecs", "encode")}

    def find_class(self, module, name):
        if (module, name) not in self.ALLOWED:
            raise pickle.UnpicklingError(f"izin verilmeyen tür: {module}.{name}")
        return super().find_class(module, name)


_restricted_pickle = types.SimpleNamespace(
    __name__="restricted_pickle", Unpickler=_RestrictedUnpickler,
    load=lambda f, **kw: _RestrictedUnpickler(f, **kw).load())


def load_pretrained():
    """AudioSet başlıklı (527 sınıf) ön eğitimli modeli döndürür. Kontrol noktası kısıtlı okuyucuyla okunur."""
    md5 = file_digest(CKPT, "md5")
    if md5 != CKPT_MD5:
        raise SystemExit(f"kontrol noktası MD5 uyuşmuyor: {md5} (beklenen {CKPT_MD5})")
    ck = torch.load(CKPT, map_location="cpu", weights_only=False, pickle_module=_restricted_pickle)
    sd = ck["model"] if isinstance(ck, dict) and "model" in ck else ck
    model = Cnn14(527)
    res = model.load_state_dict(sd, strict=True)
    info = {"checkpoint": str(CKPT.relative_to(BASE_DIR)), "md5": md5, "sha256": file_digest(CKPT, "sha256"),
            "tensors": len(sd), "missing": list(res.missing_keys), "unexpected": list(res.unexpected_keys),
            "iteration": int(ck["iteration"]) if isinstance(ck, dict) and "iteration" in ck else None,
            "params_audioset_head": int(sum(p.numel() for p in model.parameters()))}
    return model, info


def audioset_names():
    import csv
    with open(PANNS_DIR / "class_labels_indices.csv", newline="", encoding="utf-8") as fh:
        return [r[2] for r in list(csv.reader(fh))[1:]]


def us8k_class_names():
    import csv
    with open(BASE_DIR / "UrbanSound8K" / "metadata" / "UrbanSound8K.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    m = {int(r["classID"]): r["class"] for r in rows}
    return [m[i] for i in range(NUM_CLASSES)]


# ---------------------------------------------------------------------------
def cmd_check(args):
    model, info = load_pretrained()
    print("kontrol noktası:", info)
    model.eval()
    names = audioset_names()
    assert len(names) == 527
    W = np.load(WAVE_DIR / "fold1_W.npy", mmap_mode="r")
    z = np.load(MEL_DIR / "fold1.npz")
    win_y = z["y_clip"][z["clip_idx"]]
    rng = np.random.default_rng(0)
    rep = {"checkpoint": info, "audioset_top": {}}
    with torch.no_grad():
        x = torch.from_numpy(np.ascontiguousarray(W[:4]))
        lm = model.logmel_extractor(model.spectrogram_extractor(x))
        rep["logmel_shape"] = list(lm.shape)
        # bağımsız ön işleme denetimi: torch.stft ile aynı güç spektrumu mu?
        ref = torch.stft(x, N_FFT, HOP, N_FFT, window=torch.hann_window(N_FFT, periodic=True), center=True,
                         pad_mode="reflect", return_complex=True).abs() ** 2          # (B, F, kare)
        mine = model.spectrogram_extractor(x)[:, 0].transpose(1, 2)
        rep["stft_power_max_rel_diff_vs_torch_stft"] = float(((mine - ref).abs().max() / ref.abs().max()))
        print("log-Mel biçimi:", rep["logmel_shape"], "| torch.stft ile en büyük göreli fark:",
              rep["stft_power_max_rel_diff_vs_torch_stft"])
        print("\nUrbanSound8K sınıfı -> CNN14'ün en yüksek ortalama skor verdiği 5 AudioSet sınıfı (Fold 1, 200'er pencere)")
        for c, cname in enumerate(us8k_class_names()):
            ii = np.flatnonzero(win_y == c)
            ii = np.sort(rng.choice(ii, min(200, len(ii)), replace=False))
            s = torch.sigmoid(model(torch.from_numpy(np.ascontiguousarray(W[ii])))).mean(0).numpy()
            top = np.argsort(s)[::-1][:5]
            rep["audioset_top"][cname] = [[names[t], round(float(s[t]), 3)] for t in top]
            print(f"  {cname:17s} " + " | ".join(f"{names[t]} {s[t]:.2f}" for t in top))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("yazıldı:", out)


# ---------------------------------------------------------------------------
def load_split(seed, train_folds, same_split_as=None):
    """train_10fold_v2.run_fold ile aynı sırada aynı çekilişler: ayrım, karıştırma, mixup eşleşmeleri."""
    metas = [np.load(MEL_DIR / f"fold{f}.npz") for f in train_folds]
    parts = [{k: m[k] for k in ("y_clip", "clip_idx", "fsid", "names")} for m in metas]
    win_y = np.concatenate([p["y_clip"][p["clip_idx"]] for p in parts])
    win_fsid = np.concatenate([p["fsid"][p["clip_idx"]] for p in parts])
    offs = np.cumsum([0] + [len(p["y_clip"]) for p in parts])[:-1]
    win_clip = np.concatenate([o + p["clip_idx"] for o, p in zip(offs, parts)])
    clip_names = np.concatenate([p["names"] for p in parts])
    n_train_clips = int(sum(len(p["y_clip"]) for p in parts))
    rng = np.random.default_rng(seed)
    val_mask, val_fsids = base.group_val_split(win_fsid, win_y, NUM_CLASSES, rng, VALIDATION_SPLIT)
    tr = ~val_mask
    assert not set(np.unique(win_fsid[tr])) & set(np.unique(win_fsid[val_mask])), "fsID sızıntısı"
    y_val, val_fsid_w = win_y[val_mask], win_fsid[val_mask]
    val_clips, val_first, val_clip_dense = np.unique(win_clip[val_mask], return_index=True, return_inverse=True)
    y_val_clip = y_val[val_first]
    same = None
    if same_split_as:
        with np.load(same_split_as) as z:
            same = bool(np.array_equal(z["val_window_fsid"], val_fsid_w)
                        and np.array_equal(z["val_window_label"], y_val)
                        and np.array_equal(z["val_window_clip"], val_clip_dense)
                        and np.array_equal(z["val_clip_name"], clip_names[val_clips]))
        print(f"doğrulama ayrımı {same_split_as} ile aynı: {same}", flush=True)
        if not same:
            raise SystemExit("Doğrulama ayrımı referans koşuyla aynı değil; durduruldu.")
    n_tr = int(tr.sum())
    y_tr = np.concatenate([win_y[tr], win_y[tr]])
    n = 2 * n_tr
    idx = rng.permutation(n)                                   # run_fold: X_tr = X_tr[idx]
    indices = rng.permutation(n)                               # mixup_chunked
    lam = rng.beta(MIXUP_ALPHA, MIXUP_ALPHA, size=(n, 1, 1, 1)).astype(np.float32).reshape(n)
    a, b = idx, idx[indices]                                   # örnek k = lam[k]*X[a[k]] + (1-lam[k])*X[b[k]]

    # Dalga biçimleri: önce özgün pencereler, sonra çoğaltılmış kopyalar (run_fold: concat([X[tr], Xa[tr]]))
    X_tr = np.empty((n, WIN), dtype=np.float32)
    X_val = np.empty((int(val_mask.sum()), WIN), dtype=np.float32)
    o = pt = pv = 0
    for f, p in zip(train_folds, parts):
        m = len(p["clip_idx"])
        t, v = tr[o:o + m], val_mask[o:o + m]
        W = np.load(WAVE_DIR / f"fold{f}_W.npy", mmap_mode="r")
        Wa = np.load(WAVE_DIR / f"fold{f}_Wa.npy", mmap_mode="r")
        assert len(W) == m and len(Wa) == m
        k = int(t.sum())
        X_tr[pt:pt + k] = W[t]
        X_tr[n_tr + pt:n_tr + pt + k] = Wa[t]
        X_val[pv:pv + int(v.sum())] = W[v]
        pt += k
        pv += int(v.sum())
        o += m
    assert pt == n_tr and pv == len(X_val)
    return dict(X_tr=X_tr, y_tr=y_tr, a=a, b=b, lam=lam, X_val=X_val, y_val=y_val, val_fsid_w=val_fsid_w,
                val_clip_dense=val_clip_dense, y_val_clip=y_val_clip, val_clip_names=clip_names[val_clips],
                n_tr_orig=n_tr, n_train_clips=n_train_clips, val_fsids=val_fsids, val_mask_mean=float(val_mask.mean()),
                train_sources=int(len(np.unique(win_fsid[tr]))), same_split=same,
                train_fsids=np.unique(win_fsid[tr]),
                train_windows_per_class=[int((win_y[tr] == c).sum()) for c in range(NUM_CLASSES)])


def load_test(fold):
    """Test katı: tüm pencereler (W) ve kayıt başına orta pencere (Wc); eşleşme dizileri Mel önbelleğinden
    (cache_10fold_wave, cache_10fold_v2 ile aynı pencere düzeninde; build_wave_cache.py denetledi)."""
    with np.load(MEL_DIR / f"fold{fold}.npz") as z:
        meta = {k: z[k] for k in ("y_clip", "clip_idx", "fsid", "names", "counts", "start_sample")}
    W = np.load(WAVE_DIR / f"fold{fold}_W.npy")                  # belleğe (yaklaşık 0,4 GB); memmap salt okunur uyarısı verir
    Wc = np.load(WAVE_DIR / f"fold{fold}_Wc.npy")
    assert len(W) == len(meta["clip_idx"]) and len(Wc) == len(meta["y_clip"]), "test önbelleği düzeni uyuşmuyor"
    return meta, W, Wc


def predict(model, X, dev, batch=256):
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(X), batch):
            xb = torch.from_numpy(np.ascontiguousarray(X[i:i + batch]))      # memmap dilimi için kopya; dizi için aynı
            out.append(torch.softmax(model(xb.to(dev)), dim=1).float().cpu().numpy())
    return np.concatenate(out)


def smoothed_ce(probs, y_int):
    """Keras CategoricalCrossentropy(label_smoothing) ile aynı tanım (one-hot hedefler için)."""
    t = np.full(probs.shape, LABEL_SMOOTHING / NUM_CLASSES, dtype=np.float64)
    t[np.arange(len(y_int)), y_int] += 1.0 - LABEL_SMOOTHING
    return float(-(t * np.log(np.clip(probs.astype(np.float64), 1e-7, 1.0))).sum(1).mean())


class Tee:
    def __init__(self, path):
        self.f = open(path, "a", encoding="utf-8")
        self.out = sys.stdout

    def write(self, s):
        self.out.write(s)
        self.f.write(s)

    def flush(self):
        self.out.flush()
        self.f.flush()


def env_info():
    return {"torch": torch.__version__, "cuda": torch.version.cuda, "cudnn": torch.backends.cudnn.version(),
            "gpu": torch.cuda.get_device_name(0), "python": sys.version.split()[0], "numpy": np.__version__,
            "platform": platform.platform(), "cudnn_deterministic": True, "cudnn_benchmark": False,
            "use_deterministic_algorithms": "True (warn_only)", "amp": False}


def check_val_against_trial(res, probs_val, y_val, ref_dir: Path, fold: int) -> dict:
    """Katın doğrulama eğrisini doğrulama denemesininkiyle (--val-only çıktısı) karşılaştırır. Yalnızca doğrulama
    verisi okunur. Ekran kartında bit düzeyinde aynılık garanti değildir; bu yüzden iki düzey raporlanır:
    'identical' (her şey birebir) ve 'significant_difference' (yapısal alanlardan biri farklı ya da son epoch'ta
    pencere / kayıt bazında doğruluk VAL_CHECK_TOL_POINTS puandan fazla ayrılıyor). İkincisi koşuyu durdurur."""
    ref = json.loads((ref_dir / f"fold{fold}_valonly.json").read_text(encoding="utf-8"))
    with np.load(ref_dir / f"fold{fold}_val_epochs.npz") as z:
        ref_last, ref_label = z["val_window_probs_epochs"][-1], z["val_window_label"]
    structural = {
        "epochs_equal": res["epochs_trained"] == ref["epochs_trained"],
        "seed_equal": res["seed"] == ref["seed"],
        "train_folds_equal": res["train_folds"] == ref["train_folds"],
        "train_samples_equal": res["train_samples"] == ref["train_samples"],
        "schedule_equal": res["schedule"] == ref["schedule"],
        "val_labels_equal": bool(np.array_equal(ref_label, y_val)),
        "reference_not_smoke": not ref.get("smoke", False),
        "this_run_not_smoke": not res.get("smoke", False),
    }
    exact = {f"history.{k}": res["history"][k] == ref["history"][k] for k in ("loss", "accuracy", "val_loss", "val_accuracy")}
    for k in ("val_window_accuracy_per_epoch", "val_clip_voting_accuracy_per_epoch"):
        exact[k] = res[k] == ref[k]
    same_shape = ref_last.shape == probs_val.shape
    exact["final_val_probs_bitwise"] = bool(same_shape and np.array_equal(ref_last, probs_val))
    last = {}
    for name, k in (("window", "val_window_accuracy_per_epoch"), ("clip", "val_clip_voting_accuracy_per_epoch")):
        new, old = 100 * res[k][-1], 100 * ref[k][-1]
        last[name] = {"this_run": round(new, 3), "trial": round(old, 3), "diff": round(new - old, 3)}
    out = {
        "fold": fold, "reference": str(ref_dir), "tolerance_points": VAL_CHECK_TOL_POINTS,
        "structural": structural, "exact": exact, "last_epoch_points": last,
        "epochs": [res["epochs_trained"], ref["epochs_trained"]],
        "final_val_probs_max_abs_diff": float(np.abs(ref_last - probs_val).max()) if same_shape else None,
        "final_val_argmax_agreement": float((ref_last.argmax(1) == probs_val.argmax(1)).mean()) if same_shape else None,
        "first_epoch_train_loss": [res["history"]["loss"][0], ref["history"]["loss"][0]],
    }
    out["identical"] = bool(all(structural.values()) and all(exact.values()))
    out["significant_difference"] = bool((not all(structural.values()))
                                         or any(abs(v["diff"]) > VAL_CHECK_TOL_POINTS for v in last.values()))
    return out


def write_summary(out_dir: Path):
    res = {}
    for f in ALL_FOLDS:
        p = out_dir / f"fold{f}.json"
        if p.exists():
            res[f] = json.loads(p.read_text(encoding="utf-8"))
    if not res:
        return
    summary = {"model": "cnn14_ince_ayar", "completed_folds": sorted(res)}
    for key, get in (("single_window", lambda r: r["test_accuracy"]),
                     ("voting", lambda r: r["voting"]["accuracy"]),
                     ("window_level", lambda r: r["window_level"]["accuracy"])):
        vals = [get(res[f]) for f in sorted(res)]
        m, s = base.mean_std(vals)
        summary[key] = {"accuracies": {f"fold{f}": get(res[f]) for f in sorted(res)},
                        "mean_accuracy": round(m, 4), "std_accuracy": round(s, 4),
                        "min": round(min(vals), 4), "max": round(max(vals), 4)}
    summary["total_duration_min"] = round(sum(r["duration_sec"] for r in res.values()) / 60, 1)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lines = ["fold,accuracy,accuracy_voting,accuracy_window_level,epochs_trained,duration_sec"]
    for f in sorted(res):
        r = res[f]
        lines.append(f"{f},{r['test_accuracy']},{r['voting']['accuracy']},{r['window_level']['accuracy']},"
                     f"{r['epochs_trained']},{r['duration_sec']}")
    (out_dir / "accuracies.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_fold(test_fold, args, out_dir: Path, class_names, seen_warnings):
    """Bir kat: diğer 9 katla ince ayar (tarif sabit), her epoch sonunda doğrulama; --val-only değilse ardından
    test katında değerlendirme. Dönen: (sonuç sözlüğü, son epoch'un doğrulama olasılıkları, doğrulama etiketleri)."""
    val_only = bool(args.val_only)
    smoke = bool(args.smoke_epochs or args.smoke_steps)
    t0 = time.time()
    seed = base.SEED_BASE + test_fold
    train_folds = [f for f in ALL_FOLDS if f != test_fold]
    epochs = args.smoke_epochs or EPOCHS
    warmup_epochs = min(WARMUP_EPOCHS, max(1, epochs - 1)) if args.smoke_epochs else WARMUP_EPOCHS
    dev = torch.device("cuda")

    d = load_split(seed, train_folds, args.same_split_as)
    X_tr, y_tr, a, b, lam = d["X_tr"], d["y_tr"], d["a"], d["b"], d["lam"]
    X_val, y_val = d["X_val"], d["y_val"]
    same_phone = None
    if args.same_split_dir:                # yalnızca doğrulama dizileri okunur (npz anahtarları tembel yüklenir)
        with np.load(Path(args.same_split_dir) / f"fold{test_fold}_probs.npz") as z:
            same_phone = bool(np.array_equal(z["val_window_fsid"], d["val_fsid_w"])
                              and np.array_equal(z["val_window_label"], y_val))
        print(f"[fold {test_fold}] doğrulama ayrımı {args.same_split_dir} (telefon koşusu) ile aynı: {same_phone}", flush=True)
        if not same_phone:
            raise SystemExit("Doğrulama ayrımı telefon koşusununkiyle aynı değil; durduruldu.")
    n = len(X_tr)
    if args.smoke_steps:
        n = min(n, args.smoke_steps * BATCH_SIZE)
    test = None if val_only else load_test(test_fold)
    print(f"[fold {test_fold}] eğitim: {d['n_tr_orig']} özgün pencere (+{d['n_tr_orig']} kopya = {len(X_tr)} örnek), "
          f"{d['n_train_clips']} kayıt | doğrulama: {len(X_val)} pencere, {len(d['y_val_clip'])} kayıt, "
          f"{len(d['val_fsids'])} kaynak kayıt (%{100 * d['val_mask_mean']:.1f}) | "
          + ("test: YÜKLENMEDİ" if test is None else f"test: {len(test[0]['y_clip'])} kayıt, {len(test[1])} pencere"),
          flush=True)

    torch.manual_seed(seed)
    np.random.seed(seed)
    model, ck_info = load_pretrained()
    model.fc_audioset = nn.Linear(2048, NUM_CLASSES)             # yeni çıkış katmanı (PyTorch varsayılan ilkleme, kat tohumu)
    model.to(dev)
    params = [p for p in model.parameters() if p.requires_grad]
    n_params = int(sum(p.numel() for p in model.parameters()))
    n_trainable = int(sum(p.numel() for p in params))
    opt = torch.optim.Adam(params, lr=PEAK_LR, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.0)
    steps_per_epoch = int(np.ceil(n / BATCH_SIZE))
    total, warm = epochs * steps_per_epoch, warmup_epochs * steps_per_epoch

    def lr_at(step):
        if step < warm:
            return PEAK_LR * step / max(1, warm)
        return PEAK_LR * 0.5 * (1.0 + np.cos(np.pi * (step - warm) / max(1, total - warm)))

    print(f"[cnn14] parametre {n_params:,} (eğitilen {n_trainable:,}) | adım/epoch {steps_per_epoch} | "
          f"epoch {epochs} (ısınma {warmup_epochs}) | tepe LR {PEAK_LR} | batch {BATCH_SIZE}", flush=True)
    (out_dir / "model.json").write_text(json.dumps({
        "model": "cnn14_ince_ayar", "checkpoint": ck_info, "params": n_params, "trainable_params": n_trainable,
        "input": "1 sn'lik pencerenin tamamı (16 000 örnek) -> 101 kare x 64 Mel",
        "recipe": {"epochs": epochs, "warmup_epochs": warmup_epochs, "peak_lr": PEAK_LR, "optimizer": "Adam",
                   "batch_size": BATCH_SIZE, "label_smoothing": LABEL_SMOOTHING, "mixup_alpha": MIXUP_ALPHA,
                   "mixup": "dalga biçimi üzerinde, run_fold ile aynı eşleşmeler ve λ", "amp": False,
                   "dropout": "0,2 (blok sonları), 0,5 (fc1 öncesi ve sonrası)", "specaugment": False},
        "command": " ".join(sys.argv), "started": time.strftime("%Y-%m-%d %H:%M:%S"), "git": base.git_state(),
        **env_info(),
        "smoke": {"epochs": args.smoke_epochs, "steps": args.smoke_steps} if smoke else None,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    g = torch.Generator().manual_seed(seed)
    lam_t = torch.from_numpy(lam)
    hist = {"loss": [], "accuracy": [], "val_loss": [], "val_accuracy": []}
    probs_epochs, win_acc, clip_acc, lr_end, epoch_sec = [], [], [], [], []
    step = 0
    t_train = time.time()
    for ep in range(epochs):
        te = time.time()
        model.train()
        order = torch.randperm(n, generator=g).numpy()
        tot_loss = tot_ok = seen = 0.0
        for i in range(0, n, BATCH_SIZE):
            k = order[i:i + BATCH_SIZE]
            for pg in opt.param_groups:
                pg["lr"] = lr_at(step)
            l = lam_t[k].to(dev)
            xa = torch.from_numpy(X_tr[a[k]]).to(dev)
            xb = torch.from_numpy(X_tr[b[k]]).to(dev)
            x = l[:, None] * xa + (1.0 - l[:, None]) * xb
            ya = F.one_hot(torch.from_numpy(y_tr[a[k]]).long().to(dev), NUM_CLASSES).float()
            yb = F.one_hot(torch.from_numpy(y_tr[b[k]]).long().to(dev), NUM_CLASSES).float()
            y = l[:, None] * ya + (1.0 - l[:, None]) * yb
            target = y * (1.0 - LABEL_SMOOTHING) + LABEL_SMOOTHING / NUM_CLASSES
            logits = model(x)
            loss = -(target * F.log_softmax(logits, dim=1)).sum(1).mean()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            step += 1
            tot_loss += float(loss) * len(k)
            tot_ok += float((logits.argmax(1) == y.argmax(1)).sum())
            seen += len(k)
        p = predict(model, X_val, dev)
        probs_epochs.append(p.astype(np.float32))
        win_acc.append(float((p.argmax(1) == y_val).mean()))
        pc = base.vote(p, d["val_clip_dense"], len(d["y_val_clip"]))
        clip_acc.append(float((pc.argmax(1) == d["y_val_clip"]).mean()))
        hist["loss"].append(round(tot_loss / seen, 5))
        hist["accuracy"].append(round(tot_ok / seen, 5))
        hist["val_loss"].append(round(smoothed_ce(p, y_val), 5))
        hist["val_accuracy"].append(round(win_acc[-1], 5))
        lr_end.append(float(lr_at(step)))
        epoch_sec.append(round(time.time() - te, 1))
        print(f"Epoch {ep + 1}/{epochs} - {epoch_sec[-1]:.0f}s - loss: {hist['loss'][-1]:.4f} - accuracy: "
              f"{hist['accuracy'][-1]:.4f} - val_loss: {hist['val_loss'][-1]:.4f} - val_accuracy: {hist['val_accuracy'][-1]:.4f}",
              flush=True)
        print(f"    doğrulama: pencere {win_acc[-1] * 100:.2f}% | kayıt (oylama) {clip_acc[-1] * 100:.2f}% | "
              f"epoch sonu LR {lr_end[-1]:.2e}", flush=True)
    train_seconds = time.time() - t_train

    mdir = out_dir / "models" / f"fold{test_fold}"
    mdir.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), mdir / "model_state.pth")
    schedule = {"fixed_epochs": True, "max_epochs": epochs, "warmup_epochs": warmup_epochs, "peak_lr": PEAK_LR,
                "cosine_alpha": 0.0, "early_stopping": False, "schedule_steps_per_epoch": steps_per_epoch,
                "batch_size": BATCH_SIZE}
    common = {
        "train_clips": d["n_train_clips"], "train_windows_original": d["n_tr_orig"], "train_samples": int(len(X_tr)),
        "val_windows": int(len(X_val)), "val_clips": int(len(d["y_val_clip"])),
        "val_fraction_of_windows": round(d["val_mask_mean"], 4), "val_source_recordings": int(len(d["val_fsids"])),
        "train_source_recordings": d["train_sources"],
        "val_windows_per_class": {class_names[c]: int((y_val == c).sum()) for c in range(NUM_CLASSES)},
    }

    if val_only:
        np.savez_compressed(
            out_dir / f"fold{test_fold}_val_epochs.npz", class_names=np.asarray(class_names),
            val_window_probs_epochs=np.stack(probs_epochs), val_window_label=y_val.astype(np.int32),
            val_window_fsid=d["val_fsid_w"], val_window_clip=d["val_clip_dense"].astype(np.int32),
            val_clip_label=d["y_val_clip"].astype(np.int32), val_clip_name=d["val_clip_names"])
        res = {
            "mode": "val_only: test katı yüklenmedi ve değerlendirilmedi",
            "test_fold": test_fold, "protocol": "v2: tüm pencereler, fsID bazında doğrulama (ham ses, CNN14 ince ayar)",
            "train_folds": train_folds, "seed": seed, "deterministic_ops": True, "schedule": schedule,
            "epochs_trained": epochs,
            "val_window_accuracy_per_epoch": [round(v, 5) for v in win_acc],
            "val_clip_voting_accuracy_per_epoch": [round(v, 5) for v in clip_acc],
            "lr_end_of_epoch": lr_end, **common,
            "same_split_as_reference": d["same_split"], "params": n_params,
            "model_state_bytes": (mdir / "model_state.pth").stat().st_size,
            "history": hist, "epoch_seconds": epoch_sec, "train_seconds": round(train_seconds, 1),
            "duration_sec": round(time.time() - t0, 1), "smoke": smoke,
        }
        return res, probs_epochs[-1], y_val

    # --- Test katında değerlendirme (telefon koşusuyla aynı üç ölçüt: train_10fold_v2.evaluate) ---
    meta, W, Wc = test
    probs_w = predict(model, W, dev)                             # tüm pencereler
    probs_c = predict(model, Wc, dev)                            # kayıt başına orta pencere
    res = base.evaluate(probs_w, probs_c, meta, class_names)
    res["test_loss"] = round(smoothed_ce(probs_c, meta["y_clip"]), 4)
    np.savez_compressed(
        out_dir / f"fold{test_fold}_probs.npz", class_names=np.asarray(class_names),
        test_window_probs=probs_w.astype(np.float32), test_window_clip_idx=meta["clip_idx"],
        test_window_start_sample=meta["start_sample"], test_center_probs=probs_c.astype(np.float32),
        test_clip_label=meta["y_clip"], test_clip_fsid=meta["fsid"], test_clip_name=meta["names"],
        val_window_probs=probs_epochs[-1], val_window_label=y_val.astype(np.int32), val_window_fsid=d["val_fsid_w"],
        val_window_clip=d["val_clip_dense"].astype(np.int32), val_clip_label=d["y_val_clip"].astype(np.int32),
        val_clip_name=d["val_clip_names"])
    test_fsids = np.unique(meta["fsid"])
    res.update({
        "model": "cnn14_ince_ayar",
        "test_fold": test_fold, "protocol": "v2: tüm pencereler, fsID bazında doğrulama (ham ses, CNN14 ince ayar)",
        "train_folds": train_folds, "seed": seed, "deterministic_ops": True,
        "epochs_trained": epochs, "best_epoch": None, "selected_epoch": epochs, "max_epochs": epochs,
        "schedule": schedule,
        "val_window_accuracy_per_epoch": [round(v, 5) for v in win_acc],
        "val_clip_voting_accuracy_per_epoch": [round(v, 5) for v in clip_acc],
        "lr_end_of_epoch": lr_end,
        "val_accuracy_selected": round(win_acc[-1], 4), "val_loss_selected": round(hist["val_loss"][-1], 4),
        **common,
        "train_windows_per_class": {class_names[c]: d["train_windows_per_class"][c] for c in range(NUM_CLASSES)},
        "test_samples": int(len(meta["y_clip"])), "test_windows": int(len(W)),
        "test_source_recordings": int(len(test_fsids)),
        "test_sources_also_in_training": int(np.isin(test_fsids, d["train_fsids"]).sum()),
        "test_sources_also_in_validation": int(np.isin(test_fsids, d["val_fsids"]).sum()),
        "same_val_split_as_phone_run": same_phone,
        "params": n_params, "trainable_params": n_trainable,
        "model_state_bytes": (mdir / "model_state.pth").stat().st_size,
        "model_state_sha256": file_digest(mdir / "model_state.pth", "sha256"),
        "history": hist, "epoch_seconds": epoch_sec, "train_seconds": round(train_seconds, 1),
        "duration_sec": round(time.time() - t0, 1), "smoke": smoke, "warnings_so_far": list(seen_warnings),
    })
    return res, probs_epochs[-1], y_val


def cmd_train(args):
    check_shared_constants()
    out_dir = Path(args.out)
    (out_dir / "logs").mkdir(parents=True, exist_ok=True)
    folds = args.folds or [TEST_FOLD]
    if args.val_only and folds != [TEST_FOLD]:
        raise SystemExit("--val-only yalnızca Fold 10 ayrımıyla (ön kayıttaki doğrulama denemesi) çalışır.")
    if any(f not in ALL_FOLDS for f in folds) or len(set(folds)) != len(folds):
        raise SystemExit(f"geçersiz kat listesi: {folds}")
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)
    class_names = us8k_class_names()
    smoke = bool(args.smoke_epochs or args.smoke_steps)

    seen_warnings = []

    def _showwarning(message, category, filename, lineno, file=None, line=None):
        s = f"{category.__name__}: {message} ({Path(filename).name}:{lineno})"
        if s not in seen_warnings:
            seen_warnings.append(s)
            print(f"[uyarı] {s}", flush=True)

    warnings.showwarning = _showwarning

    info_path = out_dir / "run_info.json"
    prev = json.loads(info_path.read_text(encoding="utf-8")).get("invocations", []) if info_path.exists() else []
    info_path.write_text(json.dumps({"invocations": prev + [{
        "git": base.git_state(), "environment": env_info(), "command": " ".join(sys.argv),
        "started": time.strftime("%Y-%m-%d %H:%M:%S"), "val_only": bool(args.val_only), "folds": folds,
        "recipe": {"epochs": EPOCHS, "warmup_epochs": WARMUP_EPOCHS, "peak_lr": PEAK_LR, "batch_size": BATCH_SIZE,
                   "label_smoothing": LABEL_SMOOTHING, "mixup_alpha": MIXUP_ALPHA},
        "expect_val_from": args.expect_val_from, "val_check_tolerance_points": VAL_CHECK_TOL_POINTS,
        "same_split_dir": args.same_split_dir, "seed_base": base.SEED_BASE,
        "smoke": {"epochs": args.smoke_epochs, "steps": args.smoke_steps} if smoke else None,
    }]}, indent=2, ensure_ascii=False), encoding="utf-8")

    for fold in folds:
        out_file = out_dir / (f"fold{fold}_valonly.json" if args.val_only else f"fold{fold}.json")
        chk_file = out_dir / f"fold{fold}_val_check.json"
        if out_file.exists():
            if args.val_only:
                raise SystemExit(f"zaten tamamlanmış: {out_file}")
            print(f"[fold {fold}] zaten tamamlanmış, atlanıyor ({out_file})", flush=True)
            if args.expect_val_from and fold == args.expect_val_fold and chk_file.exists() \
                    and json.loads(chk_file.read_text(encoding="utf-8")).get("significant_difference"):
                print(f"[fold {fold}] önceki denetim belirgin fark bulmuş; devam edilmiyor.", flush=True)
                raise SystemExit(3)
            continue
        tee = Tee(out_dir / "logs" / f"fold{fold}_train.log")
        sys.stdout = tee
        try:
            print(f"{'=' * 60}\n[fold {fold}] CNN14 ince ayar, "
                  + ("YALNIZ DOĞRULAMA (test katı yüklenmiyor)" if args.val_only else "test katı olarak koşuluyor")
                  + f" ({time.strftime('%Y-%m-%d %H:%M:%S')}; torch {torch.__version__}, "
                  f"{torch.cuda.get_device_name(0)})\n{'=' * 60}", flush=True)
            res, probs_val, y_val = run_fold(fold, args, out_dir, class_names, seen_warnings)
            out_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            if args.val_only:
                print(f"[fold {fold}] bitti | {res['epochs_trained']} epoch | {res['duration_sec'] / 60:.1f} dk", flush=True)
                continue
            print(f"[fold {fold}] TEST | tek pencere {res['test_accuracy'] * 100:.2f}% | oylama "
                  f"{res['voting']['accuracy'] * 100:.2f}% | pencere bazında {res['window_level']['accuracy'] * 100:.2f}% | "
                  f"{res['epochs_trained']} epoch | {res['duration_sec'] / 60:.1f} dk", flush=True)
            if args.expect_val_from and fold == args.expect_val_fold:
                chk = check_val_against_trial(res, probs_val, y_val, Path(args.expect_val_from), fold)
                chk_file.write_text(json.dumps(chk, indent=2, ensure_ascii=False), encoding="utf-8")
                print(f"[fold {fold}] doğrulama denetimi ({args.expect_val_from}): birebir aynı: {chk['identical']} | "
                      f"belirgin fark: {chk['significant_difference']} | son epoch (bu koşu / deneme / fark, puan) "
                      f"pencere {chk['last_epoch_points']['window']} kayıt {chk['last_epoch_points']['clip']}", flush=True)
                if chk["significant_difference"]:
                    print(f"[fold {fold}] DOĞRULAMA SONUCU DENEMEDEN BELİRGİN BİÇİMDE FARKLI - koşu durduruldu.", flush=True)
                    raise SystemExit(3)
        finally:
            sys.stdout = tee.out
            tee.f.close()
        del res, probs_val, y_val
        gc.collect()
        torch.cuda.empty_cache()
    if not args.val_only:
        write_summary(out_dir)


def cmd_time(args):
    """Uçtan uca: 16 000 örnek -> STFT/log-Mel -> CNN14 -> olasılık. Batch 1, işlemci."""
    torch.set_num_threads(args.threads)
    model = Cnn14(NUM_CLASSES)
    sd = torch.load(Path(args.run) / "models" / f"fold{TEST_FOLD}" / "model_state.pth", map_location="cpu",
                    weights_only=True)
    model.load_state_dict(sd, strict=True)
    model.eval()
    W = np.load(WAVE_DIR / "fold1_W.npy", mmap_mode="r")
    idx = np.random.default_rng(0).choice(len(W), args.warmup + args.n, replace=False)
    ts = []
    with torch.no_grad():
        for k, i in enumerate(idx):
            w = np.ascontiguousarray(W[i:i + 1])
            t = time.perf_counter()
            torch.softmax(model(torch.from_numpy(w)), dim=1).numpy()
            if k >= args.warmup:
                ts.append((time.perf_counter() - t) * 1e3)
    res = {"model": "cnn14_ince_ayar", "threads": args.threads, "n": len(ts), "median_ms": float(np.median(ts)),
           "p95_ms": float(np.percentile(ts, 95)), "mean_ms": float(np.mean(ts)),
           "scope": "16 000 örnek -> STFT/log-Mel -> CNN14 -> olasılık (PyTorch, float32)"}
    print(json.dumps(res, ensure_ascii=False))
    if args.out:
        p = Path(args.out)
        prev = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        p.write_text(json.dumps(prev + [res], indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--out", default=str(BASE_DIR / "on_egitimli_denemeleri_server" / "cnn14_denetim.json"))
    t = sub.add_parser("train")
    t.add_argument("--val-only", action="store_true", help="doğrulama denemesi: test katı yüklenmez")
    t.add_argument("--folds", type=int, nargs="*", default=None,
                   help="test katları, koşma sırasıyla (resmi koşu: 10 1 2 3 4 5 6 7 8 9); varsayılan 10")
    t.add_argument("--out", required=True)
    t.add_argument("--same-split-as", default=None,
                   help="(--val-only) doğrulama ayrımını bu fold10_val_epochs.npz ile karşılaştır; farklıysa dur")
    t.add_argument("--same-split-dir", default=None,
                   help="her katın doğrulama ayrımını bu klasördeki fold{N}_probs.npz (telefon koşusu) ile karşılaştır")
    t.add_argument("--expect-val-from", default=None,
                   help="bu deneme klasöründeki (--val-only) doğrulama sonucuyla karşılaştır; belirgin fark varsa dur (çıkış 3)")
    t.add_argument("--expect-val-fold", type=int, default=TEST_FOLD)
    t.add_argument("--smoke-epochs", type=int, default=None, help="(yalnız duman denemesi) epoch sayısı")
    t.add_argument("--smoke-steps", type=int, default=None, help="(yalnız duman denemesi) epoch başına adım")
    m = sub.add_parser("time")
    m.add_argument("--run", required=True)
    m.add_argument("--threads", type=int, default=1)
    m.add_argument("--n", type=int, default=200)
    m.add_argument("--warmup", type=int, default=20)
    m.add_argument("--out", default=None)
    args = ap.parse_args()
    {"check": cmd_check, "train": cmd_train, "time": cmd_time}[args.cmd](args)


if __name__ == "__main__":
    main()
