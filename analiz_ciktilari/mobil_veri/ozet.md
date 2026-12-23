# Uyarlanabilir mod: senaryo karşılaştırması (7.3)

Gecikme: pencerenin işlenme süresi. Sonuç yaşı: kuyrukta bekleme + işlenme süresi. Geç: sonuç yaşı 1 sn'den büyük. İstatistikler çıkarım yapılan pencereler üzerinden. İşlenmeyen ses: işleme takıldığı için mikrofondan hiç okunmayan, pencereye dönüşmeyen ses (beklenen eksi okunan pencere); istatistiklere girmez.

## İyi ağ

| Kol | Kaynak | Süre (dk) | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | İşlenmeyen ses (sn) | Cloud payı | Başarısız istek | Yol değişimi | Doğruluk (kayıt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | 7,6 | 1532 | 33 / 44 | 35 / 46 / 68 | %0,0 | 0,2 | %0 | 0 | 0 | %40 [%31–%50] |
| Cloud | olaysiz | 7,6 | 1450 | 291 / 329 | 13474 / 17733 / 19810 | %100,0 | 8,7 | %100 | 0 | 0 | %56 [%46–%66] |
| Adaptive | olaysiz | 7,6 | 1497 | 34 / 46 | 36 / 48 / 127 | %0,0 | 0,2 | %0 | 0 | 0 | %46 [%37–%56] |

| Kol | Karşı | Sonuç yaşı %95 farkı (ms) | %95 GA | Yaş | Doğruluk farkı (puan) | %95 GA | Doğruluk |
|---|---|---|---|---|---|---|---|
| Adaptive | Edge | 2 | 1 … 4 | geride | 6 | −2 … 14 | ayırt edilemiyor |
| Adaptive | Cloud | −17685 | −18870 … −13804 | önde | −11 | −21 … −1 | geride |

**Karar (ölçümden önce yazılan tanımla):** Adaptive kazanmıyor: Edge karşısında sonuç yaşında; Cloud karşısında doğrulukta geride.

## Bölümler

| Kol | Kayıt türü | Bölüm | Süre (sn) | Çıkarım | RTT ortanca [en az–en çok] | Gecikme ortanca / %95 | Sonuç yaşı ortanca / %95 / en çok | Geç | Cloud payı | Başarısız | Yol değişimi | Karar süresi ortanca / en çok (ms) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | iyi | 455 | 1532 | – | 33 / 44 | 35 / 46 / 68 | %0,0 | %0 | 0 | 0 | – |
| Cloud | olaysiz | iyi | 455 | 1450 | – | 291 / 329 | 13474 / 17733 / 19810 | %100,0 | %100 | 0 | 0 | – |
| Adaptive | olaysiz | iyi | 455 | 1497 | 185 [155–274] | 34 / 46 | 36 / 48 / 127 | %0,0 | %0 | 0 | 0 | 0,04 / 0 |

## Kayıtlar

| Kol | Tür | Klasör | Kat | Pencere | Beklenen | İşlenmeyen ses (sn) | Kayıp | Profil tam | Çalma tam | Ekran sorunu (satır) | Başarısız istek | En uzun kuyruk (ms) | Sıcaklık (°C) | İlk bölüm geç yazıldı (sn) | Pil (%) | Çalmada RMS ortanca / %90 | Sessiz pencere payı |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Edge | olaysiz | `olcum_loglari/2026-12-20_adaptive_senaryolar/edge_1797762276014` | 10 | 1900 | 1900 | 0,0 | 0 | None | True | 0 | 0 | 8 | 32 → 33 | 0,0 | 69 → 69 | 0,0020 / 0,0061 | %15,9 |
| Cloud | olaysiz | `olcum_loglari/2026-12-21_mobil_veri/cloud_1797880532711` | 10 | 1830 | 1847 | 4,2 | 0 | None | True | 0 | 0 | 19534 | 32 → 35 | 0,0 | 43 → 42 | 0,0016 / 0,0053 | %17,1 |
| Adaptive | olaysiz | `olcum_loglari/2026-12-21_mobil_veri/adaptive_1797881108649` | 10 | 1896 | 1896 | 0,0 | 0 | None | True | 0 | 0 | 16 | 34 → 35 | 0,0 | 42 → 42 | 0,0017 / 0,0053 | %17,8 |
