# Log analizi özeti

Girdi: inference_log_1797758243085.csv; 1 oturum, 1916 pencere (1558 çıkarım, 358 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cloud | cloud_raw | 1558 | 64.1 | 59 | 100 | 20.9 | 0.0 | 27.72 (sunucu) | 60.1 | 4.0 | 32000 / 405 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 12:17:23 | cloud | 478.8 | 1916 | 358 (%19) | cloud_raw: 1558, 59 | – | – / – | 7.7 / 73.9 | 46.39 | 349 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797758243085.csv: akım birimi uA, tüketim işareti negatif — loglardan (batarya düşerken baskın işaret).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | – | – | cloud_raw | 0 | 1558 | %100.0 | – |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): -66 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 0 | 474.3 | – | – | – | 0 | olaydan sonra çıkarım yapılan pencere yok (sessizlik); karar gözlenemedi |

## Sunucu eşleşmesi

| Oturum | Telefon cloud isteği | Eşleşen | Sunucu çıkarım medyan (ms) | Sunucu işleyici medyan (ms) | Yapay gecikme medyan (ms) | Ağ − sunucu medyan (ms) | Saat farkı tahmini (ms) |
|---|---|---|---|---|---|---|---|
| S01 | 1558 | 1558 | 26.75 | 33.10 | 0.0 | 20.6 | -64 |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | cloud | air_conditioner | 10 | 0.0 | 0.0–27.8 | 0 | 131 | 0.0 | 0.0 | 6.9 |
| S01 | cloud | car_horn | 10 | 50.0 | 23.7–76.3 | 0 | 50 | 44.0 | 44.0 | 26.0 |
| S01 | cloud | children_playing | 10 | 80.0 | 49.0–94.3 | 0 | 121 | 76.0 | 76.9 | 3.3 |
| S01 | cloud | dog_bark | 10 | 60.0 | 31.3–83.2 | 0 | 75 | 57.3 | 58.7 | 0.0 |
| S01 | cloud | drilling | 10 | 90.0 | 59.6–98.2 | 0 | 100 | 82.0 | 81.0 | 1.0 |
| S01 | cloud | engine_idling | 10 | 0.0 | 0.0–27.8 | 0 | 117 | 0.0 | 0.0 | 13.7 |
| S01 | cloud | gun_shot | 10 | 20.0 | 5.7–51.0 | 0 | 27 | 25.9 | 18.5 | 25.9 |
| S01 | cloud | jackhammer | 10 | 90.0 | 59.6–98.2 | 0 | 108 | 85.2 | 87.0 | 0.0 |
| S01 | cloud | siren | 10 | 40.0 | 16.8–68.7 | 1 | 90 | 51.1 | 43.3 | 10.0 |
| S01 | cloud | street_music | 10 | 60.0 | 31.3–83.2 | 0 | 132 | 53.8 | 53.8 | 15.2 |
| S01 | cloud | ALL | 100 | 49.0 | 39.4–58.7 | 1 | 951 | 47.8 | 47.2 | 8.3 |

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, server_match.csv, sessions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
