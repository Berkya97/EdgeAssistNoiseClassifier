# Sunucu modeli (PANNs CNN14, ince ayar): resmi 10 kat ve telefon modeliyle karşılaştırma

Katlar: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10. Telefon modeli: `results_10fold_v2/` (Keras, float; sabit 30 epoch tarifi). Sunucu modeli: `results_10fold_server/` (AudioSet ile ön eğitimli CNN14, 10 epoch ince ayar; quantize edilmedi). İki koşuda test kayıtları, etiketler ve pencere düzeni birebir aynı; değerler olasılık dosyalarından yeniden hesaplandı ve kat sonuç dosyalarıyla tutuyor. Doğruluklar %.

## Modeller

| Model | Parametre | Dosya boyutu | Tek pencere (ort. ± std) | Oylama (ort. ± std) | Oylamada eşli fark | %95 aralık | İşlemci, pencere başına (1 / 4 iş parçacığı, medyan ms) |
|---|---|---|---|---|---|---|---|
| Telefon modeli (Mel girdisi, TFLite) | 286,090 | 0.30 MB (quantize TFLite) | 68.87 ± 5.46 | 72.88 ± 5.85 | - | - | 0.24 / 0.11 |
| CNN14 ince ayar (ham ses, PyTorch) | 79,973,898 | 320 MB (float32 ağırlıklar) | 78.71 ± 5.00 | 81.86 ± 4.80 | +8.98 | +6.77 ; +11.20 | 57.55 / 23.57 |

Telefon satırındaki doğruluklar Keras (float) modelindendir; süre, telefon modelinde hazır Mel girdisinden, CNN14'te 1 sn'lik ham pencereden (ön işleme dahil) olasılığa kadardır. Süre dosyası: `results_10fold_server\cikarim_suresi_tekrar2.json` (2026-12-16 08:18:57; 13th Gen Intel(R) Core(TM) i9-13900HX).
YAMNet (gövde donuk) doğrulama elemesini geçemediği için 10 kat koşulmadı (ON_KAYIT.md kuralı).

## Kat bazında

| Test katı | Kayıt | Tek pencere: telefon | CNN14 | fark | Oylama: telefon | CNN14 | fark | Pencere bazında: telefon | CNN14 | CNN14 süre (dk) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 873 | 69.07 | 76.86 | +7.79 | 75.14 | 80.53 | +5.38 | 67.20 | 75.52 | 39.9 |
| 2 | 888 | 63.74 | 71.96 | +8.22 | 66.89 | 75.90 | +9.01 | 61.39 | 72.88 | 39.5 |
| 3 | 925 | 62.05 | 70.59 | +8.54 | 65.08 | 73.30 | +8.22 | 58.88 | 68.79 | 39.1 |
| 4 | 990 | 63.43 | 80.00 | +16.57 | 70.30 | 84.04 | +13.74 | 64.35 | 79.33 | 38.8 |
| 5 | 936 | 76.07 | 83.65 | +7.59 | 80.56 | 87.29 | +6.73 | 74.69 | 83.61 | 39.1 |
| 6 | 823 | 70.84 | 84.57 | +13.73 | 75.21 | 87.12 | +11.91 | 67.17 | 82.10 | 39.7 |
| 7 | 838 | 71.00 | 78.28 | +7.28 | 75.18 | 82.34 | +7.16 | 68.42 | 78.68 | 39.6 |
| 8 | 806 | 63.40 | 75.56 | +12.16 | 64.64 | 78.54 | +13.90 | 58.98 | 74.17 | 39.7 |
| 9 | 816 | 72.18 | 81.00 | +8.82 | 75.49 | 82.97 | +7.48 | 69.64 | 79.40 | 39.6 |
| 10 | 837 | 76.94 | 84.59 | +7.65 | 80.29 | 86.62 | +6.33 | 73.60 | 82.99 | 40.2 |
| **Ortalama ± std** | | 68.87 ± 5.46 | 78.71 ± 5.00 | +9.83 | 72.88 ± 5.85 | 81.86 ± 4.80 | +8.98 | 66.43 ± 5.55 | 77.75 ± 4.81 | 395 (toplam) |

## Kat bazında eşli karşılaştırma (CNN14 - telefon, puan)

Aynı test katındaki doğruluk farkı; %95 aralık 10 katın farkları üzerinden t dağılımıyla (serbestlik derecesi kat sayısı - 1). Std örneklem standart sapmasıdır.

| Ölçüt | Ortalama fark | Farkların std'si | %95 aralık | İyileşen kat | Kötüleşen kat |
|---|---|---|---|---|---|
| Tek pencere | +9.83 | 3.19 | +7.55 ; +12.12 | 10/10 | 0/10 |
| Pencere oylaması | +8.98 | 3.10 | +6.77 ; +11.20 | 10/10 | 0/10 |
| Pencere bazında | +11.31 | 2.69 | +9.39 ; +13.24 | 10/10 | 0/10 |

## Sınıf bazında: Pencere oylaması

10 katın 8732 kaydı havuzlanmış. Duyarlılık = o sınıfın kayıtlarından doğru bulunanların oranı.

| Sınıf | Kayıt | Duyarlılık: telefon | CNN14 | fark | Kesinlik: telefon | CNN14 | F1: telefon | CNN14 | fark |
|---|---|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 39.00 | 52.30 | +13.30 | 67.47 | 72.74 | 49.43 | 60.85 | +11.42 |
| car_horn | 429 | 81.12 | 84.38 | +3.26 | 98.86 | 94.03 | 89.12 | 88.94 | -0.18 |
| children_playing | 1000 | 88.30 | 92.30 | +4.00 | 71.32 | 85.54 | 78.91 | 88.79 | +9.88 |
| dog_bark | 1000 | 88.10 | 93.40 | +5.30 | 77.62 | 79.97 | 82.53 | 86.16 | +3.63 |
| drilling | 1000 | 77.10 | 79.90 | +2.80 | 59.77 | 76.97 | 67.34 | 78.41 | +11.07 |
| engine_idling | 1000 | 55.40 | 79.80 | +24.40 | 69.77 | 80.61 | 61.76 | 80.20 | +18.44 |
| gun_shot | 374 | 93.58 | 94.65 | +1.07 | 98.59 | 99.44 | 96.02 | 96.99 | +0.97 |
| jackhammer | 1000 | 56.00 | 71.40 | +15.40 | 64.44 | 75.48 | 59.93 | 73.38 | +13.45 |
| siren | 929 | 80.09 | 89.13 | +9.04 | 83.50 | 88.09 | 81.76 | 88.60 | +6.84 |
| street_music | 1000 | 87.90 | 91.10 | +3.20 | 71.46 | 82.00 | 78.83 | 86.31 | +7.48 |

## Sınıf bazında: Tek pencere

10 katın 8732 kaydı havuzlanmış. Duyarlılık = o sınıfın kayıtlarından doğru bulunanların oranı.

| Sınıf | Kayıt | Duyarlılık: telefon | CNN14 | fark | Kesinlik: telefon | CNN14 | F1: telefon | CNN14 | fark |
|---|---|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 37.40 | 49.20 | +11.80 | 62.23 | 67.03 | 46.72 | 56.75 | +10.03 |
| car_horn | 429 | 78.32 | 82.28 | +3.96 | 95.73 | 92.41 | 86.15 | 87.05 | +0.90 |
| children_playing | 1000 | 78.90 | 85.60 | +6.70 | 65.37 | 78.75 | 71.50 | 82.03 | +10.53 |
| dog_bark | 1000 | 82.70 | 91.30 | +8.60 | 71.17 | 77.50 | 76.50 | 83.84 | +7.34 |
| drilling | 1000 | 73.40 | 76.90 | +3.50 | 59.48 | 73.80 | 65.71 | 75.32 | +9.61 |
| engine_idling | 1000 | 53.60 | 76.60 | +23.00 | 66.50 | 77.45 | 59.36 | 77.02 | +17.66 |
| gun_shot | 374 | 90.91 | 93.58 | +2.67 | 97.14 | 97.49 | 93.92 | 95.50 | +1.58 |
| jackhammer | 1000 | 53.60 | 69.70 | +16.10 | 61.47 | 73.83 | 57.26 | 71.71 | +14.45 |
| siren | 929 | 76.64 | 85.47 | +8.83 | 79.11 | 86.02 | 77.86 | 85.75 | +7.89 |
| street_music | 1000 | 82.10 | 87.80 | +5.70 | 65.73 | 80.26 | 73.01 | 83.86 | +10.85 |

CNN14'ün oylamada en sık yaptığı karışıklıklar (gerçek → tahmin, kayıt sayısı; telefonda aynı hücre): air_conditioner → dog_bark: 119 (101); jackhammer → drilling: 116 (295); air_conditioner → engine_idling: 112 (131); drilling → jackhammer: 90 (90); air_conditioner → street_music: 81 (124); engine_idling → jackhammer: 75 (142).

## Kazancın kaynak kayıtlara dağılımı (pencere oylaması)

8732 kayıt 1297 kaynak kayıttan (fsID) geliyor; 5 kaynak iki ayrı kata dağılmış.

- Havuzlanmış oylama doğruluğu: telefon 72.84, CNN14 81.84, fark +9.00 puan (kaynak bazlı bootstrap %95 aralık +6.57 ; +11.53; ek bilgi, asıl karşılaştırma kat bazında eşli farktır).
- Kayıt bazında: ikisi de doğru 6008, yalnız CNN14 doğru 1138, yalnız telefon doğru 352, ikisi de yanlış 1234.
- Kaynak bazında: CNN14 269 kaynakta daha iyi, 108 kaynakta daha kötü, 920 kaynakta eşit (835 kaynakta iki model de bütün kayıtları doğru).
- Kazanılan kayıt 1042, kaybedilen 256, net +786.
- Net kazancın yarısı en çok kazandıran 17 kaynaktan, %80'i 42 kaynaktan geliyor (brüt kazancın yarısı 27, %80'i 104 kaynaktan).
- Kaynaklar eşit ağırlıklı alınırsa (kaynak başına doğruluk farkının ortalaması): +6.34 puan.

| En çok kazandıran ilk k kaynak | Bu kaynaklardaki kayıt | Kazandırdığı kayıt | Net kazançtaki payı | Bu kaynaklar çıkarılınca havuzlanmış fark (puan) |
|---|---|---|---|---|
| 1 | 45 | +44 | %5.6 | +8.54 |
| 2 | 79 | +77 | %9.8 | +8.19 |
| 5 | 238 | +166 | %21.1 | +7.30 |
| 10 | 353 | +272 | %34.6 | +6.13 |
| 20 | 665 | +441 | %56.1 | +4.28 |

| Sınıf (kaynağın çoğunluk sınıfı) | Kaynak | CNN14 daha iyi | daha kötü | eşit | Net kayıt |
|---|---|---|---|---|---|
| air_conditioner | 64 | 22 | 8 | 34 | +133 |
| car_horn | 124 | 22 | 15 | 87 | +13 |
| children_playing | 158 | 38 | 14 | 106 | +40 |
| dog_bark | 337 | 47 | 12 | 278 | +53 |
| drilling | 118 | 26 | 16 | 76 | +28 |
| engine_idling | 96 | 33 | 6 | 57 | +244 |
| gun_shot | 117 | 9 | 7 | 101 | +4 |
| jackhammer | 44 | 16 | 5 | 23 | +154 |
| siren | 74 | 21 | 11 | 42 | +85 |
| street_music | 165 | 35 | 14 | 116 | +32 |

En çok kazandıran 10 ve en çok kaybettiren 5 kaynak (tam liste `kaynak_kayit_bazinda.csv`):

| fsID | Sınıf | Kat | Kayıt | Telefon doğru | CNN14 doğru | Fark |
|---|---|---|---|---|---|---|
| 125678 | jackhammer | 8 | 45 | 0 | 44 | +44 |
| 204240 | air_conditioner | 6 | 34 | 0 | 33 | +33 |
| 171305 | jackhammer | 4 | 31 | 0 | 31 | +31 |
| 24347 | siren | 4 | 100 | 64 | 94 | +30 |
| 157868 | siren | 8 | 28 | 0 | 28 | +28 |
| 74507 | air_conditioner | 2 | 25 | 0 | 22 | +22 |
| 195451 | engine_idling | 3 | 22 | 0 | 22 | +22 |
| 209992 | engine_idling | 7 | 27 | 2 | 24 | +22 |
| 15544 | engine_idling | 10 | 20 | 0 | 20 | +20 |
| 106015 | engine_idling | 2 | 21 | 1 | 21 | +20 |
| … | | | | | | |
| 144007 | engine_idling | 4 | 34 | 33 | 24 | -9 |
| 159761 | air_conditioner | 3 | 9 | 9 | 0 | -9 |
| 34621 | drilling | 2 | 22 | 16 | 6 | -10 |
| 146714 | air_conditioner | 3 | 24 | 10 | 0 | -10 |
| 167464 | air_conditioner | 10 | 25 | 15 | 5 | -10 |

## Fold 10 modeli (sunucu adayı: Fold 1-9 eğitim, Fold 10 test)

837 kayıt, 5314 pencere. Telefondaki model, telefon koşusunun Fold 10 quantize TFLite modelidir (kökteki `model.tflite` ile özeti aynı).

| Model | Tek pencere | Oylama | Pencere bazında |
|---|---|---|---|
| CNN14 ince ayar (PyTorch, float32) | 84.59 | 86.62 | 82.99 |
| Telefondaki model (quantize TFLite) | 77.18 | 80.05 | 73.65 |
| Telefon modeli, Keras (float) | 76.94 | 80.29 | 73.60 |

Oylamada telefondaki modele göre: ikisi de doğru 641, yalnız CNN14 doğru 84, yalnız telefon doğru 29, ikisi de yanlış 83. Kaynak bazında (124 kaynak): CNN14 28 kaynakta daha iyi, 9 kaynakta daha kötü, 87 kaynakta eşit.

| Sınıf | Kayıt | Duyarlılık (oylama): telefondaki model | CNN14 | fark |
|---|---|---|---|---|
| air_conditioner | 100 | 67.00 | 70.00 | +3.00 |
| car_horn | 33 | 81.82 | 84.85 | +3.03 |
| children_playing | 100 | 91.00 | 98.00 | +7.00 |
| dog_bark | 100 | 82.00 | 86.00 | +4.00 |
| drilling | 100 | 79.00 | 82.00 | +3.00 |
| engine_idling | 93 | 59.14 | 95.70 | +36.56 |
| gun_shot | 32 | 96.88 | 100.00 | +3.12 |
| jackhammer | 96 | 96.88 | 96.88 | +0.00 |
| siren | 83 | 66.27 | 68.67 | +2.40 |
| street_music | 100 | 90.00 | 90.00 | +0.00 |

Aday ağırlık dosyası: `results_10fold_server/models/fold10/model_state.pth` (319,988,858 bayt, sha256 `2a26b228de222b96a5a27be1e63149f89b107e5febdf6cbba1fc55ce91072d37`).

## Koşu denetimleri

- Fold 10 doğrulama sonucu doğrulama denemesiyle karşılaştırıldı: birebir aynı: evet; son epoch pencere 83.38 (deneme 83.38), kayıt 86.88 (deneme 86.88); son epoch olasılıklarında en büyük fark 0.0.
- Her katta doğrulama ayrımı telefon koşusundakiyle aynı: evet.
- Test kaynak kayıtlarından eğitimde de bulunanlar (resmi katların kendi yapısı): Fold 1: 4, Fold 2: 1, Fold 3: 0, Fold 4: 2, Fold 5: 0, Fold 6: 0, Fold 7: 1, Fold 8: 1, Fold 9: 1, Fold 10: 0.
- Eğitim sırasında PyTorch uyarısı: yok.
- Toplam süre: CNN14 395 dk (ekran kartı), telefon modeli 390 dk (işlemci).
- Kod sürümü (git): 3c75c950e92562aa1ef8097558c204268a43883f.
