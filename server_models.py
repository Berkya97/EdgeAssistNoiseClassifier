"""
Sunucu modeli için aday mimariler (YAPILACAKLAR 4. bölüm, seçenek A).

Hepsi telefon modelinin (train.build_model) genişletilmiş / derinleştirilmiş halleridir:
aynı girdi (64x30x1 Mel, dB, min-max), aynı katman türleri (3x3 Conv2D + BatchNorm + ReLU,
2x2 MaxPool, aynı residual blok, GlobalAveragePooling, Dense + Dropout(0.5), softmax).
Değişen yalnızca kanal sayıları ve blok sayısıdır.

    telefon        : 32 -> 64 -> [128 residual]                         ->  Dense 256   (286 090 parametre)
    A_genis        : 64 -> 128 -> [256 residual]                        ->  Dense 512   (tüm kanallar 2 katı)
    B_derin        : 32 -> 64 -> [128][128] -> havuz -> [256][256]      ->  Dense 256   (5 yerine 12 konvolüsyon)
    C_genis_derin  : 64 -> 128 -> [256][256] -> havuz -> [512][512]     ->  Dense 512   (B'nin tüm kanalları 2 katı)

"telefon" girdisi yalnızca parametre sayısını ve katman dizisini train.build_model ile
karşılaştırmak içindir; eğitimde telefon mimarisi için her zaman train.build_model kullanılır.
"""

import tensorflow as tf

L = tf.keras.layers


def _conv_bn_relu(x, channels: int):
    x = L.Conv2D(channels, kernel_size=(3, 3), padding="same")(x)
    x = L.BatchNormalization()(x)
    return L.Activation("relu")(x)


def _residual_block(x, channels: int):
    """train.build_model'deki residual blok: kanal sayısı değişiyorsa 1x1 projeksiyon + BatchNorm."""
    if x.shape[-1] != channels:
        shortcut = L.Conv2D(channels, kernel_size=(1, 1), padding="same")(x)
        shortcut = L.BatchNormalization()(shortcut)
    else:
        shortcut = x
    y = L.Conv2D(channels, kernel_size=(3, 3), padding="same")(x)
    y = L.BatchNormalization()(y)
    y = L.Activation("relu")(y)
    y = L.Conv2D(channels, kernel_size=(3, 3), padding="same")(y)
    y = L.BatchNormalization()(y)
    y = L.Add()([y, shortcut])
    return L.Activation("relu")(y)


def _build(input_shape, num_classes: int, width: int, deep: bool) -> tf.keras.Model:
    """width: kanal çarpanı (1 = telefon). deep: 128'lik aşamaya ikinci blok + iki bloklu 256'lık aşama."""
    c1, c2, c3, c4, dense = 32 * width, 64 * width, 128 * width, 256 * width, 256 * width
    inputs = L.Input(shape=input_shape)
    x = L.MaxPooling2D(pool_size=(2, 2))(_conv_bn_relu(inputs, c1))
    x = L.MaxPooling2D(pool_size=(2, 2))(_conv_bn_relu(x, c2))
    x = _residual_block(x, c3)
    if deep:
        x = _residual_block(x, c3)
        x = L.MaxPooling2D(pool_size=(2, 2))(x)
        x = _residual_block(x, c4)
        x = _residual_block(x, c4)
    x = L.GlobalAveragePooling2D()(x)
    x = L.Dense(dense, activation="relu")(x)
    x = L.Dropout(0.5)(x)
    outputs = L.Dense(num_classes, activation="softmax")(x)
    return tf.keras.Model(inputs=inputs, outputs=outputs)


ARCHS = {
    "telefon": dict(width=1, deep=False),
    "A_genis": dict(width=2, deep=False),
    "B_derin": dict(width=1, deep=True),
    "C_genis_derin": dict(width=2, deep=True),
}


def get_builder(name: str):
    """train.build_model ile aynı imzada (input_shape, num_classes) bir kurucu döndürür."""
    cfg = ARCHS[name]

    def build_model(input_shape: tuple, num_classes: int) -> tf.keras.Model:
        return _build(input_shape, num_classes, **cfg)

    build_model.arch_name = name
    return build_model


def describe(name: str, input_shape=(64, 30, 1), num_classes: int = 10) -> dict:
    """Parametre sayısı, konvolüsyon sayısı ve pencere başına çarpma-toplama sayısı."""
    m = get_builder(name)(input_shape, num_classes)
    convs = [l for l in m.layers if isinstance(l, L.Conv2D)]
    macs = 0
    for l in m.layers:
        if isinstance(l, L.Conv2D):
            kh, kw = l.kernel_size
            oh, ow, oc = l.output.shape[1:]
            macs += kh * kw * l.input.shape[-1] * oc * oh * ow
        elif isinstance(l, L.Dense):
            macs += l.input.shape[-1] * l.units
    return {"arch": name, "config": ARCHS[name], "params": int(m.count_params()),
            "conv_layers": len(convs), "conv3x3_layers": sum(l.kernel_size == (3, 3) for l in convs),
            "mult_adds": int(macs), "layers": [[type(l).__name__, list(l.output.shape[1:])] for l in m.layers]}


if __name__ == "__main__":
    from train import build_model as phone_build

    ref = phone_build((64, 30, 1), 10)
    for name in ARCHS:
        d = describe(name)
        print(f"{name:14s} parametre {d['params']:>10,d} ({d['params'] / ref.count_params():5.1f}x)  "
              f"konvolüsyon {d['conv_layers']:2d} (3x3: {d['conv3x3_layers']:2d})  "
              f"çarpma-toplama {d['mult_adds'] / 1e6:6.1f} M")
    mine = get_builder("telefon")((64, 30, 1), 10)
    same_layers = [(type(a).__name__, tuple(a.output.shape)) for a in mine.layers] == \
                  [(type(a).__name__, tuple(a.output.shape)) for a in ref.layers]
    same_weights = [tuple(w.shape) for w in mine.weights] == [tuple(w.shape) for w in ref.weights]
    print(f"'telefon' tanımı train.build_model ile aynı katman dizisi: {same_layers}, "
          f"aynı ağırlık şekilleri: {same_weights}, parametre {mine.count_params()} = {ref.count_params()}")
