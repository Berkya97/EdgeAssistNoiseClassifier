# Log analizi özeti

Girdi: inference_log_1797681483308.csv; 1 oturum, 1913 pencere (1558 çıkarım, 355 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| adaptive | cloud_raw | 1081 | 95.6 | 75 | 217 | 65.3 | 0.0 | 24.01 (sunucu) | 93.3 | 2.3 | 32000 / 407 bayt |
| adaptive | edge | 477 | 36.4 | 34 | 47 | 6.6 | 27.2 | 2.15 (cihaz) | 0.0 | 7.0 | 0 / 0 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).
Karar süresi (tüm kararlar, n=1558): medyan 49 µs, %95 101 µs, en yüksek 893 µs.

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 14:58:03 | adaptive | 478.0 | 1913 | 355 (%19) | cloud_raw: 1081, 75; edge: 477, 34 | 49 | 58 / 421 | 2.0 / 7.8 | 29.70 | 224 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797681483308.csv: akım birimi uA, tüketim işareti negatif — loglardan (batarya düşerken baskın işaret).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | cloud | default | cloud_raw | 0 | 1081 | %69.4 | 53 |
| S01 | edge | rtt_high | edge | 0 | 477 | %30.6 | 43 |

## Yol değişimleri

Loglardan çıkarılır; olay dosyası gerekmez. Son sütun: RTT'nin yeni durumunu gösteren ilk ping örneğinden (RTT yoksa RTT'siz ilk satırdan) yeni yoldaki ilk pencerenin loglanmasına kadar geçen süre. Arada sessiz pencere varsa bu süre kararın değil, sesin geri gelmesinin süresidir.

| Oturum | Zaman (sn) | Değişim | Gerekçe | RTT (ms) | RTT değişiminden yeni yola (ms) | Arada sessiz pencere |
|---|---|---|---|---|---|---|
| S01 | 12.2 | cloud_raw → edge | rtt_high | 331 | 224 | 0 |
| S01 | 23.6 | edge → cloud_raw | default | 6 | 138 | 0 |
| S01 | 97.6 | cloud_raw → edge | rtt_high | 165 | 109 | 0 |
| S01 | 106.1 | edge → cloud_raw | default | 8 | 53 | 0 |
| S01 | 110.6 | cloud_raw → edge | rtt_high | 499 | 79 | 0 |
| S01 | 122.4 | edge → cloud_raw | default | 25 | 23 | 1 |
| S01 | 126.6 | cloud_raw → edge | rtt_high | 227 | 2 | 0 |
| S01 | 139.8 | edge → cloud_raw | default | 12 | 57 | 0 |
| S01 | 177.3 | cloud_raw → edge | rtt_high | 336 | 204 | 0 |
| S01 | 188.6 | edge → cloud_raw | default | 7 | 29 | 0 |
| S01 | 192.9 | cloud_raw → edge | rtt_high | 202 | 127 | 0 |
| S01 | 206.0 | edge → cloud_raw | default | 18 | 88 | 0 |
| S01 | 257.3 | cloud_raw → edge | rtt_high | 158 | 53 | 0 |
| S01 | 259.7 | edge → cloud_raw | default | 119 | 152 | 0 |
| S01 | 276.3 | cloud_raw → edge | rtt_high | 187 | 164 | 0 |
| S01 | 287.1 | edge → cloud_raw | default | 13 | 206 | 0 |
| S01 | 291.9 | cloud_raw → edge | rtt_high | 460 | 559 | 0 |
| S01 | 303.3 | edge → cloud_raw | default | 8 | 97 | 0 |
| S01 | 342.2 | cloud_raw → edge | rtt_high | 200 | 7 | 0 |
| S01 | 353.3 | edge → cloud_raw | default | 6 | 78 | 0 |
| S01 | 374.0 | cloud_raw → edge | rtt_high | 321 | 384 | 2 |
| S01 | 387.6 | edge → cloud_raw | default | 11 | 35 | 0 |
| S01 | 408.6 | cloud_raw → edge | rtt_high | 154 | 193 | 0 |
| S01 | 419.3 | edge → cloud_raw | default | 14 | 54 | 0 |
| S01 | 423.8 | cloud_raw → edge | rtt_high | 447 | 76 | 0 |
| S01 | 435.6 | edge → cloud_raw | default | 14 | 9 | 0 |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): -44 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 300 | 10.3 | 1936 (normal → yuksek) | 1936 | cloud_raw → edge (rtt_high) | 3 (357) |  |
| S01 | netem_delay_ms 0 | 22.3 | 1335 (yuksek → normal) | 1335 | edge → cloud_raw (default) | 5 (36) |  |
| S01 | netem_delay_ms 0 | 26.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 38.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 43.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 55.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 59.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 71.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 76.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 88.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 92.8 | 4891 (normal → yuksek) | 4891 | cloud_raw → edge (rtt_high) | 18 (212) |  |
| S01 | netem_delay_ms 0 | 104.8 | 1307 (yuksek → normal) | 1307 | edge → cloud_raw (default) | 5 (34) |  |
| S01 | netem_delay_ms 400 | 109.3 | 1344 (normal → yuksek) | 1344 | cloud_raw → edge (rtt_high) | 3 (510) |  |
| S01 | netem_delay_ms 0 | 121.3 | 1101 (yuksek → normal) | 1101 | edge → cloud_raw (default) | 3 (33) |  |
| S01 | netem_delay_ms 200 | 125.8 | 825 (normal → yuksek) | 825 | cloud_raw → edge (rtt_high) | 2 (260) |  |
| S01 | netem_delay_ms 0 | 137.8 | 2074 (yuksek → normal) | 2074 | edge → cloud_raw (default) | 6 (36) |  |
| S01 | netem_delay_ms 75 | 142.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 154.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 158.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 170.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 175.3 | 2016 (normal → yuksek) | 2016 | cloud_raw → edge (rtt_high) | 4 (390) |  |
| S01 | netem_delay_ms 0 | 187.3 | 1354 (yuksek → normal) | 1354 | edge → cloud_raw (default) | 5 (33) |  |
| S01 | netem_delay_ms 200 | 191.8 | 1115 (normal → yuksek) | 1115 | cloud_raw → edge (rtt_high) | 4 (237) |  |
| S01 | netem_delay_ms 0 | 203.8 | 2289 (yuksek → normal) | 2289 | edge → cloud_raw (default) | 6 (36) |  |
| S01 | netem_delay_ms 0 | 208.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 220.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 224.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 236.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 241.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 253.3 | 4069 (normal → yuksek) | 4069 | cloud_raw → edge (rtt_high) | 9 (48) |  |
| S01 | netem_delay_ms 100 | 257.8 | 1889 (yuksek → normal) | 1889 | edge → cloud_raw (default) | 7 (34) |  |
| S01 | netem_delay_ms 0 | 269.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 274.3 | 2073 (normal → yuksek) | 2073 | cloud_raw → edge (rtt_high) | 8 (243) |  |
| S01 | netem_delay_ms 0 | 286.3 | 805 (yuksek → normal) | 805 | edge → cloud_raw (default) | 3 (35) |  |
| S01 | netem_delay_ms 400 | 290.8 | 1131 (normal → yuksek) | 1131 | cloud_raw → edge (rtt_high) | 1 (614) |  |
| S01 | netem_delay_ms 0 | 302.8 | 560 (yuksek → normal) | 560 | edge → cloud_raw (default) | 2 (40) |  |
| S01 | netem_delay_ms 25 | 307.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 319.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 323.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 335.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 340.3 | 1947 (normal → yuksek) | 1947 | cloud_raw → edge (rtt_high) | 5 (262) |  |
| S01 | netem_delay_ms 0 | 352.3 | 1050 (yuksek → normal) | 1050 | edge → cloud_raw (default) | 1 (41) | arada sessizlik var; süre kararın değil, ilk sesli pencerenin zamanıdır |
| S01 | netem_delay_ms 0 | 356.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 368.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 373.3 | 528 (normal → yuksek) | 779 | cloud_raw → edge (rtt_high) | 1 (47) | arada sessizlik var; süre kararın değil, ilk sesli pencerenin zamanıdır |
| S01 | netem_delay_ms 0 | 385.3 | 2339 (yuksek → normal) | 2339 | edge → cloud_raw (default) | 3 (38) | arada sessizlik var; süre kararın değil, ilk sesli pencerenin zamanıdır |
| S01 | netem_delay_ms 100 | 389.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 401.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 406.3 | 2341 (normal → yuksek) | 2341 | cloud_raw → edge (rtt_high) | 9 (204) |  |
| S01 | netem_delay_ms 0 | 418.3 | 1034 (yuksek → normal) | 1034 | edge → cloud_raw (default) | 4 (34) |  |
| S01 | netem_delay_ms 400 | 422.8 | 993 (normal → yuksek) | 993 | cloud_raw → edge (rtt_high) | 2 (455) |  |
| S01 | netem_delay_ms 0 | 434.8 | 843 (yuksek → normal) | 843 | edge → cloud_raw (default) | 3 (33) |  |
| S01 | netem_delay_ms 50 | 439.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 451.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 475.3 | – | – | – | 0 | olaydan sonra çıkarım yapılan pencere yok (sessizlik); karar gözlenemedi |

## Sunucu eşleşmesi

| Oturum | Telefon cloud isteği | Eşleşen | Sunucu çıkarım medyan (ms) | Sunucu işleyici medyan (ms) | Yapay gecikme medyan (ms) | Ağ − sunucu medyan (ms) | Saat farkı tahmini (ms) |
|---|---|---|---|---|---|---|---|
| S01 | 1081 | 1081 | 23.52 | 30.23 | 0.0 | 17.0 | -42 |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | adaptive | air_conditioner | 10 | 0.0 | 0.0–27.8 | 0 | 130 | 0.0 | 0.0 | 4.6 |
| S01 | adaptive | car_horn | 10 | 80.0 | 49.0–94.3 | 0 | 51 | 66.7 | 58.8 | 9.8 |
| S01 | adaptive | children_playing | 10 | 80.0 | 49.0–94.3 | 0 | 123 | 69.9 | 72.4 | 1.6 |
| S01 | adaptive | dog_bark | 10 | 70.0 | 39.7–89.2 | 0 | 73 | 64.4 | 61.6 | 13.7 |
| S01 | adaptive | drilling | 10 | 100.0 | 72.2–100.0 | 0 | 100 | 96.0 | 97.0 | 3.0 |
| S01 | adaptive | engine_idling | 10 | 0.0 | 0.0–27.8 | 0 | 116 | 10.3 | 4.3 | 35.3 |
| S01 | adaptive | gun_shot | 10 | 40.0 | 16.8–68.7 | 0 | 22 | 36.4 | 40.9 | 9.1 |
| S01 | adaptive | jackhammer | 10 | 70.0 | 39.7–89.2 | 0 | 108 | 77.8 | 75.9 | 3.7 |
| S01 | adaptive | siren | 10 | 40.0 | 16.8–68.7 | 1 | 89 | 53.9 | 50.6 | 10.1 |
| S01 | adaptive | street_music | 10 | 50.0 | 23.7–76.3 | 0 | 130 | 44.6 | 41.5 | 9.2 |
| S01 | adaptive | ALL | 100 | 53.0 | 43.3–62.5 | 1 | 942 | 50.2 | 48.4 | 10.0 |

## Uyarılar

- S01: akımın işareti oturum içinde değişiyor (satırların %4'i pozitif); telefon şarja bağlı olabilir, tüketim sayısı temsilî değildir.

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, server_match.csv, sessions.csv, transitions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
