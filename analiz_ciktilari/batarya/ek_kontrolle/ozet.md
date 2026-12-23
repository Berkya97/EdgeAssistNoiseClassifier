# Pil tüketimi (7.5)

Pencere: çalmanın ilk 30 dakikası. Akım birimi uA, tüketim işareti negatif (loglardan (batarya düşerken baskın işaret)). Bütün cihazın tüketimi (ekran dahil).

## Modlar

| Mod | Kayıt | Ortalama akım (mA): ort. [en az–en çok] | Ortalama güç (mW): ort. [en az–en çok] | Std. sapma (mW) | Yayılım (ortalamanın %'si) | 30 dk'da enerji (mWh) | Cloud payı |
|---|---|---|---|---|---|---|---|
| Edge | 3 | 367 [351–380] | 1420 [1324–1473] | 83 | %10,5 | 710 | %0 |
| Cloud | 4 | 415 [396–433] | 1593 [1487–1675] | 95 | %11,8 | 796 | %100 |
| Adaptive | 3 | 404 [378–438] | 1563 [1497–1673] | 96 | %11,3 | 782 | %100 |

## Farklar

| Karşılaştırma | Güç farkı (mW) | Yüzde | Akım farkı (mA) | Blok içi farklar (mW) | Aralıklar örtüşüyor mu | Karar |
|---|---|---|---|---|---|---|
| Edge − Cloud | −173 | %−10,8 | −47 | [−212,4, −198,4, −162,8] | hayır | farklı |
| Edge − Adaptive | −143 | %−9,2 | −37 | [−211,2, −23,4, −195,6] | hayır | farklı |
| Cloud − Adaptive | 29 | %1,9 | 11 | [1,2, 175,0, −32,8] | evet | ayırt edilemiyor |

## Kayıtlar

| Blok | Sıra | Mod | Klasör | Geçerli | Süre (sn) | Akım (mA) | Güç (mW) | Tüketim (mAh) | Sayaç farkı (mAh) | Pil (%) | Sıcaklık baş / en çok (°C) | Gerilim baş → son (mV) | Cloud payı | Başarısız | Parlaklık | Satır / beklenen |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | Edge | `olcum_loglari/2026-12-22_batarya/edge_1797961907682` | evet | 1800 | 371 | 1462 | 185,5 | 150 | 64 → 61 | 28 / 28 | 3982 → 3913 | %0 | 0 | 35 | 7201 / 7201 |
| 1 | 2 | Cloud | `olcum_loglari/2026-12-22_batarya/cloud_1797964134998` | evet | 1800 | 433 | 1675 | 216,7 | 197 | 60 → 56 | 26 / 29 | 3892 → 3843 | %100 | 0 | 35 | 7200 / 7200 |
| 1 | 3 | Adaptive | `olcum_loglari/2026-12-22_batarya/adaptive_1797966055269` | evet | 1800 | 438 | 1673 | 219,0 | 251 | 56 → 51 | 28 / 29 | 3847 → 3790 | %100 | 0 | 35 | 7200 / 7200 |
| 2 | 1 | Cloud | `olcum_loglari/2026-12-23_batarya/cloud_1798008110813` | evet | 1800 | 417 | 1672 | 208,3 | 197 | 75 → 71 | 26 / 27 | 4044 → 3998 | %100 | 0 | 35 | 7200 / 7200 |
| 2 | 2 | Adaptive | `olcum_loglari/2026-12-23_batarya/adaptive_1798010316333` | evet | 1800 | 378 | 1497 | 188,9 | 198 | 71 → 67 | 26 / 28 | 3987 → 3950 | %100 | 0 | 35 | 7200 / 7200 |
| 2 | 3 | Edge | `olcum_loglari/2026-12-23_batarya/edge_1798014868109` | evet | 1800 | 380 | 1473 | 190,2 | 133 | 64 → 61 | 24 / 27 | 3913 → 3870 | %0 | 0 | 35 | 7200 / 7200 |
| 3 | 1 | Adaptive | `olcum_loglari/2026-12-23_batarya/adaptive_1798017292094` | evet | 1800 | 397 | 1520 | 198,4 | 199 | 60 → 56 | 25 / 27 | 3852 → 3818 | %100 | 0 | 35 | 7200 / 7200 |
| 3 | 2 | Edge | `olcum_loglari/2026-12-23_batarya/edge_1798024585991` | evet | 1800 | 351 | 1324 | 175,3 | 153 | 51 → 47 | 22 / 26 | 3805 → 3759 | %0 | 0 | 35 | 7200 / 7200 |
| 3 | 3 | Cloud | `olcum_loglari/2026-12-23_batarya/cloud_1798026850514` | evet | 1799 | 396 | 1487 | 198,2 | 199 | 46 → 42 | 25 / 27 | 3774 → 3746 | %100 | 0 | 35 | 7199 / 7199 |
| 4 | 1 | Cloud | `olcum_loglari/2026-12-23_batarya/cloud_1798029112023` | evet | 1800 | 412 | 1537 | 206,2 | 248 | 41 → 36 | 25 / 28 | 3751 → 3715 | %100 | 0 | 35 | 7200 / 7200 |

![Pil tüketimi](fig_batarya.png)
