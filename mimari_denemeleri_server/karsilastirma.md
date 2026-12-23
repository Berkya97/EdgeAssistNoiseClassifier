# Sunucu modeli adayları: doğrulama karşılaştırması

Yalnızca doğrulama verisi (Fold 10 ayrımının eğitim katlarından, kaynak kayıt bazlı): 5242 pencere, 861 kayıt, 143 kaynak kayıt. Hiçbir test katı yüklenmedi.
Tarif hepsinde aynı (sabit 30 epoch, 5 epoch ısınma, kosinüsle sıfıra, son epoch'un ağırlıkları, tohum 52).

| Koşu | Parametre | Pencere | Kayıt (oylama) | Kayıtta fark (telefon CPU) | %95 aralık | Eğitim doğr. | Epoch (sn) |
|---|---|---|---|---|---|---|---|
| Telefon (CPU, referans) | 286 090 | 69.21 | 76.66 | - | - | 97.7 | 55 |
| Telefon (GPU) | 286 090 | 69.42 | 75.38 | -1.28 | [-10.45, +7.90] | 97.7 | 32 |
| A: geniş | 1 133 322 | 68.33 | 74.45 | -2.21 | [-5.24, +0.77] | 98.8 | 91 |
| B: derin | 2 718 602 | 61.96 | 68.52 | -8.13 | [-16.91, -0.75] | 98.6 | 104 |
| C: geniş ve derin | 10 848 010 | 62.08 | 67.83 | -8.83 | [-17.78, -0.88] | 98.6 | 152 |

Ölçüt (sonuçlardan önce sabitlendi): kayıt bazında fark en az 3.0 puan ve %95 aralık sıfırı dışlıyor.
Kurala göre seçim: yok (ölçütü geçen aday yok)
