# CNN14, pencere başına RMS eşitlemeyle 10 kat (saklanan ağırlıklar, eğitim yok)

Yöntem: `on_egitimli_denemeleri_server/ON_KAYIT.md`, "Pencere başına RMS eşitleme". Doğruluklar %, ort. ± std (n − 1).

**Durma kuralı:** özgün düzeyde oylama 81.86 → 81.50; düşüş 0.36 puan (sınır 1.5). Sınır aşılmadı.

| Koşul | Tek pencere | Pencere oylaması | Pencere bazında |
|---|---|---|---|
| Telefon modeli, özgün düzey (resmi) | 68.87 ± 5.46 | 72.88 ± 5.85 | 66.43 ± 5.55 |
| Telefon modeli, −26 dB | 68.81 ± 5.56 | 72.97 ± 5.96 | 66.46 ± 5.53 |
| CNN14 eşitlemesiz, özgün düzey (resmi) | 78.71 ± 5.00 | 81.86 ± 4.80 | 77.75 ± 4.81 |
| CNN14 + RMS eşitleme, özgün düzey | 78.25 ± 3.63 | 81.50 ± 3.97 | 76.83 ± 3.72 |
| CNN14 + RMS eşitleme, −26 dB | 78.02 ± 3.70 | 81.19 ± 3.90 | 76.61 ± 3.83 |
| CNN14 eşitlemesiz, −26 dB | 60.01 ± 4.47 | 62.90 ± 4.79 | 58.84 ± 3.96 |

## Kat bazında eşli farklar (puan; %95 aralık, t dağılımı, 9 serbestlik derecesi)

| Karşılaştırma | Ölçüt | Ortalama fark | %95 aralık | İyileşen / kötüleşen kat |
|---|---|---|---|---|
| Özgün düzey: CNN14 + eşitleme − telefon | Tek pencere | +9.38 | +6.72 ; +12.04 | 10 / 0 |
| Özgün düzey: CNN14 + eşitleme − telefon | Pencere oylaması | +8.62 | +5.51 ; +11.73 | 10 / 0 |
| Özgün düzey: CNN14 + eşitleme − telefon | Pencere bazında | +10.40 | +7.84 ; +12.96 | 10 / 0 |
| −26 dB: CNN14 + eşitleme − telefon (aynı −26 dB girdi) | Tek pencere | +9.21 | +6.57 ; +11.85 | 10 / 0 |
| −26 dB: CNN14 + eşitleme − telefon (aynı −26 dB girdi) | Pencere oylaması | +8.22 | +5.13 ; +11.31 | 10 / 0 |
| −26 dB: CNN14 + eşitleme − telefon (aynı −26 dB girdi) | Pencere bazında | +10.15 | +7.70 ; +12.60 | 10 / 0 |
| −26 dB CNN14 + eşitleme − telefon, özgün düzey | Tek pencere | +9.14 | +6.57 ; +11.72 | 10 / 0 |
| −26 dB CNN14 + eşitleme − telefon, özgün düzey | Pencere oylaması | +8.31 | +5.22 ; +11.40 | 10 / 0 |
| −26 dB CNN14 + eşitleme − telefon, özgün düzey | Pencere bazında | +10.18 | +7.66 ; +12.70 | 10 / 0 |
| Özgün düzey: eşitlemeli − eşitlemesiz CNN14 | Tek pencere | -0.45 | -1.94 ; +1.04 | 3 / 7 |
| Özgün düzey: eşitlemeli − eşitlemesiz CNN14 | Pencere oylaması | -0.36 | -1.64 ; +0.92 | 3 / 7 |
| Özgün düzey: eşitlemeli − eşitlemesiz CNN14 | Pencere bazında | -0.91 | -2.23 ; +0.41 | 3 / 7 |
| Eşitlemeli CNN14: −26 dB − özgün düzey | Tek pencere | -0.24 | -0.56 ; +0.09 | 3 / 6 |
| Eşitlemeli CNN14: −26 dB − özgün düzey | Pencere oylaması | -0.31 | -0.50 ; -0.12 | 1 / 8 |
| Eşitlemeli CNN14: −26 dB − özgün düzey | Pencere bazında | -0.23 | -0.43 ; -0.02 | 2 / 8 |
| −26 dB: eşitlemeli − eşitlemesiz CNN14 | Tek pencere | +18.01 | +14.81 ; +21.20 | 10 / 0 |
| −26 dB: eşitlemeli − eşitlemesiz CNN14 | Pencere oylaması | +18.29 | +14.31 ; +22.26 | 10 / 0 |
| −26 dB: eşitlemeli − eşitlemesiz CNN14 | Pencere bazında | +17.77 | +14.31 ; +21.22 | 10 / 0 |
| Telefon modeli: −26 dB − özgün düzey | Tek pencere | -0.06 | -0.46 ; +0.33 | 2 / 6 |
| Telefon modeli: −26 dB − özgün düzey | Pencere oylaması | +0.09 | -0.22 ; +0.40 | 4 / 4 |
| Telefon modeli: −26 dB − özgün düzey | Pencere bazında | +0.03 | -0.39 ; +0.46 | 4 / 5 |

## Kat bazında: pencere oylaması

| Kat | Hedef RMS | Telefon modeli, özgün düzey (resmi) | Telefon modeli, −26 dB | CNN14 eşitlemesiz, özgün düzey (resmi) | CNN14 + RMS eşitleme, özgün düzey | CNN14 + RMS eşitleme, −26 dB | CNN14 eşitlemesiz, −26 dB |
|---|---|---|---|---|---|---|---|
| 1 | 0.0524 | 75.14 | 75.72 | 80.53 | 79.50 | 79.27 | 57.04 |
| 2 | 0.0532 | 66.89 | 66.78 | 75.90 | 76.46 | 76.24 | 62.73 |
| 3 | 0.0540 | 65.08 | 64.97 | 73.30 | 74.81 | 74.59 | 58.70 |
| 4 | 0.0548 | 70.30 | 69.80 | 84.04 | 83.54 | 83.03 | 56.06 |
| 5 | 0.0531 | 80.56 | 80.77 | 87.29 | 86.32 | 86.32 | 61.43 |
| 6 | 0.0501 | 75.21 | 76.18 | 87.12 | 86.51 | 85.78 | 62.94 |
| 7 | 0.0526 | 75.18 | 75.18 | 82.34 | 81.50 | 81.62 | 63.84 |
| 8 | 0.0516 | 64.64 | 64.89 | 78.54 | 81.76 | 81.51 | 69.23 |
| 9 | 0.0538 | 75.49 | 75.12 | 82.97 | 79.66 | 79.17 | 67.77 |
| 10 | 0.0513 | 80.29 | 80.29 | 86.62 | 84.95 | 84.35 | 69.30 |

## Kat bazında: tek pencere

| Kat | Hedef RMS | Telefon modeli, özgün düzey (resmi) | Telefon modeli, −26 dB | CNN14 eşitlemesiz, özgün düzey (resmi) | CNN14 + RMS eşitleme, özgün düzey | CNN14 + RMS eşitleme, −26 dB | CNN14 eşitlemesiz, −26 dB |
|---|---|---|---|---|---|---|---|
| 1 | 0.0524 | 69.07 | 68.96 | 76.86 | 76.52 | 76.40 | 54.41 |
| 2 | 0.0532 | 63.74 | 63.74 | 71.96 | 73.65 | 72.86 | 57.55 |
| 3 | 0.0540 | 62.05 | 61.51 | 70.59 | 72.54 | 72.11 | 55.89 |
| 4 | 0.0548 | 63.43 | 63.03 | 80.00 | 78.99 | 79.29 | 54.34 |
| 5 | 0.0531 | 76.07 | 75.64 | 83.65 | 83.23 | 83.23 | 59.83 |
| 6 | 0.0501 | 70.84 | 72.05 | 84.57 | 82.38 | 81.29 | 60.51 |
| 7 | 0.0526 | 71.00 | 71.00 | 78.28 | 77.92 | 78.04 | 61.46 |
| 8 | 0.0516 | 63.40 | 63.15 | 75.56 | 78.04 | 77.54 | 63.77 |
| 9 | 0.0538 | 72.18 | 72.67 | 81.00 | 76.84 | 77.08 | 65.56 |
| 10 | 0.0513 | 76.94 | 76.34 | 84.59 | 82.44 | 82.32 | 66.79 |

## Sınıf bazında duyarlılık: pencere oylaması (10 katın 8732 kaydı havuzlanmış)

| Sınıf | Kayıt | Telefon modeli, özgün düzey (resmi) | Telefon modeli, −26 dB | CNN14 eşitlemesiz, özgün düzey (resmi) | CNN14 + RMS eşitleme, özgün düzey | CNN14 + RMS eşitleme, −26 dB | CNN14 eşitlemesiz, −26 dB |
|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 39.00 | 39.90 | 52.30 | 51.40 | 50.50 | 36.50 |
| car_horn | 429 | 81.12 | 81.59 | 84.38 | 86.71 | 85.78 | 71.56 |
| children_playing | 1000 | 88.30 | 88.20 | 92.30 | 91.00 | 90.30 | 86.40 |
| dog_bark | 1000 | 88.10 | 88.00 | 93.40 | 91.90 | 92.10 | 96.00 |
| drilling | 1000 | 77.10 | 77.20 | 79.90 | 80.20 | 80.10 | 52.80 |
| engine_idling | 1000 | 55.40 | 55.00 | 79.80 | 75.80 | 75.70 | 42.20 |
| gun_shot | 374 | 93.58 | 94.39 | 94.65 | 93.85 | 94.39 | 79.14 |
| jackhammer | 1000 | 56.00 | 56.00 | 71.40 | 74.10 | 74.10 | 23.10 |
| siren | 929 | 80.09 | 80.19 | 89.13 | 89.02 | 88.27 | 91.28 |
| street_music | 1000 | 87.90 | 87.60 | 91.10 | 92.10 | 91.90 | 65.10 |

## Sınıf bazında F1: pencere oylaması (10 katın 8732 kaydı havuzlanmış)

| Sınıf | Kayıt | Telefon modeli, özgün düzey (resmi) | Telefon modeli, −26 dB | CNN14 eşitlemesiz, özgün düzey (resmi) | CNN14 + RMS eşitleme, özgün düzey | CNN14 + RMS eşitleme, −26 dB | CNN14 eşitlemesiz, −26 dB |
|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 49.43 | 50.03 | 60.85 | 60.61 | 59.48 | 44.40 |
| car_horn | 429 | 89.12 | 89.40 | 88.94 | 90.07 | 89.54 | 82.75 |
| children_playing | 1000 | 78.91 | 79.07 | 88.79 | 88.61 | 88.18 | 73.22 |
| dog_bark | 1000 | 82.53 | 82.36 | 86.16 | 86.74 | 86.68 | 54.30 |
| drilling | 1000 | 67.34 | 67.48 | 78.41 | 79.37 | 79.31 | 65.63 |
| engine_idling | 1000 | 61.76 | 61.73 | 80.20 | 77.03 | 76.93 | 54.49 |
| gun_shot | 374 | 96.02 | 96.45 | 96.99 | 96.30 | 96.58 | 77.59 |
| jackhammer | 1000 | 59.93 | 59.80 | 73.38 | 72.58 | 72.58 | 36.67 |
| siren | 929 | 81.76 | 81.73 | 88.60 | 88.40 | 87.94 | 75.21 |
| street_music | 1000 | 78.83 | 78.92 | 86.31 | 86.16 | 85.69 | 74.57 |

## Sınıf bazında duyarlılık: tek pencere (10 katın 8732 kaydı havuzlanmış)

| Sınıf | Kayıt | Telefon modeli, özgün düzey (resmi) | Telefon modeli, −26 dB | CNN14 eşitlemesiz, özgün düzey (resmi) | CNN14 + RMS eşitleme, özgün düzey | CNN14 + RMS eşitleme, −26 dB | CNN14 eşitlemesiz, −26 dB |
|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 37.40 | 38.20 | 49.20 | 48.80 | 47.40 | 35.00 |
| car_horn | 429 | 78.32 | 78.79 | 82.28 | 85.08 | 84.62 | 69.23 |
| children_playing | 1000 | 78.90 | 78.60 | 85.60 | 83.50 | 83.10 | 79.60 |
| dog_bark | 1000 | 82.70 | 82.60 | 91.30 | 88.30 | 88.40 | 93.60 |
| drilling | 1000 | 73.40 | 73.20 | 76.90 | 76.80 | 76.90 | 51.40 |
| engine_idling | 1000 | 53.60 | 53.50 | 76.60 | 74.50 | 74.70 | 40.90 |
| gun_shot | 374 | 90.91 | 90.91 | 93.58 | 92.51 | 92.78 | 77.27 |
| jackhammer | 1000 | 53.60 | 53.50 | 69.70 | 72.00 | 71.90 | 21.70 |
| siren | 929 | 76.64 | 76.00 | 85.47 | 85.68 | 85.04 | 87.84 |
| street_music | 1000 | 82.10 | 81.80 | 87.80 | 88.50 | 88.70 | 59.80 |

## Sınıf bazında F1: tek pencere (10 katın 8732 kaydı havuzlanmış)

| Sınıf | Kayıt | Telefon modeli, özgün düzey (resmi) | Telefon modeli, −26 dB | CNN14 eşitlemesiz, özgün düzey (resmi) | CNN14 + RMS eşitleme, özgün düzey | CNN14 + RMS eşitleme, −26 dB | CNN14 eşitlemesiz, −26 dB |
|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 46.72 | 47.45 | 56.75 | 56.98 | 55.44 | 41.87 |
| car_horn | 429 | 86.15 | 86.45 | 87.05 | 89.35 | 89.30 | 80.71 |
| children_playing | 1000 | 71.50 | 71.13 | 82.03 | 81.58 | 81.23 | 68.21 |
| dog_bark | 1000 | 76.50 | 76.06 | 83.84 | 83.18 | 82.73 | 52.84 |
| drilling | 1000 | 65.71 | 65.53 | 75.32 | 76.27 | 76.52 | 64.37 |
| engine_idling | 1000 | 59.36 | 59.38 | 77.02 | 74.72 | 75.00 | 52.64 |
| gun_shot | 374 | 93.92 | 93.54 | 95.50 | 95.58 | 95.59 | 74.97 |
| jackhammer | 1000 | 57.26 | 57.07 | 71.71 | 71.32 | 71.44 | 34.42 |
| siren | 929 | 77.86 | 77.50 | 85.75 | 85.50 | 85.27 | 71.55 |
| street_music | 1000 | 73.01 | 73.36 | 83.86 | 82.29 | 81.98 | 69.74 |

RMS alt sınırının (0,0003) altında kalan pencere: özgün düzeyde 95, −26 dB'de 2804 / 55141. Uygulamada bu pencereler sessizlik kapısında elenir; burada tabloya dahildir.
