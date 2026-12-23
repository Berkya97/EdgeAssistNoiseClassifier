# Log analizi özeti

Girdi: inference_log_1797877188337.csv; 1 oturum, 1917 pencere (1606 çıkarım, 311 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| edge | edge | 1606 | 100.0 | 58 | 286 | 103.9 | 79.5 | 7.53 (cihaz) | 0.0 | 13.0 | 0 / 0 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 21:19:49 | edge | 479.0 | 1917 | 311 (%16) | edge: 1606, 58 | – | – / – | 2.5 / 76.9 | 100.99 | 759 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797877188337.csv: akım birimi mA, tüketim işareti negatif — loglardan (batarya düşerken baskın işaret).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | – | – | edge | 0 | 1606 | %100.0 | – |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): 455 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 0 | 474.6 | – | – | – | 0 | olaydan sonra çıkarım yapılan pencere yok (sessizlik); karar gözlenemedi |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | edge | air_conditioner | 10 | 0.0 | 0.0–27.8 | 0 | 130 | 0.0 | 0.0 | 0.8 |
| S01 | edge | car_horn | 10 | 20.0 | 5.7–51.0 | 0 | 51 | 33.3 | 27.5 | 31.4 |
| S01 | edge | children_playing | 10 | 60.0 | 31.3–83.2 | 0 | 128 | 46.9 | 44.5 | 11.7 |
| S01 | edge | dog_bark | 10 | 80.0 | 49.0–94.3 | 0 | 74 | 63.5 | 59.5 | 4.1 |
| S01 | edge | drilling | 10 | 100.0 | 72.2–100.0 | 0 | 101 | 100.0 | 99.0 | 1.0 |
| S01 | edge | engine_idling | 10 | 0.0 | 0.0–27.8 | 0 | 117 | 0.9 | 0.0 | 6.0 |
| S01 | edge | gun_shot | 10 | 0.0 | 0.0–27.8 | 0 | 27 | 0.0 | 0.0 | 7.4 |
| S01 | edge | jackhammer | 10 | 70.0 | 39.7–89.2 | 0 | 109 | 74.3 | 74.3 | 2.8 |
| S01 | edge | siren | 10 | 40.0 | 16.8–68.7 | 0 | 97 | 34.0 | 25.8 | 19.6 |
| S01 | edge | street_music | 10 | 50.0 | 23.7–76.3 | 0 | 131 | 41.2 | 29.8 | 34.4 |
| S01 | edge | ALL | 100 | 42.0 | 32.8–51.8 | 0 | 965 | 40.8 | 37.3 | 11.6 |

## Uyarılar

- S01 / program_20261221_211951: kuyruk süresi uzun (%95 1130 ms); ses kaybı olabilir, eşleme güvenilmez.

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, sessions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
