# Ön eğitimli sunucu modeli adayları (seçenek B): doğrulama karşılaştırması

Yalnızca doğrulama verisi (Fold 10 ayrımının eğitim katlarından, kaynak kayıt bazlı): 5242 pencere, 861 kayıt, 143 kaynak kayıt. Hiçbir test katı yüklenmedi.
Tek ayrım, aday başına tek koşu, son epoch'un ağırlıkları, tohum 52. Tarifler ON_KAYIT.md içinde.

| Model | Parametre | Epoch | Pencere | Kayıt (oylama) | Kayıtta fark (telefon) | %95 aralık | Eğitim doğr. | Eğitim (dk) |
|---|---|---|---|---|---|---|---|---|
| Telefon modeli (referans) | 286 090 | 30 | 69.21 | 76.66 | - | - | 97.7 | 28.8 |
| YAMNet (donuk) + başlık | 4 016 339 | 30 | 71.29 | 79.09 | +2.44 | [-9.10, +13.02] | 87.2 | 3.1 |
| CNN14 (ince ayar) | 79 973 898 | 10 | 83.38 | 86.88 | +10.22 | [+2.09, +19.24] | 94.4 | 45.3 |

Kural (sonuçlardan önce sabitlendi): kayıt bazında fark en az 3.0 puan olan aday 10 kata geçer; %95 aralık yalnızca bilgi.
Elemeyi geçenler: CNN14 (ince ayar)

## Sunucu işlemcisinde pencere başına çıkarım süresi (ms; medyan, parantez içinde %95)

13th Gen Intel(R) Core(TM) i9-13900HX; batch 1, 200 pencere. Kapsam: telefon modeli: Mel girdisinden olasılığa; adaylar: 1 sn'lik ham pencereden olasılığa (ön işleme dahil)

| Model | 1 iş parçacığı | 4 iş parçacığı |
|---|---|---|
| Telefon modeli (referans) | 0.3 (0.3) | 0.1 (0.1) |
| YAMNet (donuk) + başlık | 3.1 (4.3) | 3.4 (4.2) |
| CNN14 (ince ayar) | 57.7 (62.6) | 23.1 (25.7) |
