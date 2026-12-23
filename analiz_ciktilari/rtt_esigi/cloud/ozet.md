# Log analizi özeti

Girdi: inference_log_1797680905420.csv; 1 oturum, 1929 pencere (1582 çıkarım, 347 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cloud | cloud_raw | 1582 | 146.2 | 91 | 447 | 127.1 | 0.0 | 23.39 (sunucu) | 144.3 | 2.0 | 32000 / 407 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 14:48:26 | cloud | 481.8 | 1929 | 347 (%18) | cloud_raw: 1582, 91 | – | – / – | 2.6 / 9.1 | 27.98 | 209 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797680905420.csv: akım birimi uA, tüketim işareti negatif — varsayım (Android kuralı: negatif = tüketim).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | – | – | cloud_raw | 0 | 1582 | %100.0 | – |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): -41 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 300 | 9.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 21.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 26.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 38.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 42.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 54.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 59.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 71.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 75.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 87.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 92.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 104.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 108.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 120.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 125.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 137.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 141.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 153.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 158.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 170.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 174.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 186.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 191.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 203.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 207.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 219.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 224.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 236.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 240.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 252.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 257.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 269.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 273.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 285.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 290.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 302.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 306.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 318.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 323.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 335.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 339.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 351.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 356.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 368.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 372.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 384.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 389.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 401.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 405.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 417.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 422.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 434.0 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 438.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 450.5 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 474.5 | – | – | – | 0 | yol değişmedi |

## Sunucu eşleşmesi

| Oturum | Telefon cloud isteği | Eşleşen | Sunucu çıkarım medyan (ms) | Sunucu işleyici medyan (ms) | Yapay gecikme medyan (ms) | Ağ − sunucu medyan (ms) | Saat farkı tahmini (ms) |
|---|---|---|---|---|---|---|---|
| S01 | 1582 | 1582 | 22.64 | 29.55 | 31.9 | 20.4 | -37 |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | cloud | air_conditioner | 10 | 0.0 | 0.0–27.8 | 0 | 132 | 0.0 | 0.0 | 6.8 |
| S01 | cloud | car_horn | 10 | 80.0 | 49.0–94.3 | 0 | 50 | 72.0 | 72.0 | 6.0 |
| S01 | cloud | children_playing | 10 | 80.0 | 49.0–94.3 | 0 | 126 | 80.2 | 77.8 | 2.4 |
| S01 | cloud | dog_bark | 10 | 80.0 | 49.0–94.3 | 0 | 73 | 68.5 | 64.4 | 2.7 |
| S01 | cloud | drilling | 10 | 100.0 | 72.2–100.0 | 0 | 100 | 99.0 | 100.0 | 0.0 |
| S01 | cloud | engine_idling | 10 | 10.0 | 1.8–40.4 | 0 | 118 | 15.3 | 11.0 | 19.5 |
| S01 | cloud | gun_shot | 10 | 60.0 | 31.3–83.2 | 0 | 25 | 56.0 | 56.0 | 20.0 |
| S01 | cloud | jackhammer | 10 | 80.0 | 49.0–94.3 | 0 | 111 | 81.1 | 82.9 | 6.3 |
| S01 | cloud | siren | 10 | 40.0 | 16.8–68.7 | 1 | 91 | 44.0 | 45.1 | 2.2 |
| S01 | cloud | street_music | 10 | 40.0 | 16.8–68.7 | 0 | 131 | 41.2 | 35.9 | 13.0 |
| S01 | cloud | ALL | 100 | 57.0 | 47.2–66.3 | 1 | 957 | 52.5 | 51.0 | 7.4 |

## Uyarılar

- S01 / program_20261219_144828: kuyruk süresi uzun (%95 3574 ms); ses kaybı olabilir, eşleme güvenilmez.
- S01: akımın işareti oturum içinde değişiyor (satırların %3'i pozitif); telefon şarja bağlı olabilir, tüketim sayısı temsilî değildir.

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, server_match.csv, sessions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
