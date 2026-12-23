# Log analizi özeti

Girdi: inference_log_1797757610961.csv; 1 oturum, 1912 pencere (1547 çıkarım, 365 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| edge | edge | 1547 | 76.1 | 50 | 199 | 76.6 | 59.7 | 3.42 (cihaz) | 0.0 | 12.9 | 0 / 0 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 12:06:51 | edge | 477.8 | 1912 | 365 (%19) | edge: 1547, 50 | – | – / – | 6.8 / 76.4 | 38.28 | 288 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_1797757610961.csv: akım birimi uA, tüketim işareti negatif — loglardan (batarya düşerken baskın işaret).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | – | – | edge | 0 | 1547 | %100.0 | – |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): -64 ms, elle verildi.
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S01 | netem_delay_ms 0 | 474.5 | – | – | – | 0 | olaydan sonra çıkarım yapılan pencere yok (sessizlik); karar gözlenemedi |

## Saha doğruluğu (çalma programı)

Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson (kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).

| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | edge | air_conditioner | 10 | 0.0 | 0.0–27.8 | 0 | 131 | 0.0 | 0.0 | 18.3 |
| S01 | edge | car_horn | 10 | 40.0 | 16.8–68.7 | 0 | 52 | 51.9 | 44.2 | 9.6 |
| S01 | edge | children_playing | 10 | 70.0 | 39.7–89.2 | 0 | 121 | 63.6 | 60.3 | 7.4 |
| S01 | edge | dog_bark | 10 | 70.0 | 39.7–89.2 | 0 | 74 | 59.5 | 54.1 | 21.6 |
| S01 | edge | drilling | 10 | 80.0 | 49.0–94.3 | 0 | 102 | 91.2 | 88.2 | 2.9 |
| S01 | edge | engine_idling | 10 | 0.0 | 0.0–27.8 | 0 | 117 | 0.0 | 0.0 | 16.2 |
| S01 | edge | gun_shot | 10 | 0.0 | 0.0–27.8 | 0 | 24 | 4.2 | 0.0 | 25.0 |
| S01 | edge | jackhammer | 10 | 70.0 | 39.7–89.2 | 0 | 109 | 76.1 | 75.2 | 11.0 |
| S01 | edge | siren | 10 | 40.0 | 16.8–68.7 | 1 | 89 | 40.4 | 31.5 | 19.1 |
| S01 | edge | street_music | 10 | 70.0 | 39.7–89.2 | 0 | 134 | 59.7 | 57.5 | 12.7 |
| S01 | edge | ALL | 100 | 44.0 | 34.7–53.8 | 1 | 953 | 46.3 | 43.3 | 13.4 |

## Uyarılar

- S01: akımın işareti oturum içinde değişiyor (satırların %5'i pozitif); telefon şarja bağlı olabilir, tüketim sayısı temsilî değildir.

## Dosyalar

Tablolar: decisions.csv, event_response.csv, field_accuracy.csv, field_clips.csv, field_sessions.csv, latency_by_path.csv, sessions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
