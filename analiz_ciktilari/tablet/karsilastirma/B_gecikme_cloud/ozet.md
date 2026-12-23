# Log analizi özeti

Girdi: inference_log_1797876647824.csv; 1 oturum, 1898 pencere (1607 çıkarım, 291 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cloud | cloud_raw | 1607 | 144.2 | 96 | 409 | 119.8 | 0.0 | 24.66 (sunucu) | 140.6 | 3.6 | 32000 / 407 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 21:10:48 | cloud | 474.2 | 1898 | 291 (%15) | cloud_raw: 1607, 96 | – | – / – | 1.2 / 2.7 | 59.09 | 449 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797876647824.csv: akım birimi mA, tüketim işareti negatif — loglardan (batarya düşerken baskın işaret).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | – | – | cloud_raw | 0 | 1607 | %100.0 | – |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): 457 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 300 | 15.2 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 22.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 26.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 38.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 43.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 55.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 59.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 71.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 76.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 88.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 92.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 104.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 109.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 121.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 125.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 137.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 142.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 154.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 158.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 170.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 175.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 187.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 191.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 203.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 208.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 220.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 224.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 236.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 241.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 253.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 257.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 269.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 274.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 286.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 290.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 302.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 25 | 307.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 319.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 75 | 323.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 335.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 200 | 340.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 352.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 356.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 368.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 300 | 373.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 385.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 100 | 389.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 401.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 150 | 406.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 418.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 400 | 422.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 434.6 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 50 | 439.1 | – | – | – | 0 | yol değişmedi |
| S01 | netem_delay_ms 0 | 451.1 | – | – | – | 0 | yol değişmedi |

## Sunucu eşleşmesi

| Oturum | Telefon cloud isteği | Eşleşen | Sunucu çıkarım medyan (ms) | Sunucu işleyici medyan (ms) | Yapay gecikme medyan (ms) | Ağ − sunucu medyan (ms) | Saat farkı tahmini (ms) |
|---|---|---|---|---|---|---|---|
| S01 | 1607 | 1607 | 23.80 | 30.28 | 29.8 | 23.6 | 464 |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | cloud | air_conditioner | 10 | 0.0 | 0.0–27.8 | 0 | 133 | 0.0 | 0.0 | 4.5 |
| S01 | cloud | car_horn | 10 | 50.0 | 23.7–76.3 | 0 | 49 | 53.1 | 57.1 | 6.1 |
| S01 | cloud | children_playing | 10 | 80.0 | 49.0–94.3 | 0 | 131 | 77.1 | 75.6 | 4.6 |
| S01 | cloud | dog_bark | 10 | 80.0 | 49.0–94.3 | 0 | 74 | 71.6 | 64.9 | 4.1 |
| S01 | cloud | drilling | 10 | 100.0 | 72.2–100.0 | 0 | 99 | 100.0 | 100.0 | 0.0 |
| S01 | cloud | engine_idling | 10 | 10.0 | 1.8–40.4 | 0 | 118 | 4.2 | 2.5 | 14.4 |
| S01 | cloud | gun_shot | 10 | 40.0 | 16.8–68.7 | 0 | 24 | 41.7 | 33.3 | 29.2 |
| S01 | cloud | jackhammer | 10 | 80.0 | 49.0–94.3 | 0 | 112 | 82.1 | 85.7 | 4.5 |
| S01 | cloud | siren | 10 | 30.0 | 10.8–60.3 | 0 | 98 | 45.9 | 40.8 | 11.2 |
| S01 | cloud | street_music | 10 | 60.0 | 31.3–83.2 | 0 | 132 | 48.5 | 47.7 | 9.8 |
| S01 | cloud | ALL | 100 | 53.0 | 43.3–62.5 | 0 | 970 | 51.0 | 49.9 | 7.3 |

## Uyarılar

- S01 / program_20261221_211051: kuyruk süresi uzun (%95 3899 ms); ses kaybı olabilir, eşleme güvenilmez.

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, server_match.csv, sessions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
