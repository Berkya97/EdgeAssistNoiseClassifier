# Log analizi özeti

Girdi: inference_log_1797533508787.csv; 1 oturum, 1992 pencere (1567 çıkarım, 425 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| edge | edge | 1567 | 32.9 | 32 | 39 | 4.3 | 24.9 | 2.06 (cihaz) | 0.0 | 5.9 | 0 / 0 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 21:51:49 | edge | 497.8 | 1992 | 425 (%21) | edge: 1567, 32 | – | – / – | 1.8 / 8.7 | 27.19 | 197 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797533508787.csv: akım birimi uA, tüketim işareti negatif — varsayım (Android kuralı: negatif = tüketim).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | – | – | edge | 0 | 1567 | %100.0 | – |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): -599 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 300 | 10.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 22.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 26.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 38.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 43.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 55.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 59.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 71.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 76.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 88.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 92.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 104.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 109.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 121.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 125.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 137.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 142.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 154.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 158.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 170.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 175.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 187.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 191.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 203.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 208.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 220.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 224.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 236.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 241.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 253.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 257.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 269.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 274.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 286.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 290.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 302.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 307.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 319.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 323.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 335.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 340.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 352.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 356.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 368.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 373.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 385.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 389.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 401.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 406.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 418.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 422.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 434.8 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 439.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 451.3 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 475.3 | – | – | – | 0 | yol değişmedi |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | edge | air_conditioner | 10 | 10.0 | 1.8–40.4 | 0 | 132 | 4.5 | 0.0 | 54.5 |
| S01 | edge | car_horn | 10 | 40.0 | 16.8–68.7 | 0 | 48 | 52.1 | 52.1 | 10.4 |
| S01 | edge | children_playing | 10 | 70.0 | 39.7–89.2 | 0 | 122 | 67.2 | 64.8 | 11.5 |
| S01 | edge | dog_bark | 10 | 70.0 | 39.7–89.2 | 0 | 75 | 66.7 | 58.7 | 14.7 |
| S01 | edge | drilling | 10 | 90.0 | 59.6–98.2 | 0 | 100 | 95.0 | 96.0 | 1.0 |
| S01 | edge | engine_idling | 10 | 0.0 | 0.0–27.8 | 0 | 116 | 3.4 | 0.0 | 37.1 |
| S01 | edge | gun_shot | 10 | 0.0 | 0.0–27.8 | 0 | 25 | 0.0 | 0.0 | 32.0 |
| S01 | edge | jackhammer | 10 | 80.0 | 49.0–94.3 | 0 | 109 | 65.1 | 65.1 | 13.8 |
| S01 | edge | siren | 10 | 30.0 | 10.8–60.3 | 1 | 90 | 32.2 | 23.3 | 31.1 |
| S01 | edge | street_music | 10 | 50.0 | 23.7–76.3 | 0 | 133 | 39.1 | 33.8 | 27.8 |
| S01 | edge | ALL | 100 | 44.0 | 34.7–53.8 | 1 | 950 | 43.6 | 40.1 | 24.6 |

## Uyarılar

- S01: akımın işareti oturum içinde değişiyor (satırların %11'i pozitif); telefon şarja bağlı olabilir, tüketim sayısı temsilî değildir.

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, sessions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
