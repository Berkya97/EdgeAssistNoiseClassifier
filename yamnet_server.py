"""
Sunucu modeli adayı 1 (seçenek B): YAMNet gövdesi donuk, üstüne telefon modelinin başlığı.
Ön kayıt: on_egitimli_denemeleri_server/ON_KAYIT.md

YAMNet (Google, AudioSet üzerinde eğitilmiş MobileNet-v1) ağırlıkları:
    pretrained_models/yamnet/yamnet.h5   (https://storage.googleapis.com/audioset/yamnet.h5)
Mimari ve ön işleme, tensorflow/models deposundaki research/audioset/yamnet (Apache 2.0)
tanımını izler. O depodaki yamnet.py `tf_keras` (Keras 2) ister ve katman adlarında "/" kullanır;
kurulu Keras 3 ikisini de kabul etmediği için gövde burada Keras 3 ile yeniden tanımlanır ve
ağırlıklar HDF5 dosyasından katman adıyla tek tek yüklenir. Ön işleme (log-Mel) resmi
features.py ile aynı tf.signal çağrılarını yapar; `check` alt komutu ikisini karşılaştırır.

Girdi: 1 sn'lik pencerenin ilk 15 600 örneği (0,975 sn) -> tek 96x64 yama -> 1024 boyutlu gömme.
(16 000 örnek verilirse resmi model sona sessizlik ekleyip ikinci, yarısı boş bir yama üretir.)

Alt komutlar:
    check                 ağırlık yükleme, ön işleme ve AudioSet etiketleri denetimi (eğitim katlarından)
    embed --folds 1 .. 9  gömme önbelleği: cache_10fold_wave -> cache_10fold_yamnet
    train ...             başlığı eğitir; argümanlar train_10fold_v2.py'ye aynen geçer.
                          Veri hazırlama, mixup, takvim, kayıt: train_10fold_v2.run_fold (değişmedi).
                          Bu aşamada yalnızca --val-only ile çalışır.
    time --run KLASOR     işlemcide pencere başına uçtan uca çıkarım süresi
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent
YAMNET_DIR = BASE_DIR / "pretrained_models" / "yamnet"
WEIGHTS = YAMNET_DIR / "yamnet.h5"
WAVE_DIR = BASE_DIR / "cache_10fold_wave"
MEL_DIR = BASE_DIR / "cache_10fold_v2"
EMB_DIR = BASE_DIR / "cache_10fold_yamnet"

# YAMNet hiperparametreleri (resmi params.py ile aynı değerler)
SR = 16000
STFT_WIN = 400            # 25 ms
STFT_HOP = 160            # 10 ms
FFT_LEN = 512
MEL_BANDS = 64
MEL_MIN_HZ, MEL_MAX_HZ = 125.0, 7500.0
LOG_OFFSET = 0.001
PATCH_FRAMES = 96         # 0,96 sn
PATCH_SAMPLES = 15600     # 0,975 sn: tek yama için gereken en kısa dalga biçimi
BN_EPS = 1e-4
EMB_DIM = 1024
NUM_AUDIOSET_CLASSES = 521

# (tür, adım, filtre): resmi _YAMNET_LAYER_DEFS
LAYERS = [("conv", 2, 32), ("sep", 1, 64), ("sep", 2, 128), ("sep", 1, 128), ("sep", 2, 256), ("sep", 1, 256),
          ("sep", 2, 512), ("sep", 1, 512), ("sep", 1, 512), ("sep", 1, 512), ("sep", 1, 512), ("sep", 1, 512),
          ("sep", 2, 1024), ("sep", 1, 1024)]


def build_backbone():
    """(96, 64) log-Mel yama -> (521 sigmoid skor, 1024 gömme). Katman adları: resmi adlarda '/' yerine '__'."""
    import tensorflow as tf
    L = tf.keras.layers

    def bn(name):
        return L.BatchNormalization(name=name, center=True, scale=False, epsilon=BN_EPS)

    inp = L.Input(shape=(PATCH_FRAMES, MEL_BANDS), name="features")
    x = L.Reshape((PATCH_FRAMES, MEL_BANDS, 1), name="reshape")(inp)
    for i, (kind, stride, filters) in enumerate(LAYERS, start=1):
        if kind == "conv":
            x = L.Conv2D(filters, 3, strides=stride, padding="same", use_bias=False, name=f"layer{i}__conv")(x)
            x = bn(f"layer{i}__conv__bn")(x)
            x = L.ReLU(name=f"layer{i}__relu")(x)
        else:
            x = L.DepthwiseConv2D(3, strides=stride, depth_multiplier=1, padding="same", use_bias=False,
                                  name=f"layer{i}__depthwise_conv")(x)
            x = bn(f"layer{i}__depthwise_conv__bn")(x)
            x = L.ReLU(name=f"layer{i}__depthwise_conv__relu")(x)
            x = L.Conv2D(filters, 1, strides=1, padding="same", use_bias=False, name=f"layer{i}__pointwise_conv")(x)
            x = bn(f"layer{i}__pointwise_conv__bn")(x)
            x = L.ReLU(name=f"layer{i}__pointwise_conv__relu")(x)
    emb = L.GlobalAveragePooling2D(name="global_average_pooling2d")(x)
    logits = L.Dense(NUM_AUDIOSET_CLASSES, use_bias=True, name="logits")(emb)
    scores = L.Activation("sigmoid", name="prediction")(logits)
    return tf.keras.Model(inp, [scores, emb], name="yamnet_backbone")


def load_weights(model, h5_path=WEIGHTS) -> dict:
    """HDF5 dosyasındaki her ağırlığı aynı adlı katmana yükler; eşleşmeyen tek bir dizi kalırsa durur."""
    import h5py
    used, n_elems = set(), 0
    with h5py.File(h5_path, "r") as f:
        for layer in model.layers:
            if not layer.weights:
                continue
            h5name = layer.name.replace("__", "/")
            if h5name not in f:
                raise SystemExit(f"HDF5 dosyasında katman yok: {h5name}")
            g = f[h5name]
            # Keras ağırlık sırası: Conv/Dense: kernel(, bias); Depthwise: depthwise_kernel; BN: beta, mean, var
            if "bn" in layer.name.split("__")[-1]:
                order = ["beta:0", "moving_mean:0", "moving_variance:0"]
            elif "depthwise_conv" in layer.name:
                order = ["depthwise_kernel:0"]
            elif layer.name == "logits":
                order = ["kernel:0", "bias:0"]
            else:
                order = ["kernel:0"]
            arrs = [np.asarray(g[f"{h5name}/{w}"]) for w in order]
            if [a.shape for a in arrs] != [tuple(w.shape) for w in layer.weights]:
                raise SystemExit(f"biçim uyuşmuyor: {layer.name}: {[a.shape for a in arrs]} / "
                                 f"{[tuple(w.shape) for w in layer.weights]}")
            layer.set_weights(arrs)
            used.update(f"{h5name}/{h5name}/{w}" for w in order)
            n_elems += sum(a.size for a in arrs)
        all_ds = []
        f.visititems(lambda n, o: all_ds.append(n) if isinstance(o, h5py.Dataset) else None)
    unused = sorted(set(all_ds) - used)
    if unused:
        raise SystemExit(f"HDF5 dosyasında kullanılmayan ağırlıklar var: {unused[:5]} ...")
    return {"tensors": len(used), "elements": int(n_elems), "model_params": int(model.count_params())}


_MEL_W = None


def log_mel_patch(wave):
    """(B, 15600) float32 dalga biçimi -> (B, 96, 64) log-Mel yama. Resmi features.py ile aynı işlemler."""
    import tensorflow as tf
    global _MEL_W
    if _MEL_W is None:
        _MEL_W = tf.signal.linear_to_mel_weight_matrix(
            num_mel_bins=MEL_BANDS, num_spectrogram_bins=FFT_LEN // 2 + 1, sample_rate=float(SR),
            lower_edge_hertz=MEL_MIN_HZ, upper_edge_hertz=MEL_MAX_HZ)
    mag = tf.abs(tf.signal.stft(signals=wave, frame_length=STFT_WIN, frame_step=STFT_HOP, fft_length=FFT_LEN))
    return tf.math.log(tf.matmul(mag, _MEL_W) + LOG_OFFSET)


def make_embedder():
    import tensorflow as tf
    model = build_backbone()
    info = load_weights(model)

    @tf.function(input_signature=[tf.TensorSpec([None, PATCH_SAMPLES], tf.float32)])
    def run(wave):
        scores, emb = model(log_mel_patch(wave), training=False)
        return scores, emb

    return model, run, info


def embed_array(run, W, batch=1024):
    """W: (n, 16000) float32 (bellek eşlemeli olabilir) -> (n, 1024) float32. Her pencerenin ilk 15 600 örneği."""
    out = np.empty((len(W), EMB_DIM), dtype=np.float32)
    for i in range(0, len(W), batch):
        w = np.ascontiguousarray(W[i:i + batch, :PATCH_SAMPLES])
        out[i:i + len(w)] = run(w)[1].numpy()
    return out


def class_names():
    import csv
    with open(YAMNET_DIR / "yamnet_class_map.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))[1:]
    return [r[2] for r in rows]


# ---------------------------------------------------------------------------
def cmd_check(args):
    import tensorflow as tf
    model, run, info = make_embedder()
    print("ağırlık yükleme:", info)
    rep = {"weights": info}

    # 1) Ön işleme: resmi features.py ile karşılaştır (yalnızca resmi dosyalar içe aktarılır)
    sys.path.append(str(YAMNET_DIR))
    import features as official_features          # noqa: E402  (tensorflow/models, Apache 2.0)
    import params as official_params              # noqa: E402
    P = official_params.Params()
    W = np.load(WAVE_DIR / "fold1_W.npy", mmap_mode="r")
    rng = np.random.default_rng(0)
    idx = np.sort(rng.choice(len(W), 32, replace=False))
    w = np.ascontiguousarray(W[idx])
    mine = log_mel_patch(tf.constant(w[:, :PATCH_SAMPLES])).numpy()
    d1, d2, n2 = 0.0, 0.0, []
    for k in range(len(w)):
        _, feat1 = official_features.waveform_to_log_mel_spectrogram_patches(tf.constant(w[k, :PATCH_SAMPLES]), P)
        assert feat1.shape == (1, PATCH_FRAMES, MEL_BANDS), feat1.shape
        d1 = max(d1, float(np.abs(feat1.numpy()[0] - mine[k]).max()))
        padded = official_features.pad_waveform(tf.constant(w[k]), P)          # 16 000 örnek verilseydi
        _, feat2 = official_features.waveform_to_log_mel_spectrogram_patches(padded, P)
        n2.append(int(feat2.shape[0]))
        d2 = max(d2, float(np.abs(feat2.numpy()[0] - mine[k]).max()))
    rep["features"] = {"windows": len(w), "max_abs_diff_vs_official_15600": d1,
                       "official_patches_for_16000_samples": sorted(set(n2)),
                       "max_abs_diff_first_patch_of_16000_vs_ours": d2,
                       "patch_frames": int(P.patch_frames), "official_params": {k: getattr(P, k) for k in (
                           "sample_rate", "stft_window_seconds", "stft_hop_seconds", "mel_bands", "mel_min_hz",
                           "mel_max_hz", "log_offset", "patch_window_seconds", "batchnorm_epsilon")}}
    print("ön işleme:", rep["features"])

    # 2) AudioSet etiketleri: her UrbanSound8K sınıfından eğitim pencereleri (Fold 1; test katı değil)
    names = class_names()
    assert len(names) == NUM_AUDIOSET_CLASSES
    z = np.load(MEL_DIR / "fold1.npz")
    win_y = z["y_clip"][z["clip_idx"]]
    from train import load_metadata, METADATA_PATH
    df = load_metadata(METADATA_PATH)
    us_names = df.sort_values("classID")["class"].drop_duplicates().tolist()
    rep["audioset_top"] = {}
    print("\nUrbanSound8K sınıfı -> YAMNet'in en yüksek ortalama skor verdiği 5 AudioSet sınıfı (Fold 1, 200'er pencere)")
    for c, cname in enumerate(us_names):
        ii = np.flatnonzero(win_y == c)
        ii = np.sort(rng.choice(ii, min(200, len(ii)), replace=False))
        scores = run(np.ascontiguousarray(W[ii, :PATCH_SAMPLES]))[0].numpy().mean(axis=0)
        top = np.argsort(scores)[::-1][:5]
        rep["audioset_top"][cname] = [[names[t], round(float(scores[t]), 3)] for t in top]
        print(f"  {cname:17s} " + " | ".join(f"{names[t]} {scores[t]:.2f}" for t in top))
    emb = embed_array(run, W[:2048])
    rep["embedding_stats"] = {"min": float(emb.min()), "max": float(emb.max()), "mean": float(emb.mean()),
                              "frac_zero": float((emb == 0).mean())}
    print("gömme istatistikleri (ilk 2048 pencere):", rep["embedding_stats"])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("yazıldı:", out)


def cmd_embed(args):
    _, run, info = make_embedder()
    EMB_DIR.mkdir(exist_ok=True)
    log = []
    for f in args.folds:
        out = EMB_DIR / f"fold{f}.npz"
        if out.exists():
            print(f"fold{f}: zaten var")
            continue
        t0 = time.time()
        meta = np.load(MEL_DIR / f"fold{f}.npz")
        W, Wa, Wc = (np.load(WAVE_DIR / f"fold{f}_{k}.npy", mmap_mode="r") for k in ("W", "Wa", "Wc"))
        assert len(W) == len(Wa) == len(meta["clip_idx"]) and len(Wc) == len(meta["y_clip"])
        # run_fold'un mixup'ı 4 boyutlu girdi bekler: (n, 1024, 1) saklanır, run_fold (n, 1024, 1, 1) yapar
        arrays = dict(X=embed_array(run, W)[..., None], Xa=embed_array(run, Wa)[..., None],
                      Xc=embed_array(run, Wc)[..., None],
                      clip_idx=meta["clip_idx"], start_sample=meta["start_sample"], y_clip=meta["y_clip"],
                      fsid=meta["fsid"], counts=meta["counts"], names=meta["names"])
        tmp = EMB_DIR / f"fold{f}.tmp.npz"
        np.savez_compressed(tmp, **arrays)
        tmp.replace(out)
        rec = {"fold": f, "windows": int(len(W)), "clips": int(len(Wc)), "seconds": round(time.time() - t0, 1)}
        log.append(rec)
        print(rec, flush=True)
    p = EMB_DIR / "embed_log.json"
    prev = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    import tensorflow as tf
    p.write_text(json.dumps(prev + [{"built": time.strftime("%Y-%m-%d %H:%M:%S"), "weights": info,
                                     "tensorflow": tf.__version__, "keras": tf.keras.__version__,
                                     "input": f"ilk {PATCH_SAMPLES} örnek", "folds": log}], indent=2,
                            ensure_ascii=False), encoding="utf-8")


def build_head(input_shape, num_classes):
    """Telefon modelinin başlığı (train.build_model'in GlobalAveragePooling'den sonraki kısmı)."""
    import tensorflow as tf
    L = tf.keras.layers
    inp = L.Input(shape=input_shape)
    x = L.Flatten()(inp)
    x = L.Dense(256, activation="relu")(x)
    x = L.Dropout(0.5)(x)
    return tf.keras.Model(inp, L.Dense(num_classes, activation="softmax")(x))


def cmd_train(rest):
    if "--val-only" not in rest:
        raise SystemExit("Bu aşamada yalnızca --val-only ile çalışır (test katları onaydan sonra).")
    import train
    import train_10fold_v2 as base
    need = [f for f in range(1, 10) if not (EMB_DIR / f"fold{f}.npz").exists()]
    if need:
        raise SystemExit(f"gömme önbelleği eksik (katlar {need}); önce: python yamnet_server.py embed")
    base.CACHE_DIR = EMB_DIR                           # load_fold gömmeleri okur
    base.prepare_caches = lambda needed, workers: None  # Mel önbelleği üretilmez; test katı gerekmez
    train.build_model = build_head                     # run_fold bunu içe aktarır
    out_dir = Path(rest[rest.index("--out") + 1])
    out_dir.mkdir(parents=True, exist_ok=True)
    import tensorflow as tf
    head = build_head((EMB_DIM, 1, 1), 10)
    info = {"model": "yamnet_donuk", "backbone_weights": str(WEIGHTS.relative_to(BASE_DIR)),
            "backbone_params": 3751369, "head_params": int(head.count_params()),
            "input": f"1 sn'lik pencerenin ilk {PATCH_SAMPLES} örneği -> 1024 boyutlu gömme (gövde donuk)",
            "data": "cache_10fold_yamnet (cache_10fold_wave'den çıkarılan gömmeler)",
            "command": " ".join(sys.argv), "started": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tensorflow": tf.__version__, "keras": tf.keras.__version__}
    p = out_dir / "model.json"
    prev = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    p.write_text(json.dumps(prev + [info], indent=2, ensure_ascii=False), encoding="utf-8")
    tf.keras.backend.clear_session()
    sys.argv = [sys.argv[0]] + rest
    base.main()


def cmd_time(args):
    """Uçtan uca: 15 600 örnek -> log-Mel -> gövde -> min-max -> başlık -> olasılık. Batch 1."""
    import tensorflow as tf
    tf.config.threading.set_intra_op_parallelism_threads(args.threads)
    tf.config.threading.set_inter_op_parallelism_threads(1)
    run_dir = Path(args.run)
    norm = json.loads((run_dir / "models" / "fold10" / "norm_params.json").read_text(encoding="utf-8"))
    x_min, denom = float(norm["x_min"]), float(norm["x_max"]) - float(norm["x_min"])
    backbone = build_backbone()
    load_weights(backbone)
    head = build_head((EMB_DIM, 1, 1), 10)
    head.load_weights(run_dir / "models" / "fold10" / "model.weights.h5")

    @tf.function(input_signature=[tf.TensorSpec([1, PATCH_SAMPLES], tf.float32)])
    def infer(wave):
        _, emb = backbone(log_mel_patch(wave), training=False)
        return head(tf.reshape((emb - x_min) / denom, (1, EMB_DIM, 1, 1)), training=False)

    W = np.load(WAVE_DIR / "fold1_W.npy", mmap_mode="r")
    idx = np.random.default_rng(0).choice(len(W), args.warmup + args.n, replace=False)
    ts = []
    for k, i in enumerate(idx):
        w = np.ascontiguousarray(W[i:i + 1, :PATCH_SAMPLES])
        t = time.perf_counter()
        infer(w).numpy()
        if k >= args.warmup:
            ts.append((time.perf_counter() - t) * 1e3)
    res = {"model": "yamnet_donuk", "threads": args.threads, "n": len(ts), "median_ms": float(np.median(ts)),
           "p95_ms": float(np.percentile(ts, 95)), "mean_ms": float(np.mean(ts)),
           "scope": "15 600 örnek -> log-Mel -> YAMNet gövdesi -> başlık -> olasılık (TensorFlow, tf.function)"}
    print(json.dumps(res, ensure_ascii=False))
    if args.out:
        p = Path(args.out)
        prev = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        p.write_text(json.dumps(prev + [res], indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "train":
        cmd_train(sys.argv[2:])
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--out", default=str(BASE_DIR / "on_egitimli_denemeleri_server" / "yamnet_denetim.json"))
    e = sub.add_parser("embed")
    e.add_argument("--folds", type=int, nargs="*", default=list(range(1, 10)))
    t = sub.add_parser("time")
    t.add_argument("--run", required=True)
    t.add_argument("--threads", type=int, default=1)
    t.add_argument("--n", type=int, default=200)
    t.add_argument("--warmup", type=int, default=20)
    t.add_argument("--out", default=None)
    args = ap.parse_args()
    {"check": cmd_check, "embed": cmd_embed, "time": cmd_time}[args.cmd](args)


if __name__ == "__main__":
    main()
