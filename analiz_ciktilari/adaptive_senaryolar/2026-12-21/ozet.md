# Uyarlanabilir mod: senaryo karşılaştırması (7.3)

Gecikme: pencerenin işlenme süresi. Sonuç yaşı: kuyrukta bekleme + işlenme süresi. Geç: sonuç yaşı 1 sn'den büyük. İstatistikler çıkarım yapılan pencereler üzerinden. İşlenmeyen ses: işleme takıldığı için mikrofondan hiç okunmayan, pencereye dönüşmeyen ses (beklenen eksi okunan pencere); istatistiklere girmez.

## İyi ağ

| Kol | Kaynak | Süre (dk) | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | İşlenmeyen ses (sn) | Cloud payı | Başarısız istek | Yol değişimi | Doğruluk (kayıt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | 7,6 | 1532 | 33 / 44 | 35 / 46 / 68 | %0,0 | 0,2 | %0 | 0 | 0 | %40 [%31–%50] |
| Cloud | kesinti+kotulesen_ag | 3,7 | 759 | 54 / 69 | 56 / 73 / 297 | %0,0 | 0,0 | %100 | 0 | 0 | – |
| Adaptive | kesinti+kotulesen_ag | 3,7 | 761 | 56 / 85 | 58 / 87 / 229 | %0,0 | 0,0 | %100 | 0 | 0 | – |
| Adaptive, ASYNC kapalı | kesinti+kotulesen_ag | 3,8 | 765 | 54 / 113 | 57 / 116 / 276 | %0,0 | 0,0 | %100 | 0 | 0 | – |

| Kol | Karşı | Sonuç yaşı %95 farkı (ms) | %95 GA | Yaş | Doğruluk farkı (puan) | %95 GA | Doğruluk |
|---|---|---|---|---|---|---|---|
| Adaptive | Edge | 42 | 28 … 59 | geride | – | – | – |
| Adaptive | Cloud | 15 | −9 … 33 | ayırt edilemiyor | – | – | – |
| Adaptive | Adaptive, ASYNC kapalı | −28 | −46 … −10 | önde | – | – | – |
| Adaptive, ASYNC kapalı | Edge | 70 | 65 … 77 | geride | – | – | – |
| Adaptive, ASYNC kapalı | Cloud | 43 | 22 … 52 | geride | – | – | – |

**Karar (ölçümden önce yazılan tanımla):** Adaptive kazanmıyor: Edge karşısında sonuç yaşında geride. Doğruluk bu senaryoda ayrı ölçülmedi; karar yalnızca sonuç yaşına dayanıyor.

## Kötüleşen ağ

| Kol | Kaynak | Süre (dk) | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | İşlenmeyen ses (sn) | Cloud payı | Başarısız istek | Yol değişimi | Doğruluk (kayıt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | 7,6 | 1532 | 33 / 44 | 35 / 46 / 68 | %0,0 | 0,2 | %0 | 0 | 0 | %40 [%31–%50] |
| Cloud | kotulesen_ag | 7,5 | 1499 | 153 / 422 | 218 / 9324 / 12592 | %28,8 | 0,0 | %100 | 0 | 0 | %55 [%45–%64] |
| Adaptive | kotulesen_ag | 7,5 | 1498 | 50 / 203 | 53 / 210 / 615 | %0,0 | 0,0 | %56 | 0 | 22 | %50 [%40–%60] |
| Adaptive, ASYNC kapalı | kotulesen_ag | 7,5 | 1519 | 51 / 294 | 54 / 412 / 739 | %0,0 | 0,0 | %56 | 0 | 30 | %51 [%41–%61] |

| Kol | Karşı | Sonuç yaşı %95 farkı (ms) | %95 GA | Yaş | Doğruluk farkı (puan) | %95 GA | Doğruluk |
|---|---|---|---|---|---|---|---|
| Adaptive | Edge | 164 | 132 … 202 | geride | 10 | 2 … 18 | önde |
| Adaptive | Cloud | −9114 | −10019 … −8259 | önde | −5 | −12 … 2 | ayırt edilemiyor |
| Adaptive | Adaptive, ASYNC kapalı | −202 | −239 … −151 | önde | −1 | −8 … 5 | ayırt edilemiyor |
| Adaptive, ASYNC kapalı | Edge | 366 | 335 … 383 | geride | 11 | 3 … 19 | önde |
| Adaptive, ASYNC kapalı | Cloud | −8912 | −9832 … −8054 | önde | −4 | −10 … 2 | ayırt edilemiyor |

**Karar (ölçümden önce yazılan tanımla):** Adaptive kazanmıyor: Edge karşısında sonuç yaşında geride.

## Sunucu kesintisi

| Kol | Kaynak | Süre (dk) | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | İşlenmeyen ses (sn) | Cloud payı | Başarısız istek | Yol değişimi | Doğruluk (kayıt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | 7,6 | 1532 | 33 / 44 | 35 / 46 / 68 | %0,0 | 0,2 | %0 | 0 | 0 | %40 [%31–%50] |
| Cloud | kesinti | 7,5 | 1376 | 55 / 94 | 58 / 24914 / 29150 | %19,6 | 33,8 | %99 | 18 | 6 | %45 [%36–%55] |
| Adaptive | kesinti | 7,5 | 1466 | 52 / 78 | 56 / 121 / 5064 | %3,5 | 0,0 | %79 | 3 | 6 | %50 [%40–%60] |
| Adaptive, ASYNC kapalı | kesinti | 7,5 | 1478 | 54 / 120 | 60 / 1608 / 6863 | %8,3 | 0,0 | %79 | 1 | 6 | %52 [%42–%62] |

| Kol | Karşı | Sonuç yaşı %95 farkı (ms) | %95 GA | Yaş | Doğruluk farkı (puan) | %95 GA | Doğruluk |
|---|---|---|---|---|---|---|---|
| Adaptive | Edge | 76 | 54 … 195 | geride | 10 | 2 … 19 | önde |
| Adaptive | Cloud | −24793 | −25364 … −23254 | önde | 5 | −2 … 12 | ayırt edilemiyor |
| Adaptive | Adaptive, ASYNC kapalı | −1487 | −1721 … −1125 | önde | −2 | −6 … 2 | ayırt edilemiyor |
| Adaptive, ASYNC kapalı | Edge | 1562 | 1339 … 1790 | geride | 12 | 3 … 21 | önde |
| Adaptive, ASYNC kapalı | Cloud | −23306 | −24005 … −21827 | önde | 7 | 0 … 15 | ayırt edilemiyor |

**Karar (ölçümden önce yazılan tanımla):** Adaptive kazanmıyor: Edge karşısında sonuç yaşında geride.

## CPU yükü

| Kol | Kaynak | Süre (dk) | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | İşlenmeyen ses (sn) | Cloud payı | Başarısız istek | Yol değişimi | Doğruluk (kayıt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | cpu | 7,4 | 1479 | 53 / 202 | 54 / 329 / 1246 | %0,7 | 0,0 | %0 | 0 | 0 | %44 [%35–%54] |
| Cloud | cpu | 7,4 | 1492 | 59 / 101 | 61 / 128 / 833 | %0,0 | 0,0 | %100 | 0 | 0 | %49 [%39–%59] |
| Adaptive | cpu | 7,4 | 1461 | 55 / 105 | 58 / 134 / 564 | %0,0 | 0,0 | %100 | 0 | 0 | %50 [%40–%60] |

| Kol | Karşı | Sonuç yaşı %95 farkı (ms) | %95 GA | Yaş | Doğruluk farkı (puan) | %95 GA | Doğruluk |
|---|---|---|---|---|---|---|---|
| Adaptive | Edge | −195 | −277 … −130 | önde | 6 | −3 … 14 | ayırt edilemiyor |
| Adaptive | Cloud | 6 | −30 … 47 | ayırt edilemiyor | 1 | −7 … 9 | ayırt edilemiyor |

**Karar (ölçümden önce yazılan tanımla):** Adaptive kazanıyor (iki kola karşı da geride değil).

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
| Cloud | kesinti | iyi | 135 | 445 | – | 54 / 70 | 57 / 76 / 251 | %0,0 | %100 | 0 | 0 | – |
| Cloud | kesinti | kesinti | 90 | 18 | – | 5050 / 5058 | 17095 / 29131 / 29150 | %100,0 | %0 | 18 | 3 | – |
| Cloud | kesinti | toparlanma | 225 | 913 | – | 55 / 93 | 59 / 25633 / 28958 | %27,6 | %100 | 0 | 3 | – |
| Adaptive | kesinti | iyi | 135 | 446 | 10 [4–49] | 56 / 96 | 58 / 99 / 229 | %0,0 | %100 | 0 | 0 | 0,06 / 0 |
| Adaptive | kesinti | kesinti | 90 | 294 | 11 [7–12] | 34 / 47 | 37 / 4039 / 5064 | %17,7 | %0 | 3 | 3 | 0,04 / 0 |
| Adaptive | kesinti | toparlanma | 225 | 726 | 10 [4–30] | 54 / 77 | 57 / 80 / 241 | %0,0 | %98 | 0 | 3 | 0,06 / 0 |
| Adaptive, ASYNC kapalı | kesinti | iyi | 135 | 449 | 8 [5–89] | 56 / 116 | 59 / 120 / 264 | %0,0 | %100 | 0 | 0 | 0,05 / 92 |
| Adaptive, ASYNC kapalı | kesinti | kesinti | 90 | 292 | 11 [11–11] | 33 / 2044 | 630 / 2557 / 6863 | %40,4 | %0 | 1 | 3 | 0,03 / 2009 |
| Adaptive, ASYNC kapalı | kesinti | toparlanma | 225 | 737 | 7 [4–121] | 57 / 120 | 59 / 128 / 1827 | %0,7 | %98 | 0 | 3 | 0,05 / 125 |
| Adaptive | cpu | yuk | 445 | 1461 | 8 [4–100] | 55 / 105 | 58 / 134 / 564 | %0,0 | %100 | 0 | 0 | 0,04 / 20 |
| Edge | cpu | yuk | 445 | 1479 | – | 53 / 202 | 54 / 329 / 1246 | %0,7 | %0 | 0 | 0 | – |
| Cloud | cpu | yuk | 445 | 1492 | – | 59 / 101 | 61 / 128 / 833 | %0,0 | %100 | 0 | 0 | – |

## Kesintiler

| Kol | Döngü | Başarısız istek | Bekleme (sn) | İşlenmeyen ses (sn; kesinti + 60 sn) | Kesintide gecikme ortanca / %95 (ms) | Kesintide geç pencere | En büyük sonuç yaşı (ms) | Bitişten sonra son geç pencere (sn) | Bitişten sonra Cloud'a dönüş (sn) |
|---|---|---|---|---|---|---|---|---|---|
| Cloud | 1 | 6 | 30,1 | 11,5 | 5052 / 5066 | %100 | 29150 | 10,7 | 0,6 |
| Cloud | 2 | 6 | 30,1 | 11,8 | 5048 / 5054 | %100 | 29128 | 8,5 | 0,9 |
| Cloud | 3 | 6 | 30,1 | 10,2 | 5046 / 5054 | %100 | 27832 | 7,2 | 0,3 |
| Adaptive | 1 | 1 | 5,0 | 0,0 | 35 / 43 | %17 | 5049 | 0,0 | 3,8 |
| Adaptive | 2 | 1 | 5,0 | 0,0 | 33 / 45 | %20 | 5064 | 0,0 | 3,3 |
| Adaptive | 3 | 1 | 5,0 | 0,0 | 33 / 58 | %15 | 5058 | 0,0 | 2,1 |
| Adaptive, ASYNC kapalı | 1 | 0 | 0,0 | 0,0 | 34 / 2045 | %36 | 2054 | 1,6 | 3,6 |
| Adaptive, ASYNC kapalı | 2 | 0 | 0,0 | 0,0 | 33 / 2037 | %37 | 2061 | 0,0 | 0,3 |
| Adaptive, ASYNC kapalı | 3 | 1 | 5,0 | 0,0 | 33 / 2045 | %47 | 6863 | 0,0 | 1,3 |

## Yol değişiminin gecikmesi (adaptive)

| Kol | Kayıt türü | Bölüm | Geçiş | Sayı | Ortanca (sn) | En çok (sn) |
|---|---|---|---|---|---|---|
| Adaptive | kesinti | 0 | edge → cloud_raw | 3 | 3,3 | 3,8 |
| Adaptive | kesinti | kesinti | cloud_raw → edge | 3 | 5,1 | 5,4 |
| Adaptive | kotulesen_ag | 0 | edge → cloud_raw | 3 | 0,4 | 2,4 |
| Adaptive | kotulesen_ag | 125+40 | cloud_raw → edge | 3 | 1,8 | 3,5 |
| Adaptive | kotulesen_ag | 200 | cloud_raw → edge | 2 | 1,6 | 1,7 |
| Adaptive, ASYNC kapalı | kesinti | 0 | edge → cloud_raw | 3 | 1,3 | 3,6 |
| Adaptive, ASYNC kapalı | kesinti | kesinti | cloud_raw → edge | 3 | 0,6 | 5,2 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 0 | edge → cloud_raw | 3 | 1,5 | 1,5 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 125+40 | cloud_raw → edge | 3 | 2,0 | 2,0 |
| Adaptive, ASYNC kapalı | kotulesen_ag | 200 | cloud_raw → edge | 1 | 4,8 | 4,8 |

## Histerezis benzetimi (kötüleşen ağ kayıtlarının RTT dizisi; uygulama değişmedi)

Kural: RTT > 150 ms ise Edge; RTT < alt eşik ise Cloud; arada önceki yol. Alt eşik 150 = bugünkü kural.

| Kol | Alt eşik (ms) | Yol değişimi | Logdaki yol değişimi | Edge payı |
|---|---|---|---|---|
| Adaptive | 150 | 22 | 22 | %44 |
| Adaptive | 140 | 8 | 22 | %47 |
| Adaptive | 130 | 6 | 22 | %48 |
| Adaptive | 120 | 6 | 22 | %48 |
| Adaptive | 100 | 6 | 22 | %48 |
| Adaptive, ASYNC kapalı | 150 | 30 | 30 | %44 |
| Adaptive, ASYNC kapalı | 140 | 14 | 30 | %48 |
| Adaptive, ASYNC kapalı | 130 | 8 | 30 | %50 |
| Adaptive, ASYNC kapalı | 120 | 8 | 30 | %50 |
| Adaptive, ASYNC kapalı | 100 | 6 | 30 | %51 |

## Kayıtlar

| Kol | Tür | Klasör | Kat | Pencere | Beklenen | İşlenmeyen ses (sn) | Kayıp | Profil tam | Çalma tam | Ekran sorunu (satır) | Başarısız istek | En uzun kuyruk (ms) | Sıcaklık (°C) | İlk bölüm geç yazıldı (sn) | Pil (%) | Çalmada RMS ortanca / %90 | Sessiz pencere payı |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | `olcum_loglari/2026-12-20_adaptive_senaryolar/edge_1797762276014` | 10 | 1900 | 1900 | 0,0 | 0 | None | True | 0 | 0 | 8 | 32 → 33 | 0,0 | 69 → 69 | 0,0020 / 0,0061 | %15,9 |
| Cloud | kotulesen_ag | `olcum_loglari/2026-12-20_adaptive_senaryolar/cloud_1797762835472` | 10 | 1902 | 1902 | 0,0 | 0 | True | True | 0 | 0 | 12390 | 32 → 33 | 5,1 | 69 → 68 | 0,0019 / 0,0059 | %16,5 |
| Adaptive | kotulesen_ag | `olcum_loglari/2026-12-20_adaptive_senaryolar/adaptive_1797763388832` | 10 | 1928 | 1928 | 0,0 | 0 | True | True | 0 | 0 | 399 | 33 → 34 | 0,0 | 68 → 68 | 0,0019 / 0,0059 | %16,6 |
| Adaptive, ASYNC kapalı | kotulesen_ag | `olcum_loglari/2026-12-20_adaptive_senaryolar/adaptive_1797763956823` | 10 | 1903 | 1903 | 0,0 | 0 | True | True | 0 | 0 | 484 | 33 → 34 | 0,0 | 68 → 67 | 0,0019 / 0,0060 | %15,5 |
| Cloud | kesinti | `olcum_loglari/2026-12-21_adaptive_senaryolar/cloud_1797867872840` | 10 | 1769 | 1905 | 34,0 | 0 | True | True | 0 | 18 | 28895 | 25 → 29 | 5,1 | 75 → 75 | 0,0015 / 0,0045 | %17,3 |
| Adaptive | kesinti | `olcum_loglari/2026-12-21_adaptive_senaryolar/adaptive_1797868488008` | 10 | 1899 | 1899 | 0,0 | 0 | True | True | 0 | 3 | 4868 | 29 → 31 | 0,0 | 75 → 74 | 0,0015 / 0,0046 | %18,4 |
| Adaptive, ASYNC kapalı | kesinti | `olcum_loglari/2026-12-21_adaptive_senaryolar/adaptive_1797869055924` | 10 | 1907 | 1907 | 0,0 | 0 | True | True | 0 | 1 | 6610 | 31 → 32 | 0,0 | 74 → 74 | 0,0015 / 0,0048 | %17,7 |
| Adaptive | cpu | `olcum_loglari/2026-12-21_adaptive_senaryolar/adaptive_1797869625854` | 10 | 1899 | 1899 | 0,0 | 0 | None | True | 0 | 0 | 484 | 32 → 35 | 0,0 | 74 → 73 | 0,0015 / 0,0047 | %18,0 |
| Edge | cpu | `olcum_loglari/2026-12-20_cpu_esigi/edge_1797757610961` | 10 | 1912 | 1912 | 0,0 | 0 | None | True | 0 | 0 | 1055 | 29 → 32 | 0,0 | 71 → 70 | 0,0018 / 0,0058 | %17,0 |
| Cloud | cpu | `olcum_loglari/2026-12-20_cpu_esigi/cloud_1797758243085` | 10 | 1916 | 1916 | 0,0 | 0 | None | True | 0 | 0 | 659 | 31 → 34 | 0,0 | 70 → 69 | 0,0019 / 0,0060 | %16,4 |

Şekiller: `fig_kotulesen_ag.png`, `fig_kotulesen_ag.pdf`, `fig_kesinti.png`, `fig_kesinti.pdf`
