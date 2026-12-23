"""
Ham ses pencere önbelleği (cache_10fold_wave/): ön eğitimli sunucu modeli adayları için.

cache_10fold_v2 (train_10fold_v2.build_fold_cache) ile AYNI pencereleri ve AYNI çoğaltılmış
kopyaları, Mel yerine ham dalga biçimi olarak saklar. Döngü, build_fold_cache'in döngüsünün
aynısıdır: aynı kat tohumu (42 + kat), aynı sırayla aynı rastgele çekilişler (augment_audio,
ardından spec_augment). Mel maskelemesi (spec_augment) dalga biçimine uygulanamaz; yalnızca
rastgele sayı üretecini aynı durumda tutmak ve denetim için çağrılır.

Denetim: her pencere için burada hesaplanan Mel, cache_10fold_v2'deki X / Xa / Xc ile
karşılaştırılır; fark sıfır değilse (aynı ortamda sıfır olmalı) kat "uyuşmuyor" diye işaretlenir
ve betik hata koduyla çıkar. Böylece saklanan dalga biçimlerinin telefon modelinin eğitildiği
pencerelerle aynı olduğu gösterilir.

Çıktı (kat başına):
    fold{N}_W.npy   (pencere, 16000) float32  özgün pencereler
    fold{N}_Wa.npy  (pencere, 16000) float32  çoğaltılmış kopyalar (ses çoğaltmaları; Mel maskesi yok)
    fold{N}_Wc.npy  (kayıt, 16000)   float32  kaydın orta penceresi ("tek pencere" ölçütü için)
Kayıt / pencere eşleşmesi, etiketler ve fsID'ler cache_10fold_v2/fold{N}.npz içindekilerle aynıdır
(clip_idx, start_sample, y_clip, fsid, names, counts) ve oradan okunur.

Çalıştırma: librosa'nın çalıştığı Python 3.9 kurulumuyla (cache_10fold_v2 de onunla üretildi):
    python build_wave_cache.py [--folds 1 2 ...] [--workers 10]
Hiçbir model değerlendirmesi yapmaz.
"""

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import train_10fold_v2 as base

OUT_DIR = base.BASE_DIR / "cache_10fold_wave"


def build_fold(fold: int) -> dict:
    paths = {k: OUT_DIR / f"fold{fold}_{k}.npy" for k in ("W", "Wa", "Wc")}
    if all(p.exists() for p in paths.values()):
        return {"fold": fold, "cached": True}
    import librosa
    from train import (load_metadata, get_audio_path, extract_mel_spectrogram,
                       augment_audio, spec_augment, METADATA_PATH)
    t0 = time.time()
    ref = base.load_fold(fold)                       # cache_10fold_v2: X, Xa, Xc ve eşleşme dizileri
    df = load_metadata(METADATA_PATH)
    d = df[df["fold"] == fold].reset_index(drop=True)
    rng = np.random.default_rng(base.SEED_BASE + fold)
    n_win, n_clip = len(ref["X"]), len(ref["y_clip"])
    W = np.empty((n_win, base.WIN), dtype=np.float32)
    Wa = np.empty((n_win, base.WIN), dtype=np.float32)
    Wc = np.empty((n_clip, base.WIN), dtype=np.float32)
    dx = dxa = dxc = 0.0
    i = ci = 0
    clip_idx, starts, y_clip, fsid, names, counts = [], [], [], [], [], []
    for _, row in d.iterrows():
        fp = get_audio_path(row)
        if not fp.exists():
            continue
        audio, _ = librosa.load(str(fp), sr=base.SR, mono=True)
        wins, st = base.clip_windows(audio)
        for w, s in zip(wins, st):
            mel = extract_mel_spectrogram(w)
            wa = augment_audio(w.copy(), rng)
            mela = spec_augment(extract_mel_spectrogram(wa), rng)
            assert w.shape == (base.WIN,) and wa.shape == (base.WIN,), (w.shape, wa.shape)
            assert w.dtype == np.float32 and wa.dtype == np.float32, (w.dtype, wa.dtype)
            W[i], Wa[i] = w, wa
            dx = max(dx, float(np.abs(np.asarray(mel, dtype=np.float32) - ref["X"][i]).max()))
            dxa = max(dxa, float(np.abs(np.asarray(mela, dtype=np.float32) - ref["Xa"][i]).max()))
            clip_idx.append(ci)
            starts.append(s)
            i += 1
        wc = base.center_window(audio)
        Wc[ci] = wc
        dxc = max(dxc, float(np.abs(np.asarray(extract_mel_spectrogram(wc), dtype=np.float32) - ref["Xc"][ci]).max()))
        y_clip.append(int(row["classID"]))
        fsid.append(int(row["fsID"]))
        names.append(str(row["slice_file_name"]))
        counts.append(len(wins))
        ci += 1
    layout = bool(i == n_win and ci == n_clip
                  and np.array_equal(np.asarray(clip_idx, dtype=np.int32), ref["clip_idx"])
                  and np.array_equal(np.asarray(starts, dtype=np.int32), ref["start_sample"])
                  and np.array_equal(np.asarray(y_clip, dtype=np.int32), ref["y_clip"])
                  and np.array_equal(np.asarray(fsid, dtype=np.int64), ref["fsid"])
                  and np.array_equal(np.asarray(names), ref["names"])
                  and np.array_equal(np.asarray(counts, dtype=np.int32), ref["counts"]))
    info = {"fold": fold, "cached": False, "clips": ci, "windows": i, "layout_same_as_cache_v2": layout,
            "mel_max_abs_diff_X": dx, "mel_max_abs_diff_Xa": dxa, "mel_max_abs_diff_Xc": dxc,
            "augmented_copy_differs_from_original_frac": float(np.mean(np.any(W != Wa, axis=1))),
            "peak_abs_W": float(np.abs(W).max()), "peak_abs_Wa": float(np.abs(Wa).max())}
    info["ok"] = bool(layout and dx == 0.0 and dxa == 0.0 and dxc == 0.0)
    if info["ok"]:
        OUT_DIR.mkdir(exist_ok=True)
        for k, a in (("W", W), ("Wa", Wa), ("Wc", Wc)):
            tmp = OUT_DIR / f"fold{fold}_{k}.tmp.npy"
            np.save(tmp, a)
            tmp.replace(paths[k])
    info["seconds"] = round(time.time() - t0, 1)
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", type=int, nargs="*", default=base.ALL_FOLDS)
    ap.add_argument("--workers", type=int, default=10)
    args = ap.parse_args()
    OUT_DIR.mkdir(exist_ok=True)
    t0 = time.time()
    infos = []
    with ProcessPoolExecutor(max_workers=min(args.workers, len(args.folds))) as ex:
        for info in ex.map(build_fold, args.folds):
            infos.append(info)
            print(json.dumps(info), flush=True)
    env = {"python": sys.version.split()[0]}
    import importlib.metadata as md
    for pkg in ("numpy", "librosa", "numba", "soxr", "soundfile", "scipy"):
        try:
            env[pkg] = md.version(pkg)
        except Exception:
            env[pkg] = None
    log = OUT_DIR / "cache_check.json"
    prev = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
    log.write_text(json.dumps(prev + [{"built": time.strftime("%Y-%m-%d %H:%M:%S"), "environment": env,
                                       "folds": infos}], indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"bitti: {time.time() - t0:.0f} sn", flush=True)
    bad = [i["fold"] for i in infos if not i.get("cached") and not i.get("ok")]
    if bad:
        raise SystemExit(f"cache_10fold_v2 ile uyuşmayan katlar: {bad} (ayrıntı: {log})")


if __name__ == "__main__":
    main()
