"""
Sunucu modeli: train_10fold_v2.py ile AYNI veri, pencereleme, doğrulama ayrımı, çoğaltma, mixup,
normalizasyon ve eğitim takvimi; yalnızca mimari değişir (server_models.py).

train_10fold_v2.py ve train.py DEĞİŞTİRİLMEZ. Bu betik yalnızca train.build_model'i seçilen
mimarinin kurucusuyla değiştirir ve train_10fold_v2.main()'i geri kalan argümanlarla çağırır;
veri hazırlama, eğitim ve kayıt kodunun tamamı train_10fold_v2.run_fold'dan gelir.
"--arch telefon" mimariyi değiştirmez (train.build_model aynen kullanılır).

Mimari dışında tek müdahale: model.compile her zaman jit_compile=False ile çağrılır (XLA kapalı).
CPU'da bu zaten böyleydi; ekran kartında Keras XLA'yı kendiliğinden açıyor ve deterministik kipte
eğitim duruyor (ayrıntı aşağıda, kodun içinde).

Örnek (yalnız doğrulama, test katı yüklenmez):
    python train_10fold_server.py --arch B_derin --folds 10 --val-only --fixed-epochs 30 \
        --out mimari_denemeleri_server/B_derin \
        --same-split-as tarif_denemeleri_v2/sabit30_kosinus/fold10_val_epochs.npz

Ek kip, --inputs-hash-only DOSYA: model.fit çağrıldığı anda eğitim ve doğrulama dizilerinin ve
ilk ağırlıkların SHA-256 özetlerini DOSYA'ya yazar ve eğitmeden çıkar. İki ortamın (ör. Windows/CPU
ve Docker/GPU) eğitime bit düzeyinde aynı girdilerle başladığını göstermek içindir.

Bu aşamada (mimari seçimi) betik yalnızca --val-only ile çalışır; test katı değerlendirmesi
mimari onaylandıktan sonra açılacaktır.
"""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ARCH_CHOICES = ["telefon", "A_genis", "B_derin", "C_genis_derin"]


def _sha(a) -> str:
    import numpy as np
    a = np.ascontiguousarray(a)
    return hashlib.sha256(a.tobytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--arch", required=True, choices=ARCH_CHOICES)
    ap.add_argument("--inputs-hash-only", type=Path, default=None)
    own, rest = ap.parse_known_args()

    if "--val-only" not in rest:
        raise SystemExit("Bu aşamada yalnızca --val-only ile çalışır (test katları mimari onayından sonra).")

    import train
    import train_10fold_v2 as base

    if own.arch != "telefon":
        import server_models
        train.build_model = server_models.get_builder(own.arch)     # run_fold bunu içe aktarır

    import tensorflow as tf

    # XLA kapalı. Keras 3.6.0, jit_compile="auto" iken ekran kartı görürse XLA derlemesini açar;
    # deterministik kipte XLA'nın GPU MaxPool gradyanı yoktur ("GPU MaxPool gradient ops do not yet have
    # a deterministic XLA implementation") ve eğitim ilk adımda durur. Telefon modelinin CPU koşularında
    # jit_compile zaten False idi (GPU yokken Keras açmıyor); burada da False'a sabitlenir, böylece
    # iki ortam aynı yürütme kipini kullanır ve deterministik kip açık kalır.
    _orig_compile = tf.keras.Model.compile

    def _compile_no_xla(self, *a, **k):
        k["jit_compile"] = False
        out = _orig_compile(self, *a, **k)
        print(f"[train_10fold_server] model.compile: jit_compile={self.jit_compile} (XLA kapalı), "
              f"parametre={self.count_params()}", flush=True)
        return out

    tf.keras.Model.compile = _compile_no_xla

    if own.inputs_hash_only:
        def fake_fit(self, x=None, y=None, validation_data=None, **kw):
            xv, yv = validation_data
            w = self.get_weights()
            out = {
                "arch": own.arch, "x_train_shape": list(x.shape), "x_train_dtype": str(x.dtype),
                "x_train_sha256": _sha(x), "y_train_sha256": _sha(y),
                "x_val_shape": list(xv.shape), "x_val_sha256": _sha(xv), "y_val_sha256": _sha(yv),
                "initial_weights_sha256": hashlib.sha256(b"".join(_sha(a).encode() for a in w)).hexdigest(),
                "initial_weight_tensors": len(w), "params": int(self.count_params()),
                "fit_kwargs": {k: (v if isinstance(v, (int, float, str, bool)) else type(v).__name__)
                               for k, v in kw.items()},
                "tf_gpus": [d.name for d in tf.config.list_physical_devices("GPU")],
                "tensorflow": tf.__version__, "keras": tf.keras.__version__,
                "numpy": __import__("numpy").__version__, "python": sys.version.split()[0],
                "platform": __import__("platform").platform(),
            }
            own.inputs_hash_only.parent.mkdir(parents=True, exist_ok=True)
            own.inputs_hash_only.write_text(json.dumps(out, indent=2), encoding="utf-8")
            print(json.dumps(out, indent=2), flush=True)
            raise SystemExit(0)

        tf.keras.Model.fit = fake_fit

    # Koşunun kimliği: mimari, parametre sayısı, ortam. run_info.json'u train_10fold_v2 yazar;
    # bu dosya onun bilmediklerini (mimari, imaj, ana makinedeki commit) ekler.
    out_dir = Path(rest[rest.index("--out") + 1]) if "--out" in rest else base.OUT_DIR
    if not own.inputs_hash_only:
        import server_models
        gpus = tf.config.list_physical_devices("GPU")
        details = [tf.config.experimental.get_device_details(g) for g in gpus]
        info = {
            "arch": own.arch, "description": server_models.describe(own.arch),
            "builder": "train.build_model (değiştirilmedi)" if own.arch == "telefon" else "server_models.get_builder",
            "command": " ".join(sys.argv), "started": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tf_gpus": [g.name for g in gpus], "gpu_details": [{k: str(v) for k, v in d.items()} for d in details],
            "cuda_build": {k: str(v) for k, v in tf.sysconfig.get_build_info().items()
                           if k in ("cuda_version", "cudnn_version", "is_cuda_build")},
            "env": {k: os.environ.get(k) for k in ("HOST_GIT_COMMIT", "HOST_GIT_DIRTY", "IMAGE_REF",
                                                    "TF_FORCE_GPU_ALLOW_GROWTH", "TF_DETERMINISTIC_OPS")},
        }
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / "mimari.json"
        prev = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        p.write_text(json.dumps(prev + [info], indent=2, ensure_ascii=False), encoding="utf-8")
        tf.keras.backend.clear_session()

    sys.argv = [sys.argv[0]] + rest
    base.main()


if __name__ == "__main__":
    main()
