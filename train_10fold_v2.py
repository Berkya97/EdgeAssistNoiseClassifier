# -*- coding: utf-8 -*-
"""
UrbanSound8K - 10 katlı çapraz doğrulama, v2: eğitimde kaydın TÜM pencereleri
=============================================================================
train_10fold.py ile farkları (yalnızca bunlar):

1. Eğitim verisi: her kaydın ortadaki 1 sn'lik kesiti yerine tüm 1 sn'lik pencereleri
   (0,5 sn adım; son pencere kaydın sonuna hizalı; 1 sn'den kısa kayıtlar sıfırla doldurulur).
   Pencereleme, değerlendirmedeki pencere oylamasıyla aynıdır. Her pencerenin, eski tarifteki
   gibi bir çoğaltılmış kopyası da eğitime girer (ses çoğaltma %50 olasılıkla + SpecAugment).
2. Doğrulama ayrımı pencere bazında değil KAYNAK KAYIT (fsID) bazında: aynı kaynak kayıttan
   gelen tüm dilimler ve pencereler ya eğitimde ya doğrulamadadır. Doğrulama yalnızca
   özgün (çoğaltılmamış, mixup uygulanmamış) pencerelerden oluşur.
3. Tohumlar sabit, TensorFlow işlemleri deterministik; donanım ve süre loglanır.
4. Her kat için tahmin olasılıkları kaydedilir (test: tüm pencereler + orta pencere;
   doğrulama: tüm pencereler), ayrıca Keras ağırlıkları ve TFLite modeli.

5. Onaylanan tarif (--fixed-epochs 30): erken durdurma yok, sabit 30 epoch, 5 epoch ısınma,
   sonra öğrenme oranı kosinüsle sıfıra iner; son epoch'un ağırlıkları kullanılır. Doğrulama
   ayrımı yalnızca izleme içindir (model seçmez). Gerekçe: tarif_denemeleri_v2/sabit30_kosinus/.
   Seçenek verilmezse eski takvim (100 epoch'luk kosinüs + EarlyStopping) kullanılır.

Aynı kalanlar: mimari (train.build_model), girdi biçimi (64x30x1 Mel, dB), min-max
normalizasyon, label smoothing, mixup (bir kez, eğitim başında), tepe öğrenme oranı, ısınma,
batch boyutu ve dynamic-range quantization. Hepsi train.py'den alınır; bu betik train.py'yi
ve train_10fold.py'yi değiştirmez.

Ölçütler (eskiyle aynı tanımlar):
    tek pencere    : her test kaydının ortadaki 1 sn'lik kesiti (train_10fold.py "test_accuracy")
    pencere oylaması: kaydın tüm pencerelerinin softmax ortalaması (train_10fold.py "voting")
    pencere bazında : tüm test pencereleri tek tek (yeni; telefonun pencere başına kararına en yakın)

Kullanım:
    # Resmi koşu (onaylanan tarif; Fold 10 ilk, doğrulama eğrisi denemeyle birebir aynı olmalı):
    python train_10fold_v2.py --fixed-epochs 30 --folds 10 1 2 3 4 5 6 7 8 9 \
        --expect-val-from tarif_denemeleri_v2/sabit30_kosinus
    # Tarif denemesi (test katı yüklenmez):
    python train_10fold_v2.py --folds 10 --fixed-epochs 30 --val-only --out tarif_denemeleri_v2/<ad>
    python train_10fold_v2.py --folds 10          # tek kat, eski takvim (erken durdurma)
    python train_10fold_v2.py --prepare-only      # yalnızca özellik önbelleği
    python train_10fold_v2.py --eval-deployed     # kökteki model.tflite'ı Fold 10'da ölç
    python train_10fold_v2.py --compare           # eski/yeni karşılaştırma tablosu

Çıktılar results_10fold_v2/ altına, önbellek cache_10fold_v2/ altına yazılır.
"""

import argparse
import hashlib
import json
import os
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent
CACHE_V1 = BASE_DIR / "cache_10fold"          # eski önbellek: yalnızca okunur (tutarlılık denetimi)
CACHE_DIR = BASE_DIR / "cache_10fold_v2"
OUT_DIR = BASE_DIR / "results_10fold_v2"
OLD_DIR = BASE_DIR / "results_10fold"

SR = 16000
WIN = 16000            # 1 sn
HOP = 8000             # 0,5 sn (train_10fold.VOTE_HOP_SEC ile aynı)
SEED_BASE = 42         # eski betiklerle aynı taban; kat tohumu = 42 + test katı
ALL_FOLDS = list(range(1, 11))


# ---------------------------------------------------------------------------
# Pencereleme (train_10fold.extract_clip_windows ve train.load_and_preprocess_audio ile aynı)
# ---------------------------------------------------------------------------
def clip_windows(y):
    if len(y) <= WIN:
        y = np.pad(y, (0, WIN - len(y)), mode="constant")
        return [y.astype(np.float32)], [0]
    starts = list(range(0, len(y) - WIN + 1, HOP))
    if starts[-1] != len(y) - WIN:               # son pencere kaydın sonuna hizalı
        starts.append(len(y) - WIN)
    return [y[s:s + WIN].astype(np.float32) for s in starts], starts


def center_window(y):
    if len(y) < WIN:
        y = np.pad(y, (0, WIN - len(y)), mode="constant", constant_values=0)
    else:
        s = (len(y) - WIN) // 2
        y = y[s:s + WIN]
    return y.astype(np.float32)


# ---------------------------------------------------------------------------
# Özellik önbelleği
# ---------------------------------------------------------------------------
def build_fold_cache(fold: int) -> dict:
    """Bir katın tüm pencerelerini (özgün + çoğaltılmış kopya) ve orta pencerelerini çıkarır."""
    out = CACHE_DIR / f"fold{fold}.npz"
    if out.exists():
        return {"fold": fold, "cached": True}
    import librosa
    from train import (load_metadata, get_audio_path, extract_mel_spectrogram,
                       augment_audio, spec_augment, METADATA_PATH)
    t0 = time.time()
    df = load_metadata(METADATA_PATH)
    d = df[df["fold"] == fold].reset_index(drop=True)
    rng = np.random.default_rng(SEED_BASE + fold)
    X, Xa, Xc, clip_idx, starts, y_clip, fsid, names, counts = [], [], [], [], [], [], [], [], []
    missing = []
    for _, row in d.iterrows():
        fp = get_audio_path(row)
        if not fp.exists():
            missing.append(str(row["slice_file_name"]))
            continue
        audio, _ = librosa.load(str(fp), sr=SR, mono=True)
        ci = len(y_clip)
        wins, st = clip_windows(audio)
        for w, s in zip(wins, st):
            X.append(extract_mel_spectrogram(w))
            wa = augment_audio(w.copy(), rng)                      # %50 olasılıkla 2-3 ses çoğaltması
            Xa.append(spec_augment(extract_mel_spectrogram(wa), rng))
            clip_idx.append(ci)
            starts.append(s)
        Xc.append(extract_mel_spectrogram(center_window(audio)))
        y_clip.append(int(row["classID"]))
        fsid.append(int(row["fsID"]))
        names.append(str(row["slice_file_name"]))
        counts.append(len(wins))
    arrays = dict(
        X=np.asarray(X, dtype=np.float32), Xa=np.asarray(Xa, dtype=np.float32),
        Xc=np.asarray(Xc, dtype=np.float32),
        clip_idx=np.asarray(clip_idx, dtype=np.int32), start_sample=np.asarray(starts, dtype=np.int32),
        y_clip=np.asarray(y_clip, dtype=np.int32), fsid=np.asarray(fsid, dtype=np.int64),
        counts=np.asarray(counts, dtype=np.int32), names=np.asarray(names),
    )
    info = {"fold": fold, "cached": False, "clips": len(y_clip), "windows": len(X),
            "missing_files": missing, "seconds": None}
    # Eski önbellekle tutarlılık: pencereleme gerçekten oylamadakiyle aynı mı?
    v1w, v1c = CACHE_V1 / f"fold{fold}_windows.npz", CACHE_V1 / f"fold{fold}.npz"
    if v1w.exists():
        z = np.load(v1w)
        same_shape = z["X"].shape[:3] == arrays["X"].shape and np.array_equal(z["counts"], arrays["counts"])
        info["v1_windows_same_layout"] = bool(same_shape and np.array_equal(z["y_clip"], arrays["y_clip"]))
        info["v1_windows_max_abs_diff"] = float(np.abs(z["X"][..., 0] - arrays["X"]).max()) if same_shape else None
    if v1c.exists():
        z = np.load(v1c)
        same = z["Xo"].shape[:3] == arrays["Xc"].shape
        info["v1_center_max_abs_diff"] = float(np.abs(z["Xo"][..., 0] - arrays["Xc"]).max()) if same else None
    CACHE_DIR.mkdir(exist_ok=True)
    tmp = CACHE_DIR / f"fold{fold}.tmp.npz"
    np.savez_compressed(tmp, **arrays)
    tmp.replace(out)
    info["seconds"] = round(time.time() - t0, 1)
    return info


def prepare_caches(folds, workers: int):
    todo = [f for f in folds if not (CACHE_DIR / f"fold{f}.npz").exists()]
    if not todo:
        return
    CACHE_DIR.mkdir(exist_ok=True)
    print(f"[önbellek] {len(todo)} kat çıkarılıyor ({workers} süreç): {todo}", flush=True)
    t0 = time.time()
    infos = []
    with ProcessPoolExecutor(max_workers=min(workers, len(todo))) as ex:
        for info in ex.map(build_fold_cache, todo):
            infos.append(info)
            print(f"  fold{info['fold']}: {info.get('clips')} kayıt, {info.get('windows')} pencere, "
                  f"{info.get('seconds')} sn | eski önbellekle fark: pencereler "
                  f"{info.get('v1_windows_max_abs_diff')}, orta pencere {info.get('v1_center_max_abs_diff')}"
                  f"{' | EKSİK DOSYA: ' + str(len(info['missing_files'])) if info.get('missing_files') else ''}",
                  flush=True)
    env = {"python": sys.version.split()[0]}
    import importlib.metadata as md
    for pkg in ("numpy", "librosa", "numba", "soxr", "soundfile", "scipy"):
        try:
            env[pkg] = md.version(pkg)
        except Exception:
            env[pkg] = None
    log = CACHE_DIR / "cache_check.json"
    prev = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
    log.write_text(json.dumps(prev + [{"built": time.strftime("%Y-%m-%d %H:%M:%S"), "environment": env,
                                       "folds": infos}], indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[önbellek] bitti: {time.time() - t0:.0f} sn", flush=True)
    bad = [i for i in infos if i.get("v1_windows_same_layout") is False
           or (i.get("v1_windows_max_abs_diff") or 0) > 1e-3 or (i.get("v1_center_max_abs_diff") or 0) > 1e-3]
    if bad:
        raise SystemExit(f"Yeni önbellek eski önbellekle uyuşmuyor (katlar: {[i['fold'] for i in bad]}); "
                         f"ayrıntı: {log}")


def load_fold(fold: int) -> dict:
    with np.load(CACHE_DIR / f"fold{fold}.npz") as z:
        return {k: z[k] for k in z.files}


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def group_val_split(win_fsid, win_y, num_classes, rng, frac):
    """Kaynak kayıt (fsID) bazında, sınıfa göre katmanlı doğrulama ayrımı.

    Her sınıfta fsID'ler karıştırılır ve sınıfın pencerelerinin yaklaşık `frac` kadarı
    dolana dek sırayla doğrulamaya alınır; hedefi %25'ten fazla aşıracak kadar büyük bir
    kaynak kayıt atlanır (birkaç fsID yüzlerce pencere içerir). Birden çok sınıf içeren fsID,
    çoğunluk sınıfına sayılır. Dönen: pencere bazında doğrulama maskesi, doğrulama fsID listesi.
    """
    groups, inv = np.unique(win_fsid, return_inverse=True)
    size = np.bincount(inv)
    cls_count = np.zeros((len(groups), num_classes), dtype=np.int64)
    np.add.at(cls_count, (inv, win_y), 1)
    g_class = cls_count.argmax(axis=1)
    val_groups = []
    for c in range(num_classes):
        g = np.flatnonzero(g_class == c)
        if len(g) < 2:                                # tek kaynak kayıt: eğitimde kalsın
            continue
        g = g[rng.permutation(len(g))]
        target = frac * size[g].sum()
        acc, chosen = 0, []
        for gi in g:
            if acc >= target:
                break
            if acc + size[gi] <= 1.25 * target:
                chosen.append(gi)
                acc += size[gi]
        if not chosen:                                # hepsi hedeften büyükse en küçüğü al
            chosen = [g[np.argmin(size[g])]]
        val_groups += chosen
    val_groups = np.asarray(sorted(val_groups), dtype=np.int64)
    mask = np.isin(inv, val_groups)
    return mask, groups[val_groups]


def mixup_chunked(X, y, alpha, rng, chunk=8192):
    """train.mixup ile aynı çekilişler ve aynı formül; yalnızca bellek için parça parça."""
    n = len(X)
    indices = rng.permutation(n)
    lam = rng.beta(alpha, alpha, size=(n, 1, 1, 1)).astype(np.float32)
    lam_y = lam.reshape(n, 1)
    Xm = np.empty_like(X)
    for i in range(0, n, chunk):
        j = min(i + chunk, n)
        Xm[i:j] = lam[i:j] * X[i:j] + (1 - lam[i:j]) * X[indices[i:j]]
    ym = lam_y * y + (1 - lam_y) * y[indices]
    return Xm, ym.astype(np.float32)


def per_class_metrics(y_true, y_pred, class_names):
    out = {}
    for c, name in enumerate(class_names):
        mask = (y_true == c)
        tp = int(((y_pred == c) & mask).sum())
        fp = int(((y_pred == c) & ~mask).sum())
        fn = int(((y_pred != c) & mask).sum())
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[name] = {"precision": round(prec, 4), "recall": round(rec, 4),
                     "f1": round(f1, 4), "support": int(mask.sum())}
    return out


def confusion(y_true, y_pred, n):
    m = np.zeros((n, n), dtype=np.int64)
    np.add.at(m, (y_true, y_pred), 1)
    return m.tolist()


def vote(probs_w, clip_idx, n_clips):
    """Kayıt başına softmax ortalaması."""
    s = np.zeros((n_clips, probs_w.shape[1]), dtype=np.float64)
    np.add.at(s, clip_idx, probs_w)
    return s / np.bincount(clip_idx, minlength=n_clips)[:, None]


def evaluate(probs_w, probs_c, test, class_names) -> dict:
    """Üç ölçüt: tek (orta) pencere, pencere oylaması, pencere bazında."""
    n = len(class_names)
    y_clip, clip_idx = test["y_clip"], test["clip_idx"]
    pred_c = probs_c.argmax(axis=1)
    pred_v = vote(probs_w, clip_idx, len(y_clip)).argmax(axis=1)
    pred_w, y_w = probs_w.argmax(axis=1), y_clip[clip_idx]
    return {
        "test_accuracy": round(float((pred_c == y_clip).mean()), 4),
        "per_class": per_class_metrics(y_clip, pred_c, class_names),
        "confusion": confusion(y_clip, pred_c, n),
        "voting": {"accuracy": round(float((pred_v == y_clip).mean()), 4),
                   "mean_windows_per_clip": round(float(test["counts"].mean()), 2),
                   "per_class": per_class_metrics(y_clip, pred_v, class_names),
                   "confusion": confusion(y_clip, pred_v, n)},
        "window_level": {"accuracy": round(float((pred_w == y_w).mean()), 4), "n_windows": int(len(y_w)),
                         "per_class": per_class_metrics(y_w, pred_w, class_names)},
    }


def tflite_predict(model_bytes_or_path, X):
    """TFLite modelini telefondaki gibi pencere pencere çalıştırır."""
    import tensorflow as tf
    kw = {"model_path": str(model_bytes_or_path)} if isinstance(model_bytes_or_path, (str, Path)) \
        else {"model_content": model_bytes_or_path}
    it = tf.lite.Interpreter(**kw)
    it.allocate_tensors()
    i_idx, o_idx = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]
    out = np.zeros((len(X), it.get_output_details()[0]["shape"][-1]), dtype=np.float32)
    for k in range(len(X)):
        it.set_tensor(i_idx, X[k:k + 1])
        it.invoke()
        out[k] = it.get_tensor(o_idx)[0]
    return out


def hardware_info() -> dict:
    info = {"platform": platform.platform(), "python": sys.version.split()[0],
            "logical_cpus": os.cpu_count(), "cpu": platform.processor()}
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        info["cpu"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except Exception:
        pass
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + \
                       [(n, ctypes.c_ulonglong) for n in ("ullTotalPhys", "ullAvailPhys", "ullTotalPageFile",
                                                           "ullAvailPageFile", "ullTotalVirtual",
                                                           "ullAvailVirtual", "sullAvailExtendedVirtual")]
        m = MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(m)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        info["ram_gb"] = round(m.ullTotalPhys / 2 ** 30, 1)
    except Exception:
        pass
    try:
        import tensorflow as tf
        import librosa
        info.update({"tensorflow": tf.__version__, "keras": tf.keras.__version__, "numpy": np.__version__,
                     "librosa": librosa.__version__,
                     "tf_gpus": [d.name for d in tf.config.list_physical_devices("GPU")]})
    except Exception:
        pass
    return info


class Tee:
    """stdout'u hem ekrana hem log dosyasına yazar."""

    def __init__(self, path: Path):
        self.f = open(path, "a", encoding="utf-8")
        self.out = sys.stdout

    def write(self, s):
        self.out.write(s)
        self.f.write(s)
        self.f.flush()

    def flush(self):
        self.out.flush()
        self.f.flush()


# ---------------------------------------------------------------------------
# Tek kat
# ---------------------------------------------------------------------------
def run_fold(test_fold: int, class_names, args, out_dir: Path) -> dict:
    import tensorflow as tf
    from train import (build_model, WarmupCosineDecay, EPOCHS, BATCH_SIZE, LEARNING_RATE,
                       VALIDATION_SPLIT, LABEL_SMOOTHING, MIXUP_ALPHA, WARMUP_EPOCHS)
    fixed = bool(args.fixed_epochs)        # sabit epoch: erken durdurma yok, LR kosinüsle sıfıra iner
    epochs = args.fixed_epochs or args.epochs or EPOCHS
    t0 = time.time()
    num_classes = len(class_names)
    seed = SEED_BASE + test_fold
    train_folds = args.train_folds or [f for f in ALL_FOLDS if f != test_fold]
    if test_fold in train_folds:
        raise SystemExit("Test katı eğitim katları arasında olamaz.")

    # --- Veri ---
    parts = [load_fold(f) for f in train_folds]
    X = np.concatenate([p["X"] for p in parts])
    Xa = np.concatenate([p["Xa"] for p in parts])
    win_y = np.concatenate([p["y_clip"][p["clip_idx"]] for p in parts])
    win_fsid = np.concatenate([p["fsid"][p["clip_idx"]] for p in parts])
    n_train_clips = int(sum(len(p["y_clip"]) for p in parts))
    offs = np.cumsum([0] + [len(p["y_clip"]) for p in parts])[:-1]
    win_clip = np.concatenate([o + p["clip_idx"] for o, p in zip(offs, parts)])   # eğitim katlarında genel kayıt no
    clip_names = np.concatenate([p["names"] for p in parts])
    del parts
    rng = np.random.default_rng(seed)
    val_mask, val_fsids = group_val_split(win_fsid, win_y, num_classes, rng, VALIDATION_SPLIT)
    tr = ~val_mask
    assert not set(np.unique(win_fsid[tr])) & set(np.unique(win_fsid[val_mask])), "fsID sızıntısı"
    X_val, y_val_int, val_fsid_w = X[val_mask], win_y[val_mask], win_fsid[val_mask]
    val_clips, val_first, val_clip_dense = np.unique(win_clip[val_mask], return_index=True, return_inverse=True)
    y_val_clip = y_val_int[val_first]
    if args.same_split_as:                 # yalnızca doğrulama dizileri okunur (npz anahtarları tembel yüklenir)
        with np.load(args.same_split_as) as z:
            same = (np.array_equal(z["val_window_fsid"], val_fsid_w)
                    and np.array_equal(z["val_window_label"], y_val_int))
        print(f"[fold {test_fold}] doğrulama ayrımı {args.same_split_as} ile aynı: {same}", flush=True)
        if not same:
            raise SystemExit("Doğrulama ayrımı referans koşuyla aynı değil; durduruldu.")
    X_tr = np.concatenate([X[tr], Xa[tr]])            # özgün pencereler + çoğaltılmış kopyaları
    y_tr_int = np.concatenate([win_y[tr], win_y[tr]])
    n_tr_orig = int(tr.sum())
    del X, Xa

    # Normalizasyon: yalnızca eğitim istatistikleri (eski yöntemle aynı: genel min-max)
    x_min, x_max = float(X_tr.min()), float(X_tr.max())
    denom = (x_max - x_min) if (x_max - x_min) > 1e-6 else 1.0

    def norm(a):
        return ((a - x_min) / denom).astype(np.float32)[..., None]

    X_tr -= x_min
    X_tr /= denom
    X_tr = X_tr[..., None]
    X_val = norm(X_val)
    y_tr = tf.keras.utils.to_categorical(y_tr_int, num_classes).astype(np.float32)
    y_val = tf.keras.utils.to_categorical(y_val_int, num_classes).astype(np.float32)

    idx = rng.permutation(len(X_tr))
    X_tr, y_tr = X_tr[idx], y_tr[idx]
    X_tr, y_tr = mixup_chunked(X_tr, y_tr, MIXUP_ALPHA, rng)

    test = None if args.val_only else load_fold(test_fold)
    if test is not None:
        Xw_test, Xc_test = norm(test["X"]), norm(test["Xc"])
    print(f"[fold {test_fold}] eğitim: {n_tr_orig} özgün pencere (+{n_tr_orig} kopya = {len(X_tr)} örnek), "
          f"{n_train_clips} kayıt | doğrulama: {len(X_val)} pencere, {len(val_clips)} kayıt, "
          f"{len(val_fsids)} kaynak kayıt (%{100 * val_mask.mean():.1f}) | "
          + ("test: YÜKLENMEDİ (yalnız-doğrulama kipi)" if test is None else
             f"test: {len(test['y_clip'])} kayıt, {len(Xw_test)} pencere"), flush=True)

    # --- Model (train.py / train_10fold.py ile aynı) ---
    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(seed)
    model = build_model(X_tr.shape[1:], num_classes)
    steps = len(X_tr) // BATCH_SIZE
    alpha = 0.0 if fixed else 1e-6
    cosine = tf.keras.optimizers.schedules.CosineDecay(
        initial_learning_rate=LEARNING_RATE, decay_steps=max(1, steps * (epochs - WARMUP_EPOCHS)), alpha=alpha)
    warm = WarmupCosineDecay(steps * WARMUP_EPOCHS, LEARNING_RATE, cosine)
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=warm),
                  loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=LABEL_SMOOTHING),
                  metrics=["accuracy"])

    class EpochTimer(tf.keras.callbacks.Callback):
        def on_train_begin(self, logs=None):
            self.times = []

        def on_epoch_begin(self, epoch, logs=None):
            self._t = time.time()

        def on_epoch_end(self, epoch, logs=None):
            self.times.append(round(time.time() - self._t, 1))

    class ValRecorder(tf.keras.callbacks.Callback):
        """Her epoch sonunda doğrulama olasılıklarını saklar: pencere bazında ve kayıt bazında (oylama)."""

        def on_train_begin(self, logs=None):
            self.probs, self.win_acc, self.clip_acc, self.lr = [], [], [], []

        def on_epoch_end(self, epoch, logs=None):
            p = self.model.predict(X_val, batch_size=256, verbose=0)
            self.probs.append(p.astype(np.float32))
            self.win_acc.append(float((p.argmax(1) == y_val_int).mean()))
            pc = vote(p, val_clip_dense, len(val_clips))
            self.clip_acc.append(float((pc.argmax(1) == y_val_clip).mean()))
            self.lr.append(float(warm(int(self.model.optimizer.iterations.numpy()))))
            print(f"    doğrulama: pencere {self.win_acc[-1] * 100:.2f}% | kayıt (oylama) "
                  f"{self.clip_acc[-1] * 100:.2f}% | epoch sonu LR {self.lr[-1]:.2e}", flush=True)

    timer = EpochTimer()
    callbacks = [timer]
    recorder = None
    if fixed or args.val_only:
        recorder = ValRecorder()
        callbacks.append(recorder)
    if not fixed:
        callbacks.append(tf.keras.callbacks.EarlyStopping(
            monitor="val_loss", patience=15, restore_best_weights=True, verbose=1))
    t_train = time.time()
    hist = model.fit(
        X_tr, y_tr, batch_size=BATCH_SIZE, epochs=epochs, validation_data=(X_val, y_val), verbose=2,
        callbacks=callbacks)
    train_seconds = time.time() - t_train
    n_train_samples = int(len(X_tr))
    del X_tr, y_tr
    schedule = {"fixed_epochs": fixed, "max_epochs": epochs, "warmup_epochs": WARMUP_EPOCHS,
                "peak_lr": LEARNING_RATE, "cosine_alpha": alpha, "early_stopping": not fixed,
                "schedule_steps_per_epoch": steps, "batch_size": BATCH_SIZE}

    if args.val_only:
        # Tarif denemesi: test katı ne yüklendi ne değerlendirildi; yalnızca doğrulama çıktıları yazılır.
        mdir = out_dir / "models" / f"fold{test_fold}"
        mdir.mkdir(parents=True, exist_ok=True)
        model.save_weights(mdir / "model.weights.h5")
        (mdir / "norm_params.json").write_text(json.dumps({"x_min": x_min, "x_max": x_max}), encoding="utf-8")
        np.savez_compressed(
            out_dir / f"fold{test_fold}_val_epochs.npz",
            class_names=np.asarray(class_names),
            val_window_probs_epochs=np.stack(recorder.probs),          # (epoch, pencere, sınıf)
            val_window_label=y_val_int.astype(np.int32), val_window_fsid=val_fsid_w,
            val_window_clip=val_clip_dense.astype(np.int32), val_clip_label=y_val_clip.astype(np.int32),
            val_clip_name=clip_names[val_clips])
        h = {k: [round(float(v), 5) for v in vals] for k, vals in hist.history.items()}
        return {
            "mode": "val_only: test katı yüklenmedi ve değerlendirilmedi",
            "test_fold": test_fold, "protocol": "v2: tüm pencereler, fsID bazında doğrulama",
            "train_folds": train_folds, "seed": seed, "deterministic_ops": bool(args.deterministic),
            "schedule": schedule, "epochs_trained": len(h["loss"]),
            "val_window_accuracy_per_epoch": [round(v, 5) for v in recorder.win_acc],
            "val_clip_voting_accuracy_per_epoch": [round(v, 5) for v in recorder.clip_acc],
            "lr_end_of_epoch": recorder.lr,
            "train_clips": n_train_clips, "train_windows_original": n_tr_orig, "train_samples": n_train_samples,
            "val_windows": int(val_mask.sum()), "val_clips": int(len(val_clips)),
            "val_fraction_of_windows": round(float(val_mask.mean()), 4),
            "val_source_recordings": int(len(val_fsids)),
            "train_source_recordings": int(len(np.unique(win_fsid[tr]))),
            "val_windows_per_class": {class_names[c]: int((y_val_int == c).sum()) for c in range(num_classes)},
            "x_min": x_min, "x_max": x_max,
            "history": h, "epoch_seconds": timer.times,
            "train_seconds": round(train_seconds, 1), "duration_sec": round(time.time() - t0, 1),
        }

    # --- Değerlendirme (Keras, float) ---
    probs_w = model.predict(Xw_test, batch_size=256, verbose=0)
    probs_c = model.predict(Xc_test, batch_size=256, verbose=0)
    probs_val = model.predict(X_val, batch_size=256, verbose=0)
    res = evaluate(probs_w, probs_c, test, class_names)
    y_c_oh = tf.keras.utils.to_categorical(test["y_clip"], num_classes)
    res["test_loss"] = round(float(tf.keras.losses.CategoricalCrossentropy(label_smoothing=LABEL_SMOOTHING)(
        y_c_oh, probs_c).numpy()), 4)
    val_acc = float((probs_val.argmax(1) == y_val_int).mean())

    # --- TFLite (dynamic-range quantization, train.py ile aynı) ---
    mdir = out_dir / "models" / f"fold{test_fold}"
    mdir.mkdir(parents=True, exist_ok=True)
    model.save_weights(mdir / "model.weights.h5")
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    tfl = converter.convert()
    (mdir / "model.tflite").write_bytes(tfl)
    (mdir / "norm_params.json").write_text(json.dumps({"x_min": x_min, "x_max": x_max}), encoding="utf-8")
    tw, tc = tflite_predict(tfl, Xw_test), tflite_predict(tfl, Xc_test)
    tres = evaluate(tw, tc, test, class_names)
    tflite_info = {
        "test_accuracy": tres["test_accuracy"], "voting_accuracy": tres["voting"]["accuracy"],
        "window_accuracy": tres["window_level"]["accuracy"],
        "argmax_agreement_with_keras": round(float((tw.argmax(1) == probs_w.argmax(1)).mean()), 4),
        "max_abs_prob_diff": round(float(np.abs(tw - probs_w).max()), 4),
        "size_bytes": len(tfl), "sha256": hashlib.sha256(tfl).hexdigest(),
        "input_shape": [1] + list(Xw_test.shape[1:]),
    }

    # --- Olasılıklar (yeniden eğitmeden analiz için) ---
    np.savez_compressed(
        out_dir / f"fold{test_fold}_probs.npz",
        class_names=np.asarray(class_names),
        test_window_probs=probs_w.astype(np.float32), test_window_clip_idx=test["clip_idx"],
        test_window_start_sample=test["start_sample"], test_center_probs=probs_c.astype(np.float32),
        test_window_probs_tflite=tw, test_center_probs_tflite=tc,
        test_clip_label=test["y_clip"], test_clip_fsid=test["fsid"], test_clip_name=test["names"],
        val_window_probs=probs_val.astype(np.float32), val_window_label=y_val_int.astype(np.int32),
        val_window_fsid=val_fsid_w)

    h = {k: [round(float(v), 5) for v in vals] for k, vals in hist.history.items()}
    res.update({
        "test_fold": test_fold, "protocol": "v2: tüm pencereler, fsID bazında doğrulama",
        "train_folds": train_folds, "seed": seed, "deterministic_ops": bool(args.deterministic),
        "epochs_trained": len(h["loss"]),
        "best_epoch": None if fixed else int(np.argmin(h["val_loss"])) + 1,      # yalnızca erken durdurmada
        "selected_epoch": len(h["loss"]) if fixed else int(np.argmin(h["val_loss"])) + 1,
        "max_epochs": epochs, "schedule": schedule,
        "val_window_accuracy_per_epoch": [round(v, 5) for v in recorder.win_acc] if recorder else None,
        "val_clip_voting_accuracy_per_epoch": [round(v, 5) for v in recorder.clip_acc] if recorder else None,
        "val_accuracy_selected": round(val_acc, 4),
        "val_loss_selected": round(h["val_loss"][-1] if fixed else min(h["val_loss"]), 4),
        "train_clips": n_train_clips, "train_windows_original": n_tr_orig, "train_samples": n_train_samples,
        "val_windows": int(val_mask.sum()), "val_fraction_of_windows": round(float(val_mask.mean()), 4),
        "val_source_recordings": int(len(val_fsids)),
        "train_source_recordings": int(len(np.unique(win_fsid[tr]))),
        "val_windows_per_class": {class_names[c]: int((y_val_int == c).sum()) for c in range(num_classes)},
        "train_windows_per_class": {class_names[c]: int((win_y[tr] == c).sum()) for c in range(num_classes)},
        "test_samples": int(len(test["y_clip"])), "test_windows": int(len(Xw_test)),
        "x_min": x_min, "x_max": x_max, "tflite": tflite_info,
        "history": h, "epoch_seconds": timer.times,
        "train_seconds": round(train_seconds, 1), "duration_sec": round(time.time() - t0, 1),
    })
    return res


# ---------------------------------------------------------------------------
# Telefondaki mevcut model (kökteki model.tflite) - aynı ölçütlerle
# ---------------------------------------------------------------------------
def eval_deployed(class_names, out_dir: Path, fold: int = 10):
    mp, npth = BASE_DIR / "model.tflite", BASE_DIR / "norm_params.json"
    nrm = json.loads(npth.read_text(encoding="utf-8"))
    x_min, x_max = float(nrm["x_min"]), float(nrm["x_max"])
    test = load_fold(fold)

    def norm(a):
        return ((a - x_min) / (x_max - x_min)).astype(np.float32)[..., None]

    t0 = time.time()
    tw, tc = tflite_predict(mp, norm(test["X"])), tflite_predict(mp, norm(test["Xc"]))
    res = evaluate(tw, tc, test, class_names)
    res.update({"test_fold": fold, "model": "kökteki model.tflite (train.py, Fold 1-9 eğitim)",
                "sha256": hashlib.sha256(mp.read_bytes()).hexdigest(), "x_min": x_min, "x_max": x_max,
                "test_samples": int(len(test["y_clip"])), "test_windows": int(len(tw)),
                "duration_sec": round(time.time() - t0, 1)})
    (out_dir / f"deployed_model_fold{fold}.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    np.savez_compressed(out_dir / f"deployed_model_fold{fold}_probs.npz", class_names=np.asarray(class_names),
                        test_window_probs_tflite=tw, test_center_probs_tflite=tc,
                        test_window_clip_idx=test["clip_idx"], test_clip_label=test["y_clip"],
                        test_clip_fsid=test["fsid"], test_clip_name=test["names"])
    print(f"[telefondaki model, fold {fold}] tek pencere {res['test_accuracy'] * 100:.2f}% | oylama "
          f"{res['voting']['accuracy'] * 100:.2f}% | pencere bazında {res['window_level']['accuracy'] * 100:.2f}%")
    return res


# ---------------------------------------------------------------------------
# Özet ve karşılaştırma
# ---------------------------------------------------------------------------
def load_results(d: Path) -> dict:
    out = {}
    for f in ALL_FOLDS:
        p = d / f"fold{f}.json"
        if p.exists():
            out[f] = json.loads(p.read_text(encoding="utf-8"))
    return out


def mean_std(v):
    v = np.asarray(v, dtype=float)
    return float(v.mean()), (float(v.std(ddof=1)) if len(v) > 1 else 0.0)


def write_summary(out_dir: Path):
    res = load_results(out_dir)
    if not res:
        return
    summary = {"completed_folds": sorted(res)}
    for key, get in (("single_window", lambda r: r["test_accuracy"]),
                     ("voting", lambda r: r["voting"]["accuracy"]),
                     ("window_level", lambda r: r["window_level"]["accuracy"]),
                     ("tflite_single_window", lambda r: r["tflite"]["test_accuracy"]),
                     ("tflite_voting", lambda r: r["tflite"]["voting_accuracy"])):
        vals = [get(res[f]) for f in sorted(res)]
        m, s = mean_std(vals)
        summary[key] = {"accuracies": {f"fold{f}": get(res[f]) for f in sorted(res)},
                        "mean_accuracy": round(m, 4), "std_accuracy": round(s, 4),
                        "min": round(min(vals), 4), "max": round(max(vals), 4)}
    summary["total_duration_min"] = round(sum(r["duration_sec"] for r in res.values()) / 60, 1)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lines = ["fold,accuracy,accuracy_voting,accuracy_window_level,tflite_accuracy,tflite_accuracy_voting,"
             "epochs_trained,selected_epoch,duration_sec"]
    for f in sorted(res):
        r = res[f]
        lines.append(f"{f},{r['test_accuracy']},{r['voting']['accuracy']},{r['window_level']['accuracy']},"
                     f"{r['tflite']['test_accuracy']},{r['tflite']['voting_accuracy']},"
                     f"{r['epochs_trained']},{r.get('selected_epoch', r.get('best_epoch'))},{r['duration_sec']}")
    (out_dir / "accuracies.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}


def paired_diff(new_vals, old_vals):
    """Kat bazında eşli fark (yeni - eski): ortalama, std, t dağılımıyla %95 aralık (puan)."""
    d = 100 * (np.asarray(new_vals, dtype=float) - np.asarray(old_vals, dtype=float))
    n = len(d)
    out = {"n_folds": n, "mean_diff": round(float(d.mean()), 3), "diffs": [round(float(x), 2) for x in d],
           "folds_improved": int((d > 0).sum()), "folds_worse": int((d < 0).sum())}
    if n > 1 and (n - 1) in T975:
        sd = float(d.std(ddof=1))
        half = T975[n - 1] * sd / np.sqrt(n)
        out.update({"std_diff": round(sd, 3), "ci95": [round(float(d.mean() - half), 3), round(float(d.mean() + half), 3)],
                    "t_stat": round(float(d.mean() / (sd / np.sqrt(n))), 3) if sd > 0 else None})
    return out


def pooled_per_class(results, get_pc, get_cm, class_names):
    """Katlar havuzlanarak sınıf bazında duyarlılık (ve karışıklık matrisi varsa kesinlik, F1)."""
    out = {}
    cms = [get_cm(r) for r in results]
    cm = np.sum([np.asarray(m) for m in cms], axis=0) if all(m is not None for m in cms) else None
    for i, c in enumerate(class_names):
        sup = sum(get_pc(r)[c]["support"] for r in results)
        tp = sum(round(get_pc(r)[c]["recall"] * get_pc(r)[c]["support"]) for r in results)
        row = {"support": int(sup), "recall": tp / sup if sup else float("nan")}
        if cm is not None:
            tp_c, fp, fn = cm[i, i], cm[:, i].sum() - cm[i, i], cm[i].sum() - cm[i, i]
            prec = tp_c / (tp_c + fp) if tp_c + fp else 0.0
            rec = tp_c / (tp_c + fn) if tp_c + fn else 0.0
            row.update({"recall": float(rec), "precision": float(prec),
                        "f1": float(2 * prec * rec / (prec + rec)) if prec + rec else 0.0})
        out[c] = row
    return out


def write_comparison(out_dir: Path, class_names):
    """Eski (results_10fold) ve yeni sonuçları, ikisinde de tamamlanmış katlar üzerinden yan yana koyar."""
    old, new = load_results(OLD_DIR), load_results(out_dir)
    common = sorted(set(old) & set(new))
    if not common:
        print("Karşılaştırılacak ortak kat yok.")
        return
    pct = lambda x: f"{100 * x:.2f}"                                   # noqa: E731
    sched = new[common[0]].get("schedule") or {}
    recipe = (f"sabit {sched.get('max_epochs')} epoch, erken durdurma yok, LR kosinüsle sıfıra iner; son epoch'un ağırlıkları"
              if sched.get("fixed_epochs") else "erken durdurma (val_loss, sabır 15)")
    L = ["# Eski ve yeni eğitim protokolünün karşılaştırması", "",
         f"Ortak tamamlanan katlar: {', '.join(map(str, common))} ({len(common)}/10). "
         "Eski: her kayıttan orta pencere + bir çoğaltılmış kopya (`results_10fold/`). "
         f"Yeni: tüm pencereler + birer kopya, kaynak kayıt bazında doğrulama; {recipe} (`{out_dir.name}/`). "
         "Değerler Keras (float) modelinin test doğruluğudur, %.", "",
         "## Kat bazında", "",
         "| Test katı | Tek pencere: eski | yeni | fark | Oylama: eski | yeni | fark | Pencere bazında (yeni) | "
         "Epoch: eski | yeni | Süre dk: eski | yeni |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for f in common:
        o, n = old[f], new[f]
        ov = o["voting"]["accuracy"] if o.get("voting") else float("nan")
        rows.append((f, o["test_accuracy"], n["test_accuracy"], ov, n["voting"]["accuracy"],
                     n["window_level"]["accuracy"]))
        ep = (f"{n['epochs_trained']}" if (n.get("schedule") or {}).get("fixed_epochs")
              else f"{n['epochs_trained']} (seçilen {n.get('selected_epoch', n.get('best_epoch'))})")
        L.append(f"| {f} | {pct(o['test_accuracy'])} | {pct(n['test_accuracy'])} | "
                 f"{100 * (n['test_accuracy'] - o['test_accuracy']):+.2f} | {pct(ov)} | "
                 f"{pct(n['voting']['accuracy'])} | {100 * (n['voting']['accuracy'] - ov):+.2f} | "
                 f"{pct(n['window_level']['accuracy'])} | {o['epochs_trained']} | "
                 f"{ep} | {o['duration_sec'] / 60:.1f} | {n['duration_sec'] / 60:.1f} |")
    a = np.array([r[1:] for r in rows], dtype=float)
    paired = {}
    if len(common) > 1:
        m, s = a.mean(axis=0), a.std(axis=0, ddof=1)
        L.append(f"| **Ortalama ± std** | {pct(m[0])} ± {pct(s[0])} | {pct(m[1])} ± {pct(s[1])} | "
                 f"{100 * (m[1] - m[0]):+.2f} | {pct(m[2])} ± {pct(s[2])} | {pct(m[3])} ± {pct(s[3])} | "
                 f"{100 * (m[3] - m[2]):+.2f} | {pct(m[4])} ± {pct(s[4])} | | | | |")
        paired = {"single_window": paired_diff(a[:, 1], a[:, 0]), "voting": paired_diff(a[:, 3], a[:, 2])}
        L += ["", "## Kat bazında eşli karşılaştırma (yeni - eski, puan)", "",
              f"Aynı test katında yeni ve eski doğruluk farkı; %95 aralık {len(common)} katın farkları üzerinden "
              "t dağılımıyla (serbestlik derecesi kat sayısı - 1). Std örneklem standart sapmasıdır.", "",
              "| Ölçüt | Ortalama fark | Farkların std'si | %95 aralık | İyileşen kat | Kötüleşen kat |",
              "|---|---|---|---|---|---|"]
        for name, key in (("Tek pencere", "single_window"), ("Pencere oylaması", "voting")):
            p_ = paired[key]
            ci = p_.get("ci95")
            L.append(f"| {name} | {p_['mean_diff']:+.2f} | {p_.get('std_diff', float('nan')):.2f} | "
                     + (f"{ci[0]:+.2f} ; {ci[1]:+.2f}" if ci else "-")
                     + f" | {p_['folds_improved']}/{p_['n_folds']} | {p_['folds_worse']}/{p_['n_folds']} |")
        tf_s, tf_v = [new[f]["tflite"]["test_accuracy"] for f in common], [new[f]["tflite"]["voting_accuracy"] for f in common]
        L += ["", "## Yeni model: Keras ve quantize TFLite (kat ortalaması ± std)", "",
              "| Model | Tek pencere | Oylama |", "|---|---|---|",
              f"| Keras (float) | {pct(m[1])} ± {pct(s[1])} | {pct(m[3])} ± {pct(s[3])} |",
              f"| TFLite (dynamic-range quantization) | {pct(np.mean(tf_s))} ± {pct(np.std(tf_s, ddof=1))} | "
              f"{pct(np.mean(tf_v))} ± {pct(np.std(tf_v, ddof=1))} |"]
    (out_dir / "karsilastirma_eslestirilmis.json").write_text(json.dumps(
        {"common_folds": common, "old_dir": OLD_DIR.name, "new_dir": out_dir.name, "paired": paired},
        indent=2, ensure_ascii=False), encoding="utf-8")

    if 10 in new:
        n = new[10]
        L += ["", "## Fold 10 modeli (telefon adayı: Fold 1-9 eğitim, Fold 10 test)", "",
              "TFLite satırları quantize edilmiş modeldir ve telefondaki gibi pencere pencere çalıştırılmıştır.", "",
              "| Model | Tek pencere | Oylama | Pencere bazında |", "|---|---|---|---|",
              f"| Yeni, Keras (float) | {pct(n['test_accuracy'])} | {pct(n['voting']['accuracy'])} | "
              f"{pct(n['window_level']['accuracy'])} |",
              f"| Yeni, quantize TFLite | {pct(n['tflite']['test_accuracy'])} | {pct(n['tflite']['voting_accuracy'])} | "
              f"{pct(n['tflite']['window_accuracy'])} |"]
        dep = out_dir / "deployed_model_fold10.json"
        if dep.exists():
            d = json.loads(dep.read_text(encoding="utf-8"))
            L.append(f"| Telefondaki mevcut `model.tflite` (eski tarif) | {pct(d['test_accuracy'])} | "
                     f"{pct(d['voting']['accuracy'])} | {pct(d['window_level']['accuracy'])} |")
        if 10 in old:
            L.append(f"| Eski 10 katlı koşunun Fold 10 modeli, Keras | {pct(old[10]['test_accuracy'])} | "
                     f"{pct(old[10]['voting']['accuracy'])} | - |")

    csv = ["metric,class,support_total,old_recall_pooled,new_recall_pooled,new_precision_pooled,new_f1_pooled,"
           "old_recall_foldmean,new_recall_foldmean,old_f1_foldmean,new_f1_foldmean"]
    for title, get, get_cm in (
            ("Tek pencere", lambda r: r["per_class"], lambda r: r.get("confusion")),
            ("Pencere oylaması", lambda r: r["voting"]["per_class"] if r.get("voting") else None,
             lambda r: (r.get("voting") or {}).get("confusion"))):
        if any(get(old[f]) is None for f in common):
            continue
        po = pooled_per_class([old[f] for f in common], get, get_cm, class_names)
        pn = pooled_per_class([new[f] for f in common], get, get_cm, class_names)
        L += ["", f"## Sınıf bazında: {title}", "",
              f"{len(common)} katın tamamı üzerinden. Havuzlanmış duyarlılık = o sınıfın tüm katlardaki kayıtlarından doğru "
              "bulunanların oranı. F1, kat başına hesaplanıp ortalanmıştır.", "",
              "| Sınıf | Kayıt | Duyarlılık (havuzlanmış): eski | yeni | fark | F1 (kat ortalaması): eski | yeni | fark |",
              "|---|---|---|---|---|---|---|---|"]
        for c in class_names:
            o = [get(old[f])[c] for f in common]
            n = [get(new[f])[c] for f in common]
            orc, nrc = np.mean([x["recall"] for x in o]), np.mean([x["recall"] for x in n])
            of1, nf1 = np.mean([x["f1"] for x in o]), np.mean([x["f1"] for x in n])
            L.append(f"| {c} | {pn[c]['support']} | {pct(po[c]['recall'])} | {pct(pn[c]['recall'])} | "
                     f"{100 * (pn[c]['recall'] - po[c]['recall']):+.2f} | {pct(of1)} | {pct(nf1)} | "
                     f"{100 * (nf1 - of1):+.2f} |")
            csv.append(f"{title},{c},{pn[c]['support']},{po[c]['recall']:.4f},{pn[c]['recall']:.4f},"
                       f"{pn[c].get('precision', float('nan')):.4f},{pn[c].get('f1', float('nan')):.4f},"
                       f"{orc:.4f},{nrc:.4f},{of1:.4f},{nf1:.4f}")
    (out_dir / "karsilastirma.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out_dir / "karsilastirma_sinif.csv").write_text("\n".join(csv) + "\n", encoding="utf-8")
    print(f"Karşılaştırma yazıldı: {out_dir / 'karsilastirma.md'}")


def check_val_curve(res: dict, probs_path: Path, ref_dir: Path, fold: int) -> dict:
    """Katın doğrulama eğrisini bir tarif denemesininkiyle (--val-only çıktısı) birebir karşılaştırır.

    Yalnızca doğrulama verisi kullanılır: epoch başına kayıp/doğruluk geçmişi, pencere ve kayıt bazında
    doğrulama doğruluğu ve son epoch'un doğrulama olasılıkları (bit düzeyinde)."""
    ref = json.loads((ref_dir / f"fold{fold}_valonly.json").read_text(encoding="utf-8"))
    out = {"fold": fold, "reference": str(ref_dir), "checks": {}}
    for k in ("loss", "accuracy", "val_loss", "val_accuracy"):
        out["checks"][f"history.{k}"] = res["history"][k] == ref["history"][k]
    for k in ("val_window_accuracy_per_epoch", "val_clip_voting_accuracy_per_epoch"):
        out["checks"][k] = res.get(k) == ref.get(k)
    with np.load(ref_dir / f"fold{fold}_val_epochs.npz") as z, np.load(probs_path) as w:
        a, b = z["val_window_probs_epochs"][-1], w["val_window_probs"]
        out["checks"]["val_window_label"] = bool(np.array_equal(z["val_window_label"], w["val_window_label"]))
        out["checks"]["final_val_probs_bitwise"] = bool(a.shape == b.shape and np.array_equal(a, b))
        out["final_val_probs_max_abs_diff"] = float(np.abs(a - b).max()) if a.shape == b.shape else None
    out["epochs"] = [len(res["history"]["loss"]), len(ref["history"]["loss"])]
    out["identical"] = all(out["checks"].values())
    return out


def git_state() -> dict:
    import subprocess
    try:
        run = lambda *a: subprocess.run(["git", *a], cwd=BASE_DIR, capture_output=True, text=True,   # noqa: E731
                                        encoding="utf-8", errors="replace").stdout.strip()
        dirty = [ln for ln in run("status", "--porcelain").splitlines() if ln and not ln.startswith("??")]
        return {"commit": run("rev-parse", "HEAD"), "branch": run("rev-parse", "--abbrev-ref", "HEAD"),
                "tracked_files_modified": dirty}
    except Exception as e:                                           # git yoksa koşu durmasın
        return {"commit": None, "error": str(e)}


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="UrbanSound8K 10 katlı çapraz doğrulama, tüm pencerelerle (v2)")
    ap.add_argument("--folds", type=int, nargs="*", default=ALL_FOLDS, help="koşulacak test katları")
    ap.add_argument("--prepare-only", action="store_true", help="yalnızca özellik önbelleğini çıkar")
    ap.add_argument("--eval-deployed", action="store_true", help="kökteki model.tflite'ı Fold 10'da ölç")
    ap.add_argument("--compare", action="store_true", help="eski/yeni karşılaştırma tablosunu yaz")
    ap.add_argument("--workers", type=int, default=min(10, max(1, (os.cpu_count() or 2) // 2)),
                    help="önbellek çıkarımı için süreç sayısı")
    ap.add_argument("--deterministic", action=argparse.BooleanOptionalAction, default=True,
                    help="TensorFlow işlemlerini deterministik çalıştır (yaklaşık %%40 yavaş)")
    ap.add_argument("--out", type=Path, default=OUT_DIR, help="çıktı klasörü")
    ap.add_argument("--fixed-epochs", type=int, default=None,
                    help="sabit epoch sayısı: erken durdurma yok, LR kosinüsle sıfıra iner (ısınma aynı)")
    ap.add_argument("--val-only", action="store_true",
                    help="tarif denemesi: test katı yüklenmez/değerlendirilmez, yalnızca doğrulama çıktıları yazılır")
    ap.add_argument("--expect-val-from", type=Path, default=None,
                    help="bu deneme klasöründeki (--val-only çıktısı) doğrulama eğrisiyle birebir aynı olmalı; "
                         "değilse koşu durur (çıkış kodu 3)")
    ap.add_argument("--expect-val-fold", type=int, default=10, help="--expect-val-from hangi kat için denetlenir")
    ap.add_argument("--same-split-as", type=Path, default=None,
                    help="doğrulama ayrımını bu olasılık dosyasındakiyle (fold*_probs.npz) karşılaştır; farklıysa dur")
    # Yalnızca hızlı deneme içindir; resmi koşularda kullanılmaz:
    ap.add_argument("--epochs", type=int, default=None, help="(deneme) en çok epoch; varsayılan train.EPOCHS")
    ap.add_argument("--train-folds", type=int, nargs="*", default=None, help="(deneme) eğitim katları")
    args = ap.parse_args()

    out_dir = args.out
    (out_dir / "logs").mkdir(parents=True, exist_ok=True)
    from train import load_metadata, METADATA_PATH
    df = load_metadata(METADATA_PATH)
    class_names = df.sort_values("classID")["class"].drop_duplicates().tolist()

    if args.compare and not (args.eval_deployed or args.prepare_only):
        write_summary(out_dir)
        write_comparison(out_dir, class_names)
        return

    needed = sorted(set(ALL_FOLDS if args.prepare_only else
                        ([10] if args.eval_deployed else (args.train_folds or ALL_FOLDS) + args.folds)))
    prepare_caches(needed, args.workers)
    if args.prepare_only:
        return
    if args.eval_deployed:
        eval_deployed(class_names, out_dir)
        return

    import tensorflow as tf
    if args.deterministic:
        tf.config.experimental.enable_op_determinism()
    hw = hardware_info()
    info_path = out_dir / "run_info.json"
    prev = json.loads(info_path.read_text(encoding="utf-8")).get("invocations", []) if info_path.exists() else []
    info_path.write_text(json.dumps({"invocations": prev + [{
        "git": git_state(), "hardware_software": hw, "command": " ".join(sys.argv),
        "started": time.strftime("%Y-%m-%d %H:%M:%S"), "deterministic_ops": bool(args.deterministic),
        "fixed_epochs": args.fixed_epochs, "val_only": bool(args.val_only), "folds": args.folds,
        "window": {"sr": SR, "win_samples": WIN, "hop_samples": HOP}, "seed_base": SEED_BASE,
    }]}, indent=2, ensure_ascii=False), encoding="utf-8")

    for fold in args.folds:
        out_file = out_dir / (f"fold{fold}_valonly.json" if args.val_only else f"fold{fold}.json")
        if out_file.exists():
            print(f"[fold {fold}] zaten tamamlanmış, atlanıyor ({out_file})")
            continue
        tee = Tee(out_dir / "logs" / f"fold{fold}_train.log")
        sys.stdout = tee
        try:
            print(f"\n{'=' * 60}\n[fold {fold}] "
                  + ("YALNIZ DOĞRULAMA (test katı kullanılmıyor)" if args.val_only else "test katı olarak koşuluyor")
                  + f"... "
                  f"({time.strftime('%Y-%m-%d %H:%M:%S')}; {hw.get('cpu')}, GPU: {hw.get('tf_gpus') or 'yok'})\n"
                  f"{'=' * 60}", flush=True)
            res = run_fold(fold, class_names, args, out_dir)
            res["hardware_software"] = hw
            out_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            if args.val_only:
                print(f"[fold {fold}] yalnız doğrulama | son epoch: pencere "
                      f"{res['val_window_accuracy_per_epoch'][-1] * 100:.2f}% | kayıt (oylama) "
                      f"{res['val_clip_voting_accuracy_per_epoch'][-1] * 100:.2f}% | "
                      f"{res['epochs_trained']} epoch | {res['duration_sec'] / 60:.1f} dk", flush=True)
                continue
            print(f"[fold {fold}] tek pencere {res['test_accuracy'] * 100:.2f}% | oylama "
                  f"{res['voting']['accuracy'] * 100:.2f}% | pencere bazında "
                  f"{res['window_level']['accuracy'] * 100:.2f}% | TFLite tek/oylama "
                  f"{res['tflite']['test_accuracy'] * 100:.2f}/{res['tflite']['voting_accuracy'] * 100:.2f}% | "
                  f"{res['epochs_trained']} epoch (kullanılan: {res['selected_epoch']}) | "
                  f"{res['duration_sec'] / 60:.1f} dk", flush=True)
            if args.expect_val_from and fold == args.expect_val_fold:
                chk = check_val_curve(res, out_dir / f"fold{fold}_probs.npz", args.expect_val_from, fold)
                (out_dir / f"fold{fold}_val_check.json").write_text(
                    json.dumps(chk, indent=2, ensure_ascii=False), encoding="utf-8")
                print(f"[fold {fold}] doğrulama eğrisi {args.expect_val_from} ile birebir aynı: {chk['identical']} "
                      f"{chk['checks']}", flush=True)
                if not chk["identical"]:
                    print(f"[fold {fold}] DOĞRULAMA EĞRİSİ DENEMEYLE AYNI DEĞİL - koşu durduruldu.", flush=True)
                    raise SystemExit(3)
        finally:
            sys.stdout = tee.out
            tee.f.close()
    if args.val_only:
        return
    write_summary(out_dir)
    write_comparison(out_dir, class_names)


if __name__ == "__main__":
    main()
