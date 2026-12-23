# Log analizi özeti

Girdi: inference_log_1797877741065.csv; 1 oturum, 1918 pencere (1608 çıkarım, 310 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cloud | cloud_raw | 1608 | 55.6 | 54 | 72 | 11.2 | 0.0 | 23.56 (sunucu) | 52.5 | 3.1 | 32000 / 405 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 21:29:01 | cloud | 479.2 | 1918 | 310 (%16) | cloud_raw: 1608, 54 | – | – / – | 3.8 / 77.8 | 107.54 | 808 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797877741065.csv: akım birimi mA, tüketim işareti negatif — loglardan (batarya düşerken baskın işaret).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | – | – | cloud_raw | 0 | 1608 | %100.0 | – |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): 453 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 0 | 475.4 | – | – | – | 0 | olaydan sonra çıkarım yapılan pencere yok (sessizlik); karar gözlenemedi |

## Sunucu eşleşmesi

| Oturum | Telefon cloud isteği | Eşleşen | Sunucu çıkarım medyan (ms) | Sunucu işleyici medyan (ms) | Yapay gecikme medyan (ms) | Ağ − sunucu medyan (ms) | Saat farkı tahmini (ms) |
|---|---|---|---|---|---|---|---|
| S01 | 1608 | 1608 | 22.89 | 29.82 | 0.0 | 20.6 | 456 |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | cloud | air_conditioner | 10 | 0.0 | 0.0–27.8 | 0 | 134 | 0.0 | 0.0 | 3.7 |
| S01 | cloud | car_horn | 10 | 50.0 | 23.7–76.3 | 0 | 49 | 49.0 | 53.1 | 6.1 |
| S01 | cloud | children_playing | 10 | 80.0 | 49.0–94.3 | 0 | 130 | 75.4 | 74.6 | 5.4 |
| S01 | cloud | dog_bark | 10 | 80.0 | 49.0–94.3 | 0 | 73 | 71.2 | 68.5 | 2.7 |
| S01 | cloud | drilling | 10 | 100.0 | 72.2–100.0 | 0 | 98 | 100.0 | 100.0 | 0.0 |
| S01 | cloud | engine_idling | 10 | 10.0 | 1.8–40.4 | 0 | 121 | 4.1 | 2.5 | 14.0 |
| S01 | cloud | gun_shot | 10 | 40.0 | 16.8–68.7 | 0 | 22 | 54.5 | 40.9 | 13.6 |
| S01 | cloud | jackhammer | 10 | 90.0 | 59.6–98.2 | 0 | 111 | 82.0 | 82.0 | 4.5 |
| S01 | cloud | siren | 10 | 40.0 | 16.8–68.7 | 0 | 100 | 52.0 | 45.0 | 10.0 |
| S01 | cloud | street_music | 10 | 50.0 | 23.7–76.3 | 0 | 134 | 46.3 | 41.8 | 12.7 |
| S01 | cloud | ALL | 100 | 54.0 | 44.3–63.4 | 0 | 972 | 50.8 | 48.9 | 7.1 |

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, server_match.csv, sessions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
