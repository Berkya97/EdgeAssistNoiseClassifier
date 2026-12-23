# Eski ve yeni eğitim protokolünün karşılaştırması

Ortak tamamlanan katlar: 10 (1/10). Eski: her kayıttan orta pencere + bir çoğaltılmış kopya (`results_10fold/`). Yeni: tüm pencereler + birer kopya, kaynak kayıt bazında doğrulama (`results_10fold_v2/`). Değerler Keras (float) modelinin test doğruluğudur, %.

## Kat bazında

| Test katı | Tek pencere: eski | yeni | fark | Oylama: eski | yeni | fark | Pencere bazında (yeni) | Epoch: eski | yeni (en iyi) | Süre dk: eski | yeni |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | 69.77 | 72.40 | +2.63 | 74.07 | 77.18 | +3.11 | 68.80 | 56 | 33 (18) | 10.0 | 38.8 |

## Telefondaki mevcut model ile (Fold 10, TFLite)

İkisi de quantize edilmiş TFLite modelidir ve telefondaki gibi pencere pencere çalıştırılmıştır.

| Model | Tek pencere | Oylama | Pencere bazında |
|---|---|---|---|
| Telefondaki mevcut `model.tflite` | 76.22 | 82.80 | 74.14 |
| Yeni (v2, Fold 10) | 72.04 | 76.94 | 68.76 |

## Sınıf bazında: Tek pencere

Katlar üzerinden ortalama (1 kat). Duyarlılık = o sınıfın doğru bulunan oranı.

| Sınıf | Duyarlılık: eski | yeni | fark | F1: eski | yeni | fark | Kat başına kayıt |
|---|---|---|---|---|---|---|---|
| air_conditioner | 71.00 | 42.00 | -29.00 | 75.94 | 58.33 | -17.61 | 100 |
| car_horn | 36.36 | 66.67 | +30.31 | 53.33 | 80.00 | +26.67 | 33 |
| children_playing | 73.00 | 65.00 | -8.00 | 55.94 | 64.04 | +8.10 | 100 |
| dog_bark | 70.00 | 79.00 | +9.00 | 72.92 | 68.10 | -4.82 | 100 |
| drilling | 75.00 | 78.00 | +3.00 | 74.63 | 71.56 | -3.07 | 100 |
| engine_idling | 59.14 | 80.65 | +21.51 | 64.71 | 80.21 | +15.50 | 93 |
| gun_shot | 100.00 | 96.88 | -3.12 | 94.12 | 74.70 | -19.42 | 32 |
| jackhammer | 97.92 | 94.79 | -3.13 | 81.74 | 81.98 | +0.24 | 96 |
| siren | 31.33 | 51.81 | +20.48 | 43.33 | 65.15 | +21.82 | 83 |
| street_music | 76.00 | 80.00 | +4.00 | 76.00 | 80.81 | +4.81 | 100 |

## Sınıf bazında: Pencere oylaması

Katlar üzerinden ortalama (1 kat). Duyarlılık = o sınıfın doğru bulunan oranı.

| Sınıf | Duyarlılık: eski | yeni | fark | F1: eski | yeni | fark | Kat başına kayıt |
|---|---|---|---|---|---|---|---|
| air_conditioner | 75.00 | 48.00 | -27.00 | 81.08 | 63.58 | -17.50 | 100 |
| car_horn | 36.36 | 72.73 | +36.37 | 53.33 | 84.21 | +30.88 | 33 |
| children_playing | 90.00 | 75.00 | -15.00 | 62.28 | 72.46 | +10.18 | 100 |
| dog_bark | 71.00 | 79.00 | +8.00 | 75.53 | 71.49 | -4.04 | 100 |
| drilling | 77.00 | 87.00 | +10.00 | 81.91 | 80.56 | -1.35 | 100 |
| engine_idling | 69.89 | 84.95 | +15.06 | 76.02 | 84.04 | +8.02 | 93 |
| gun_shot | 100.00 | 96.88 | -3.12 | 96.97 | 75.61 | -21.36 | 32 |
| jackhammer | 96.88 | 95.83 | -1.05 | 82.67 | 83.64 | +0.97 | 96 |
| siren | 33.73 | 51.81 | +18.08 | 46.67 | 67.19 | +20.52 | 83 |
| street_music | 77.00 | 88.00 | +11.00 | 78.17 | 86.27 | +8.10 | 100 |
