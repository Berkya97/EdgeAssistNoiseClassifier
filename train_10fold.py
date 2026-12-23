# -*- coding: utf-8 -*-
"""
UrbanSound8K - Resmi 10-Fold Capraz Dogrulama
==============================================
train.py'deki mimari ve hiperparametrelerle 10 ayri deney kosar:
her deneyde 1 fold test, kalan 9 fold egitim olur.
Sonuclar results_10fold/ klasorune yazilir (JSON + CSV + ozet).

Kullanim:
    python train_10fold.py                 # 10 deneyin tamami (pencere oylamasi dahil)
    python train_10fold.py --folds 3 7     # sadece belirli foldlar (devam etmek icin)
    python train_10fold.py --no-voting     # klip basina tek merkezi pencere (eski davranis)

Pencere oylamasi (--voting, varsayilan acik):
    Test klipi (<=4 s) 0,5 s kaymali 1 s pencerelere bolunur, her pencerenin
    softmax ciktisi ortalanir ve klip etiketi bu ortalamadan alinir
    (literaturdeki "probability voting", orn. Piczak 2015). Egitim degismez;
    yalnizca degerlendirme zenginlesir. Iki sonuc da ayri ayri raporlanir.

Notlar:
- Mel ozellikleri fold basina bir kez cikarilip cache/ altina kaydedilir;
  10 deney boyunca tekrar kullanilir (ilk calistirma en yavas olandir).
- Deney tamamlanan fold results_10fold/fold{N}.json olarak kaydedilir;
  script yeniden calistirilirsa tamamlanmis foldlar atlanir.
- Konuslandirilan model degismez: bu script yalnizca raporlama icindir.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import tensorflow as tf

# train.py ile ayni klasorde olmali
from train import (
    load_metadata, get_audio_path, load_and_preprocess_audio,
    extract_mel_spectrogram, augment_audio, spec_augment, mixup,
    build_model, WarmupCosineDecay,
    METADATA_PATH, BASE_DIR,
    EPOCHS, BATCH_SIZE, LEARNING_RATE, VALIDATION_SPLIT,
    LABEL_SMOOTHING, MIXUP_ALPHA, WARMUP_EPOCHS,
)

CACHE_DIR = BASE_DIR / "cache_10fold"
OUT_DIR = BASE_DIR / "results_10fold"
VOTE_HOP_SEC = 0.5   # oylama pencereleri arasi kayma
import librosa  # pencere cikarimi icin (train.py de kullaniyor)


def extract_clip_windows(file_path):
    """Klibi tam uzunlukta yukler, 0,5 s kaymali 1,0 s pencereler dondurur."""
    y, _ = librosa.load(str(file_path), sr=16000, mono=True)
    target = 16000  # 1 saniye
    if len(y) <= target:
        y = np.pad(y, (0, target - len(y)), mode="constant")
        return [y.astype(np.float32)]
    hop = int(VOTE_HOP_SEC * 16000)
    starts = list(range(0, len(y) - target + 1, hop))
    if starts[-1] != len(y) - target:          # son pencere klip sonuna hizali
        starts.append(len(y) - target)
    return [y[s:s + target].astype(np.float32) for s in starts]


def prepare_fold_windows_cached(df, fold: int):
    """Test fold'unun cok-pencereli ozellikleri (oylama icin, cache'li).
    Doner: X (toplam_pencere, 64, 30, 1), y_clip (klip etiketi), counts (klip basina pencere)."""
    CACHE_DIR.mkdir(exist_ok=True)
    cache_file = CACHE_DIR / f"fold{fold}_windows.npz"
    if cache_file.exists():
        z = np.load(cache_file)
        return z["X"], z["y_clip"], z["counts"]

    df_f = df[df["fold"] == fold].reset_index(drop=True)
    X_list, y_clip, counts = [], [], []
    for _, row in df_f.iterrows():
        fp = get_audio_path(row)
        if not fp.exists():
            continue
        wins = extract_clip_windows(fp)
        for w in wins:
            X_list.append(extract_mel_spectrogram(w))
        y_clip.append(int(row["classID"]))
        counts.append(len(wins))

    X = np.expand_dims(np.array(X_list, dtype=np.float32), -1)
    y_clip = np.array(y_clip, dtype=np.int32)
    counts = np.array(counts, dtype=np.int32)
    np.savez_compressed(cache_file, X=X, y_clip=y_clip, counts=counts)
    print(f"  fold{fold} oylama cache: {len(y_clip)} klip, {len(X)} pencere")
    return X, y_clip, counts


def prepare_fold_cached(df, fold: int):
    """Bir fold'un orijinal + augmente ozelliklerini cikarir (cache'li)."""
    CACHE_DIR.mkdir(exist_ok=True)
    cache_file = CACHE_DIR / f"fold{fold}.npz"
    if cache_file.exists():
        z = np.load(cache_file)
        return z["Xo"], z["yo"], z["Xa"], z["ya"]

    rng = np.random.default_rng(42 + fold)
    df_f = df[df["fold"] == fold].reset_index(drop=True)
    Xo, yo, Xa, ya = [], [], [], []
    for _, row in df_f.iterrows():
        fp = get_audio_path(row)
        if not fp.exists():
            print(f"  Uyari: dosya yok: {fp}")
            continue
        y_audio = load_and_preprocess_audio(fp)
        cid = int(row["classID"])
        mel = extract_mel_spectrogram(y_audio)
        Xo.append(mel); yo.append(cid)
        # augmente kopya (yalnizca egitimde kullanilacak)
        y_aug = augment_audio(y_audio.copy(), rng)
        mel_aug = spec_augment(extract_mel_spectrogram(y_aug), rng)
        Xa.append(mel_aug); ya.append(cid)

    Xo = np.expand_dims(np.array(Xo, dtype=np.float32), -1)
    Xa = np.expand_dims(np.array(Xa, dtype=np.float32), -1)
    yo = np.array(yo, dtype=np.int32)
    ya = np.array(ya, dtype=np.int32)
    np.savez_compressed(cache_file, Xo=Xo, yo=yo, Xa=Xa, ya=ya)
    print(f"  fold{fold} cache yazildi: {Xo.shape[0]} orijinal + {Xa.shape[0]} augmente")
    return Xo, yo, Xa, ya


def run_fold(df, test_fold: int, class_names, voting: bool = True):
    """Tek deney: test_fold disindaki 9 fold ile egit, test_fold ile test et."""
    t0 = time.time()
    num_classes = len(class_names)
    train_folds = [f for f in range(1, 11) if f != test_fold]

    # Egitim: 9 fold'un orijinal + augmente ornekleri
    Xtr_list, ytr_list = [], []
    for f in train_folds:
        Xo, yo, Xa, ya = prepare_fold_cached(df, f)
        Xtr_list += [Xo, Xa]; ytr_list += [yo, ya]
    X_train = np.concatenate(Xtr_list); y_train = np.concatenate(ytr_list)
    # Test: yalnizca orijinal ornekler
    X_test, y_test, _, _ = prepare_fold_cached(df, test_fold)

    # Normalizasyon (yalnizca egitim istatistikleriyle - sizinti yok)
    x_min, x_max = float(X_train.min()), float(X_train.max())
    denom = (x_max - x_min) if (x_max - x_min) > 1e-6 else 1.0
    X_train = ((X_train - x_min) / denom).astype(np.float32)
    X_test = ((X_test - x_min) / denom).astype(np.float32)

    y_train_oh = tf.keras.utils.to_categorical(y_train, num_classes).astype(np.float32)
    y_test_oh = tf.keras.utils.to_categorical(y_test, num_classes).astype(np.float32)

    # Karistir + validation ayir (train.py ile ayni: %10, test fold'a dokunulmaz)
    rng = np.random.default_rng(42 + test_fold)
    idx = rng.permutation(len(X_train))
    X_train, y_train_oh = X_train[idx], y_train_oh[idx]
    split = int(len(X_train) * (1 - VALIDATION_SPLIT))
    X_tr, X_val = X_train[:split], X_train[split:]
    y_tr, y_val = y_train_oh[:split], y_train_oh[split:]
    X_tr, y_tr = mixup(X_tr, y_tr, alpha=MIXUP_ALPHA, rng=rng)

    # Model + LR zamanlayici (train.py ile ayni)
    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(42 + test_fold)
    model = build_model(X_tr.shape[1:], num_classes)
    steps = len(X_tr) // BATCH_SIZE
    cosine = tf.keras.optimizers.schedules.CosineDecay(
        initial_learning_rate=LEARNING_RATE,
        decay_steps=steps * (EPOCHS - WARMUP_EPOCHS), alpha=1e-6)
    warm = WarmupCosineDecay(steps * WARMUP_EPOCHS, LEARNING_RATE, cosine)
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=warm),
        loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=LABEL_SMOOTHING),
        metrics=["accuracy"])

    hist = model.fit(
        X_tr, y_tr, batch_size=BATCH_SIZE, epochs=EPOCHS,
        validation_data=(X_val, y_val), verbose=2,
        callbacks=[tf.keras.callbacks.EarlyStopping(
            monitor="val_loss", patience=15, restore_best_weights=True, verbose=1)])

    test_loss, test_acc = model.evaluate(X_test, y_test_oh, verbose=0)

    # Sinif bazli rapor
    y_pred = np.argmax(model.predict(X_test, verbose=0), axis=1)
    per_class = {}
    for c in range(num_classes):
        mask = (y_test == c)
        tp = int(((y_pred == c) & mask).sum())
        fp = int(((y_pred == c) & ~mask).sum())
        fn = int(((y_pred != c) & mask).sum())
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        per_class[class_names[c]] = {
            "precision": round(prec, 4), "recall": round(rec, 4),
            "f1": round(f1, 4), "support": int(mask.sum())}

    # Pencere oylamasi (probability voting) ile klip duzeyi degerlendirme
    voting_result = None
    if voting:
        Xw, y_clip, counts = prepare_fold_windows_cached(df, test_fold)
        Xw = ((Xw - x_min) / denom).astype(np.float32)
        probs = model.predict(Xw, batch_size=256, verbose=0)
        # klip basina softmax ortalamasi
        clip_preds = np.zeros(len(y_clip), dtype=np.int64)
        pos = 0
        for i, c in enumerate(counts):
            clip_preds[i] = int(np.argmax(probs[pos:pos + c].mean(axis=0)))
            pos += c
        vote_acc = float((clip_preds == y_clip).mean())
        per_class_vote = {}
        for c in range(num_classes):
            mask = (y_clip == c)
            tp = int(((clip_preds == c) & mask).sum())
            fp = int(((clip_preds == c) & ~mask).sum())
            fn = int(((clip_preds != c) & mask).sum())
            prec = tp / (tp + fp) if tp + fp else 0.0
            rec = tp / (tp + fn) if tp + fn else 0.0
            f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
            per_class_vote[class_names[c]] = {
                "precision": round(prec, 4), "recall": round(rec, 4),
                "f1": round(f1, 4), "support": int(mask.sum())}
        voting_result = {
            "accuracy": round(vote_acc, 4),
            "mean_windows_per_clip": round(float(counts.mean()), 2),
            "per_class": per_class_vote,
        }

    return {
        "test_fold": test_fold,
        "test_accuracy": round(float(test_acc), 4),
        "voting": voting_result,
        "test_loss": round(float(test_loss), 4),
        "epochs_trained": len(hist.history["loss"]),
        "train_samples": int(len(X_tr)),
        "test_samples": int(len(X_test)),
        "x_min": x_min, "x_max": x_max,
        "per_class": per_class,
        "duration_sec": round(time.time() - t0, 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", type=int, nargs="*", default=list(range(1, 11)),
                    help="Kosulacak test foldlari (varsayilan: 1-10)")
    ap.add_argument("--voting", action=argparse.BooleanOptionalAction, default=True,
                    help="Pencere oylamasi ile klip duzeyi degerlendirme (varsayilan: acik)")
    args = ap.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    df = load_metadata(METADATA_PATH)
    class_names = df.sort_values("classID")["class"].drop_duplicates().tolist()

    for fold in args.folds:
        out_file = OUT_DIR / f"fold{fold}.json"
        if out_file.exists():
            print(f"[fold {fold}] zaten tamamlanmis, atlaniyor ({out_file})")
            continue
        print(f"\n{'='*60}\n[fold {fold}] test fold'u olarak kosuluyor...\n{'='*60}")
        res = run_fold(df, fold, class_names, voting=args.voting)
        out_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        vote_str = (f"  |  oylama: {res['voting']['accuracy']*100:.2f}%"
                    if res.get("voting") else "")
        print(f"[fold {fold}] doğruluk (tek pencere): {res['test_accuracy']*100:.2f}%"
              f"{vote_str}  ({res['duration_sec']/60:.1f} dk)")

    # Toplam ozet (tamamlanan foldlar uzerinden)
    results = []
    for f in range(1, 11):
        p = OUT_DIR / f"fold{f}.json"
        if p.exists():
            results.append(json.loads(p.read_text(encoding="utf-8")))
    if not results:
        return
    accs = np.array([r["test_accuracy"] for r in results])
    summary = {
        "completed_folds": [r["test_fold"] for r in results],
        "accuracies": {f"fold{r['test_fold']}": r["test_accuracy"] for r in results},
        "mean_accuracy": round(float(accs.mean()), 4),
        "std_accuracy": round(float(accs.std(ddof=1)), 4) if len(accs) > 1 else 0.0,
        "min": round(float(accs.min()), 4), "max": round(float(accs.max()), 4),
    }
    vote_results = [r for r in results if r.get("voting")]
    if vote_results:
        vaccs = np.array([r["voting"]["accuracy"] for r in vote_results])
        summary["voting"] = {
            "completed_folds": [r["test_fold"] for r in vote_results],
            "accuracies": {f"fold{r['test_fold']}": r["voting"]["accuracy"]
                           for r in vote_results},
            "mean_accuracy": round(float(vaccs.mean()), 4),
            "std_accuracy": round(float(vaccs.std(ddof=1)), 4) if len(vaccs) > 1 else 0.0,
            "min": round(float(vaccs.min()), 4), "max": round(float(vaccs.max()), 4),
        }
    (OUT_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    # CSV + okunabilir ozet
    lines = ["fold,accuracy,accuracy_voting"]
    for r in results:
        v = r["voting"]["accuracy"] if r.get("voting") else ""
        lines.append(f"{r['test_fold']},{r['test_accuracy']},{v}")
    (OUT_DIR / "accuracies.csv").write_text("\n".join(lines), encoding="utf-8")

    print(f"\n{'='*60}")
    print(f"10-FOLD CV OZETI ({len(results)}/10 fold tamamlandi)")
    for r in results:
        v = (f"   oylama: {r['voting']['accuracy']*100:6.2f}%"
             if r.get("voting") else "")
        print(f"  fold {r['test_fold']:2d}: {r['test_accuracy']*100:6.2f}%{v}")
    print(f"  Ortalama (tek pencere): {summary['mean_accuracy']*100:.2f}% "
          f"± {summary['std_accuracy']*100:.2f}")
    if "voting" in summary:
        sv = summary["voting"]
        print(f"  Ortalama (oylama):      {sv['mean_accuracy']*100:.2f}% "
              f"± {sv['std_accuracy']*100:.2f}")
        print(f"  Makale icin: \"resmî 10-katlı çapraz doğrulamada tek pencere ile "
              f"%{summary['mean_accuracy']*100:.2f} ± {summary['std_accuracy']*100:.2f}, "
              f"pencere oylaması ile %{sv['mean_accuracy']*100:.2f} "
              f"± {sv['std_accuracy']*100:.2f}\"")
    else:
        print(f"  Makale icin: \"resmî 10-katlı çapraz doğrulamada "
              f"%{summary['mean_accuracy']*100:.2f} ± {summary['std_accuracy']*100:.2f}\"")
    print('='*60)


if __name__ == "__main__":
    main()
