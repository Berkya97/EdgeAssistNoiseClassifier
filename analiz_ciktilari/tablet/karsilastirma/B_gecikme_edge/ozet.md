# Log analizi özeti

Girdi: inference_log_1797876094530.csv; 1 oturum, 1905 pencere (1613 çıkarım, 292 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| edge | edge | 1613 | 46.2 | 41 | 82 | 14.3 | 34.9 | 3.80 (cihaz) | 0.0 | 7.5 | 0 / 0 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 21:01:35 | edge | 476.1 | 1905 | 292 (%15) | edge: 1613, 41 | – | – / – | 0.5 / 1.7 | 53.85 | 407 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797876094530.csv: akım birimi mA, tüketim işareti negatif — loglardan (batarya düşerken baskın işaret).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | – | – | edge | 0 | 1613 | %100.0 | – |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): 460 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 300 | 9.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 21.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 25.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 37.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 42.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 54.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 58.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 70.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 75.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 87.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 91.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 103.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 108.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 120.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 124.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 136.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 141.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 153.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 157.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 169.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 174.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 186.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 190.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 202.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 207.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 219.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 223.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 235.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 240.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 252.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 256.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 268.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 273.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 285.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 289.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 301.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 306.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 318.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 322.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 334.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 339.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 351.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 355.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 367.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 372.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 384.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 388.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 400.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 405.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 417.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 421.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 433.9 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 438.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 450.4 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 474.3 | – | – | – | 0 | olaydan sonra çıkarım yapılan pencere yok (sessizlik); karar gözlenemedi |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | edge | air_conditioner | 10 | 0.0 | 0.0–27.8 | 0 | 134 | 0.0 | 0.0 | 1.5 |
| S01 | edge | car_horn | 10 | 20.0 | 5.7–51.0 | 0 | 51 | 35.3 | 25.5 | 37.3 |
| S01 | edge | children_playing | 10 | 70.0 | 39.7–89.2 | 0 | 130 | 50.0 | 48.5 | 4.6 |
| S01 | edge | dog_bark | 10 | 80.0 | 49.0–94.3 | 0 | 76 | 63.2 | 61.8 | 2.6 |
| S01 | edge | drilling | 10 | 100.0 | 72.2–100.0 | 0 | 99 | 99.0 | 98.0 | 1.0 |
| S01 | edge | engine_idling | 10 | 0.0 | 0.0–27.8 | 0 | 119 | 0.8 | 0.0 | 8.4 |
| S01 | edge | gun_shot | 10 | 0.0 | 0.0–27.8 | 0 | 23 | 0.0 | 0.0 | 0.0 |
| S01 | edge | jackhammer | 10 | 60.0 | 31.3–83.2 | 0 | 111 | 72.1 | 67.6 | 5.4 |
| S01 | edge | siren | 10 | 30.0 | 10.8–60.3 | 0 | 98 | 27.6 | 22.4 | 23.5 |
| S01 | edge | street_music | 10 | 40.0 | 16.8–68.7 | 0 | 134 | 41.8 | 35.1 | 20.1 |
| S01 | edge | ALL | 100 | 40.0 | 30.9–49.8 | 0 | 975 | 40.3 | 37.3 | 9.8 |

## Uyarılar

- S01: akımın işareti oturum içinde değişiyor (satırların %4'i pozitif); telefon şarja bağlı olabilir, tüketim sayısı temsilî değildir.

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, sessions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
