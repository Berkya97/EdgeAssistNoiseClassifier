# Eski ve yeni eğitim protokolünün karşılaştırması

Ortak tamamlanan katlar: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (10/10). Eski: her kayıttan orta pencere + bir çoğaltılmış kopya (`results_10fold/`). Yeni: tüm pencereler + birer kopya, kaynak kayıt bazında doğrulama; sabit 30 epoch, erken durdurma yok, LR kosinüsle sıfıra iner; son epoch'un ağırlıkları (`results_10fold_v2/`). Değerler Keras (float) modelinin test doğruluğudur, %.

## Kat bazında

| Test katı | Tek pencere: eski | yeni | fark | Oylama: eski | yeni | fark | Pencere bazında (yeni) | Epoch: eski | yeni | Süre dk: eski | yeni |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 57.73 | 69.07 | +11.34 | 64.15 | 75.14 | +10.99 | 67.20 | 45 | 30 | 13.1 | 32.0 |
| 2 | 62.61 | 63.74 | +1.13 | 66.67 | 66.89 | +0.22 | 61.39 | 30 | 30 | 5.3 | 45.4 |
| 3 | 45.30 | 62.05 | +16.75 | 48.65 | 65.08 | +16.43 | 58.88 | 55 | 30 | 9.1 | 44.5 |
| 4 | 57.98 | 63.43 | +5.45 | 64.44 | 70.30 | +5.86 | 64.35 | 36 | 30 | 6.0 | 37.8 |
| 5 | 60.90 | 76.07 | +15.17 | 66.24 | 80.56 | +14.32 | 74.69 | 26 | 30 | 4.5 | 38.6 |
| 6 | 68.04 | 70.84 | +2.80 | 72.90 | 75.21 | +2.31 | 67.17 | 100 | 30 | 15.9 | 39.9 |
| 7 | 49.88 | 71.00 | +21.12 | 52.63 | 75.18 | +22.55 | 68.42 | 29 | 30 | 5.0 | 39.7 |
| 8 | 53.72 | 63.40 | +9.68 | 56.70 | 64.64 | +7.94 | 58.98 | 56 | 30 | 9.2 | 38.7 |
| 9 | 64.22 | 72.18 | +7.96 | 66.42 | 75.49 | +9.07 | 69.64 | 21 | 30 | 3.8 | 33.7 |
| 10 | 69.77 | 76.94 | +7.17 | 74.07 | 80.29 | +6.22 | 73.60 | 56 | 30 | 10.0 | 39.5 |
| **Ortalama ± std** | 59.02 ± 7.77 | 68.87 ± 5.46 | +9.86 | 63.29 ± 8.25 | 72.88 ± 5.85 | +9.59 | 66.43 ± 5.55 | | | | |

## Kat bazında eşli karşılaştırma (yeni - eski, puan)

Aynı test katında yeni ve eski doğruluk farkı; %95 aralık 10 katın farkları üzerinden t dağılımıyla (serbestlik derecesi kat sayısı - 1). Std örneklem standart sapmasıdır.

| Ölçüt | Ortalama fark | Farkların std'si | %95 aralık | İyileşen kat | Kötüleşen kat |
|---|---|---|---|---|---|
| Tek pencere | +9.86 | 6.33 | +5.33 ; +14.39 | 10/10 | 0/10 |
| Pencere oylaması | +9.59 | 6.73 | +4.77 ; +14.41 | 10/10 | 0/10 |

## Yeni model: Keras ve quantize TFLite (kat ortalaması ± std)

| Model | Tek pencere | Oylama |
|---|---|---|
| Keras (float) | 68.87 ± 5.46 | 72.88 ± 5.85 |
| TFLite (dynamic-range quantization) | 68.62 ± 5.61 | 72.79 ± 5.66 |

## Fold 10 modeli (telefon adayı: Fold 1-9 eğitim, Fold 10 test)

TFLite satırları quantize edilmiş modeldir ve telefondaki gibi pencere pencere çalıştırılmıştır.

| Model | Tek pencere | Oylama | Pencere bazında |
|---|---|---|---|
| Yeni, Keras (float) | 76.94 | 80.29 | 73.60 |
| Yeni, quantize TFLite | 77.18 | 80.05 | 73.65 |
| Telefondaki mevcut `model.tflite` (eski tarif) | 76.22 | 82.80 | 74.14 |
| Eski 10 katlı koşunun Fold 10 modeli, Keras | 69.77 | 74.07 | - |

## Sınıf bazında: Tek pencere

10 katın tamamı üzerinden. Havuzlanmış duyarlılık = o sınıfın tüm katlardaki kayıtlarından doğru bulunanların oranı. F1, kat başına hesaplanıp ortalanmıştır.

| Sınıf | Kayıt | Duyarlılık (havuzlanmış): eski | yeni | fark | F1 (kat ortalaması): eski | yeni | fark |
|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 31.30 | 37.40 | +6.10 | 32.26 | 43.67 | +11.42 |
| car_horn | 429 | 71.79 | 78.32 | +6.53 | 71.20 | 86.59 | +15.39 |
| children_playing | 1000 | 52.40 | 78.90 | +26.50 | 56.67 | 71.65 | +14.97 |
| dog_bark | 1000 | 73.10 | 82.70 | +9.60 | 71.71 | 76.62 | +4.91 |
| drilling | 1000 | 53.10 | 73.40 | +20.30 | 53.94 | 66.60 | +12.66 |
| engine_idling | 1000 | 62.10 | 53.60 | -8.50 | 55.93 | 59.54 | +3.61 |
| gun_shot | 374 | 83.42 | 90.91 | +7.49 | 71.91 | 93.20 | +21.30 |
| jackhammer | 1000 | 50.50 | 53.60 | +3.10 | 51.74 | 54.98 | +3.24 |
| siren | 929 | 65.02 | 76.64 | +11.63 | 66.23 | 77.13 | +10.90 |
| street_music | 1000 | 69.30 | 82.10 | +12.80 | 62.69 | 73.36 | +10.67 |

## Sınıf bazında: Pencere oylaması

10 katın tamamı üzerinden. Havuzlanmış duyarlılık = o sınıfın tüm katlardaki kayıtlarından doğru bulunanların oranı. F1, kat başına hesaplanıp ortalanmıştır.

| Sınıf | Kayıt | Duyarlılık (havuzlanmış): eski | yeni | fark | F1 (kat ortalaması): eski | yeni | fark |
|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 33.10 | 39.00 | +5.90 | 33.69 | 45.87 | +12.18 |
| car_horn | 429 | 72.26 | 81.12 | +8.86 | 74.08 | 89.77 | +15.69 |
| children_playing | 1000 | 62.70 | 88.30 | +25.60 | 65.45 | 79.06 | +13.62 |
| dog_bark | 1000 | 79.50 | 88.10 | +8.60 | 77.19 | 82.66 | +5.47 |
| drilling | 1000 | 54.80 | 77.10 | +22.30 | 56.48 | 68.47 | +11.99 |
| engine_idling | 1000 | 65.40 | 55.40 | -10.00 | 60.71 | 61.88 | +1.17 |
| gun_shot | 374 | 87.17 | 93.58 | +6.42 | 76.78 | 95.50 | +18.73 |
| jackhammer | 1000 | 51.80 | 56.00 | +4.20 | 52.85 | 57.50 | +4.65 |
| siren | 929 | 70.40 | 80.09 | +9.69 | 71.39 | 80.87 | +9.48 |
| street_music | 1000 | 75.70 | 87.90 | +12.20 | 66.79 | 79.16 | +12.37 |
