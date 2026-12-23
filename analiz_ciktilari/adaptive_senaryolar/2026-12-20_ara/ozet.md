# Uyarlanabilir mod: senaryo karşılaştırması (7.3)

Gecikme: pencerenin işlenme süresi. Sonuç yaşı: kuyrukta bekleme + işlenme süresi. Geç: sonuç yaşı 1 sn'den büyük. İstatistikler çıkarım yapılan pencereler üzerinden.

## İyi ağ

| Kol | Kaynak | Süre (dk) | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | Cloud payı | Başarısız istek | Yol değişimi | Doğruluk (kayıt) |
|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | 7,6 | 1532 | 33 / 44 | 35 / 46 / 68 | %0,0 | %0 | 0 | 0 | %40 [%31–%50] |
| Cloud | kotulesen_ag | 1,5 | 314 | 53 / 68 | 55 / 70 / 297 | %0,0 | %100 | 0 | 0 | – |
| Adaptive | kotulesen_ag | 1,5 | 315 | 55 / 72 | 57 / 74 / 221 | %0,0 | %100 | 0 | 0 | – |
| Adaptive, ASYNC kapalı | kotulesen_ag | 1,5 | 316 | 53 / 108 | 54 / 111 / 276 | %0,0 | %100 | 0 | 0 | – |

| Kol | Karşı | Sonuç yaşı %95 farkı (ms) | %95 GA | Yaş | Doğruluk farkı (puan) | %95 GA | Doğruluk |
|---|---|---|---|---|---|---|---|
| Adaptive | Edge | 29 | 24 … 41 | geride | – | – | – |
| Adaptive | Cloud | 4 | −3 … 19 | ayırt edilemiyor | – | – | – |
| Adaptive | Adaptive, ASYNC kapalı | −37 | −45 … −21 | önde | – | – | – |
| Adaptive, ASYNC kapalı | Edge | 66 | 59 … 73 | geride | – | – | – |
| Adaptive, ASYNC kapalı | Cloud | 41 | 32 … 50 | geride | – | – | – |

**Karar (ölçümden önce yazılan tanımla):** Adaptive kazanmıyor: Edge karşısında sonuç yaşında geride. Doğruluk bu senaryoda ayrı ölçülmedi; karar yalnızca sonuç yaşına dayanıyor.

## Kötüleşen ağ

| Kol | Kaynak | Süre (dk) | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | Cloud payı | Başarısız istek | Yol değişimi | Doğruluk (kayıt) |
|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | 7,6 | 1532 | 33 / 44 | 35 / 46 / 68 | %0,0 | %0 | 0 | 0 | %40 [%31–%50] |
| Cloud | kotulesen_ag | 7,5 | 1499 | 153 / 422 | 218 / 9324 / 12592 | %28,8 | %100 | 0 | 0 | %55 [%45–%64] |
| Adaptive | kotulesen_ag | 7,5 | 1498 | 50 / 203 | 53 / 210 / 615 | %0,0 | %56 | 0 | 22 | %50 [%40–%60] |
| Adaptive, ASYNC kapalı | kotulesen_ag | 7,5 | 1519 | 51 / 294 | 54 / 412 / 739 | %0,0 | %56 | 0 | 30 | %51 [%41–%61] |

| Kol | Karşı | Sonuç yaşı %95 farkı (ms) | %95 GA | Yaş | Doğruluk farkı (puan) | %95 GA | Doğruluk |
|---|---|---|---|---|---|---|---|
| Adaptive | Edge | 164 | 132 … 201 | geride | 10 | 3 … 18 | önde |
| Adaptive | Cloud | −9114 | −10021 … −8249 | önde | −5 | −12 … 2 | ayırt edilemiyor |
| Adaptive | Adaptive, ASYNC kapalı | −202 | −238 … −150 | önde | −1 | −7 … 6 | ayırt edilemiyor |
| Adaptive, ASYNC kapalı | Edge | 366 | 335 … 384 | geride | 11 | 3 … 19 | önde |
| Adaptive, ASYNC kapalı | Cloud | −8912 | −9844 … −8062 | önde | −4 | −10 … 2 | ayırt edilemiyor |

**Karar (ölçümden önce yazılan tanımla):** Adaptive kazanmıyor: Edge karşısında sonuç yaşında geride.

## Bölümler

| Kol | Kayıt türü | Bölüm | Süre (sn) | Çıkarım | RTT ortanca [en az–en çok] | Gecikme ortanca / %95 | Sonuç yaşı ortanca / %95 / en çok | Geç | Cloud payı | Başarısız | Yol değişimi | Karar süresi ortanca / en çok (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | iyi | 455 | 1532 | – | 33 / 44 | 35 / 46 / 68 | %0,0 | %0 | 0 | 0 | – |
| Cloud | kotulesen_ag | iyi | 90 | 314 | – | 53 / 68 | 55 / 70 / 297 | %0,0 | %100 | 0 | 0 | – |
| Cloud | kotulesen_ag | 50 | 45 | 137 | – | 112 / 129 | 114 / 132 / 146 | %0,0 | %100 | 0 | 0 | – |
| Cloud | kotulesen_ag | 100 | 45 | 158 | – | 163 / 186 | 165 / 199 / 326 | %0,0 | %100 | 0 | 0 | – |
| Cloud | kotulesen_ag | 125+40 | 90 | 285 | – | 229 / 270 | 258 / 429 / 649 | %0,0 | %100 | 0 | 0 | – |
| Cloud | kotulesen_ag | 200 | 45 | 128 | – | 295 / 381 | 891 / 1501 / 1713 | %41,4 | %100 | 0 | 0 | – |
| Cloud | kotulesen_ag | 300 | 90 | 207 | – | 415 / 503 | 6208 / 11030 / 12592 | %100,0 | %100 | 0 | 0 | – |
| Cloud | kotulesen_ag | toparlanma | 45 | 270 | – | 85 / 99 | 3028 / 10344 / 11926 | %63,3 | %100 | 0 | 0 | – |
| Adaptive | kotulesen_ag | iyi | 90 | 315 | 8 [5–18] | 55 / 72 | 57 / 74 / 221 | %0,0 | %100 | 0 | 0 | 0,04 / 0 |
| Adaptive | kotulesen_ag | 50 | 45 | 140 | 65 [5–75] | 117 / 146 | 119 / 149 / 309 | %0,0 | %100 | 0 | 0 | 0,04 / 0 |
| Adaptive | kotulesen_ag | 100 | 45 | 160 | 115 [43–140] | 162 / 184 | 164 / 187 / 207 | %0,0 | %100 | 0 | 0 | 0,04 / 0 |
| Adaptive | kotulesen_ag | 125+40 | 90 | 278 | 161 [88–198] | 34 / 250 | 36 / 266 / 341 | %0,0 | %28 | 0 | 17 | 0,03 / 0 |
| Adaptive | kotulesen_ag | 200 | 45 | 142 | 210 [143–318] | 33 / 262 | 35 / 416 / 615 | %0,0 | %6 | 0 | 2 | 0,03 / 0 |
| Adaptive | kotulesen_ag | 300 | 90 | 310 | 327 [210–446] | 33 / 42 | 35 / 44 / 56 | %0,0 | %0 | 0 | 0 | 0,03 / 0 |
| Adaptive | kotulesen_ag | toparlanma | 45 | 153 | 9 [5–391] | 55 / 74 | 57 / 76 / 96 | %0,0 | %94 | 0 | 3 | 0,04 / 0 |
| Adaptive, ASYNC kapalı | kotulesen_ag | iyi | 90 | 316 | 7 [4–16] | 53 / 108 | 54 / 111 / 276 | %0,0 | %100 | 0 | 0 | 0,04 / 19 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 50 | 45 | 143 | 64 [5–83] | 114 / 235 | 119 / 237 / 257 | %0,0 | %100 | 0 | 0 | 0,04 / 88 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 100 | 45 | 158 | 112 [56–156] | 169 / 323 | 180 / 334 / 379 | %0,0 | %96 | 0 | 2 | 0,04 / 165 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 125+40 | 90 | 291 | 153 [109–187] | 37 / 358 | 46 / 567 / 739 | %0,0 | %36 | 0 | 24 | 0,04 / 226 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 200 | 45 | 144 | 212 [159–319] | 33 / 267 | 35 / 268 / 372 | %0,0 | %0 | 0 | 1 | 0,03 / 325 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 300 | 90 | 312 | 335 [200–495] | 33 / 396 | 35 / 398 / 537 | %0,0 | %0 | 0 | 0 | 0,03 / 497 |
| Adaptive, ASYNC kapalı | kotulesen_ag | toparlanma | 45 | 155 | 6 [4–443] | 52 / 111 | 54 / 113 / 154 | %0,0 | %92 | 0 | 3 | 0,04 / 39 |

## Yol değişiminin gecikmesi (adaptive)

| Kol | Kayıt türü | Bölüm | Geçiş | Sayı | Ortanca (sn) | En çok (sn) |
|---|---|---|---|---|---|---|
| Adaptive | kotulesen_ag | 0 | edge → cloud_raw | 3 | 0,4 | 2,4 |
| Adaptive | kotulesen_ag | 125+40 | cloud_raw → edge | 3 | 1,8 | 3,5 |
| Adaptive | kotulesen_ag | 200 | cloud_raw → edge | 2 | 1,6 | 1,7 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 0 | edge → cloud_raw | 3 | 1,5 | 1,5 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 125+40 | cloud_raw → edge | 3 | 2,0 | 2,0 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 200 | cloud_raw → edge | 1 | 4,8 | 4,8 |

## Kayıtlar

| Kol | Tür | Klasör | Kat | Pencere | Kayıp | Profil tam | Çalma tam | Ekran sorunu (satır) | Başarısız istek | En uzun kuyruk (ms) | Sıcaklık (°C) | İlk bölüm geç yazıldı (sn) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | `olcum_loglari/2026-12-20_adaptive_senaryolar/edge_1797762276014` | 10 | 1900 | 0 | None | True | 0 | 0 | 8 | 32 → 33 | 0,0 |
| Cloud | kotulesen_ag | `olcum_loglari/2026-12-20_adaptive_senaryolar/cloud_1797762835472` | 10 | 1902 | 0 | True | True | 0 | 0 | 12390 | 32 → 33 | 5,1 |
| Adaptive | kotulesen_ag | `olcum_loglari/2026-12-20_adaptive_senaryolar/adaptive_1797763388832` | 10 | 1928 | 0 | True | True | 0 | 0 | 399 | 33 → 34 | 0,0 |
| Adaptive, ASYNC kapalı | kotulesen_ag | `olcum_loglari/2026-12-20_adaptive_senaryolar/adaptive_1797763956823` | 10 | 1903 | 0 | True | True | 0 | 0 | 484 | 33 → 34 | 0,0 |

Şekiller: `fig_kotulesen_ag.png`, `fig_kotulesen_ag.pdf`
