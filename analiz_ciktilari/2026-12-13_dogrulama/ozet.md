# Log analizi özeti

Girdi: inference_log_20261213_122913.csv; 3 oturum, 1915 pencere (922 çıkarım, 993 sessiz).

## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)

| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |
|---|---|---|---|---|---|---|---|---|---|---|---|
| adaptive | cloud | 787 | 59.1 | 54 | 80 | 24.0 | 26.9 | 0.48 (sunucu) | 29.9 | 2.2 | 20634 / 70 bayt |
| adaptive | edge | 135 | 38.2 | 34 | 53 | 14.6 | 27.2 | 3.30 (cihaz) | 0.0 | 7.7 | 0 / 0 bayt |

Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım).
Karar süresi (tüm kararlar, n=922): medyan 12 µs, %95 18 µs, en yüksek 166 µs.

## Oturumlar

| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 12:36:26 | adaptive | 118.5 | 476 | 269 (%57) | cloud: 207, 53 | 16 | 11 / 31 | 1.9 / 4.6 | 20.27 | 616 |
| S02 | 12:39:57 | adaptive | 218.3 | 874 | 723 (%83) | cloud: 132, 53; edge: 19, 41 | 10 | 14 / 206 | 1.8 / 10.3 | 39.00 | 643 |
| S03 | 12:49:12 | adaptive | 141.1 | 565 | 1 (%0) | cloud: 448, 55; edge: 116, 34 | 11 | 10 / 227 | 2.1 / 5.5 | 23.15 | 591 |

Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim).
- inference_log_20261213_122913.csv: akım birimi uA, tüketim işareti negatif — loglardan (batarya düşerken baskın işaret).

## Karar ve gerekçe dağılımı

| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |
|---|---|---|---|---|---|---|---|
| S01 | cloud | default | cloud | 0 | 207 | %100.0 | 16 |
| S02 | cloud | default | cloud | 0 | 132 | %87.4 | 10 |
| S02 | edge | rtt_unavailable | edge | 0 | 19 | %12.6 | 10 |
| S03 | cloud | default | cloud | 0 | 448 | %79.4 | 11 |
| S03 | edge | rtt_high | edge | 0 | 116 | %20.6 | 11 |

## Yol değişimleri

Loglardan çıkarılır; olay dosyası gerekmez. Son sütun: RTT'nin yeni durumunu gösteren ilk ping örneğinden (RTT yoksa RTT'siz ilk satırdan) yeni yoldaki ilk pencerenin loglanmasına kadar geçen süre. Arada sessiz pencere varsa bu süre kararın değil, sesin geri gelmesinin süresidir.

| Oturum | Zaman (sn) | Değişim | Gerekçe | RTT (ms) | RTT değişiminden yeni yola (ms) | Arada sessiz pencere |
|---|---|---|---|---|---|---|
| S02 | 147.2 | cloud → edge | rtt_unavailable | – | 9934 | 69 |
| S02 | 189.5 | edge → cloud | default | 10 | 6171 | 151 |
| S03 | 70.4 | cloud → edge | rtt_high | 209 | 159 | 0 |
| S03 | 99.3 | edge → cloud | default | 12 | 161 | 0 |

## Olaylardan sonra tepki süresi

Saat farkı (telefon − bilgisayar): -595 ms, sunucu eşleşmesinden tahmin edildi (gidiş ve dönüş süreleri eşit varsayılarak; birkaç ms yanılabilir).
Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.

| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |
|---|---|---|---|---|---|---|---|
| S02 | netem_delay_ms 200 | 82.9 | 1920 (normal → yuksek) | – | – | 0 | olaydan sonra çıkarım yapılan pencere yok (sessizlik); karar gözlenemedi |
| S02 | netem_delay_ms 0 | 112.9 | 381 (yuksek → normal) | – | – | 0 | olaydan önceki 30 sn'de çıkarım yok; önceki yol bilinmiyor |
| S02 | server_stop | 134.1 | 3150 (normal → yok) | 13067 | cloud → edge (rtt_unavailable) | 0 | arada sessizlik var; süre kararın değil, ilk sesli pencerenin zamanıdır |
| S02 | server_up | 181.4 | 2163 (yok → normal) | 8127 | edge → cloud (default) | 0 | arada sessizlik var; süre kararın değil, ilk sesli pencerenin zamanıdır |
| S03 | netem_delay_ms 200 | 68.5 | 1852 (normal → yuksek) | 1852 | cloud → edge (rtt_high) | 7 (259) |  |
| S03 | netem_delay_ms 0 | 98.6 | 619 (yuksek → normal) | 619 | edge → cloud (default) | 2 (34) |  |

## Sunucu eşleşmesi

| Oturum | Telefon cloud isteği | Eşleşen | Sunucu çıkarım medyan (ms) | Sunucu işleyici medyan (ms) | Yapay gecikme medyan (ms) | Ağ − sunucu medyan (ms) | Saat farkı tahmini (ms) |
|---|---|---|---|---|---|---|---|
| S01 | 207 | 207 | 0.32 | 0.45 | 0.0 | 26.0 | -595 |
| S02 | 132 | 132 | 0.30 | 0.42 | 0.0 | 22.5 | -595 |
| S03 | 448 | 448 | 0.34 | 0.51 | 0.0 | 23.6 | -596 |

## Uyarılar

- S03: özet 567 pencere sayıyor, logda 565 satır var.

## Dosyalar

Tablolar: decisions.csv, event_response.csv, latency_by_path.csv, server_match.csv, sessions.csv, transitions.csv.

Şekiller (PNG ve PDF, 84 mm genişlik): fig_latency_breakdown, fig_latency_by_path, fig_timeline_S01, fig_timeline_S02, fig_timeline_S03.
- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; uç değerler çizilmez.
- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.
- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar üst kenara çizilir.
