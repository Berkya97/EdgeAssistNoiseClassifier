# RTT eşiği ölçümü

Kayıtlar: edge `olcum_loglari/2026-12-17_rtt_esigi/edge_1797533508787` (1992 pencere); cloud `olcum_loglari/2026-12-19_rtt_esigi/cloud_1797680905420` (1929 pencere); adaptive `olcum_loglari/2026-12-19_rtt_esigi/adaptive_1797681483308` (1913 pencere).

## Gecikme düzeyleri

| Düzey (ms) | Uygulanan (ms) | RTT medyan (ms) | Cloud n | Cloud medyan (ms) | Cloud %95 (ms) | Cloud kuyruk medyan / %95 (ms) | Edge medyan (ms) | Adaptive medyan (ms) | Adaptive cloud payı |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0.0 | 8 (n=18) | 124 | 51 | 67 | 3 / 4 | 32 | 49 | %100 |
| 25 | 31.4 | 40 (n=17) | 105 | 84 | 100 | 3 / 4 | 32 | 85 | %100 |
| 50 | 53.2 | 70 (n=18) | 122 | 104 | 121 | 2 / 4 | 32 | 108 | %100 |
| 75 | 77.3 | 89 (n=16) | 107 | 127 | 149 | 3 / 4 | 32 | 132 | %100 |
| 100 | 105.1 | 115 (n=16) | 141 | 162 | 217 | 3 / 14 | 32 | 157 | %94 |
| 150 | 154.0 | 165 (n=17) | 123 | 236 | 264 | 33 / 136 | 32 | 41 | %28 |
| 200 | 200.0 | 212 (n=16) | 106 | 292 | 382 | 350 / 1042 | 32 | 34 | %8 |
| 300 | 308.7 | 351 (n=15) | 81 | 406 | 499 | 2118 / 3748 | 32 | 34 | %6 |
| 400 | 405.0 | 454 (n=15) | 65 | 532 | 574 | 3003 / 5664 | 32 | 34 | %3 |

## Kesişme

- Edge: medyan 32 ms, %95 39 ms (n=1567); yapay gecikmeden etkilenmez.
- Cloud, gecikme eklenmeden: medyan 51 ms (RTT medyanı 8 ms).
- Doğrusal uyum (düzey medyanları): cloud gecikmesi = 40.8 + 1.082 × RTT; en büyük sapma 21.3 ms.
- Edge ile cloud'un kesiştiği RTT: -8 ms — **ölçülen aralığın dışında**: cloud hiçbir düzeyde edge'den hızlı değil.
- Cloud'un pencere adımına (250 ms) yetişemediği RTT: 177 ms (düzeyler arası doğrusal ara değer; uyumdan 193 ms). Bunun üstünde istekler birikir.
- 150 ms eşiğinde cloud gecikmesi (uyumdan): 203 ms.

## Saha doğruluğu

Kayıt kararı: pencerelerin ham tahminlerinde çoğunluk; kararsız kayıt yanlış sayılır. Sayısal: aynı kayıtların hoparlörsüz, dosyadan hesaplanan sonucu (Fold 10 test olasılıkları, aynı karar kuralı).

| Mod | Kaynak | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu |
|---|---|---|---|---|---|---|---|
| edge | saha | 100 | %44.0 | 34.7–53.8 | 1 | 950 | %43.6 |
| cloud | saha | 100 | %57.0 | 47.2–66.3 | 1 | 957 | %52.5 |
| adaptive | saha | 100 | %53.0 | 43.3–62.5 | 1 | 942 | %50.2 |
| cloud | sayısal | 100 | %86.0 | 77.9–91.5 | 0 | 536 | %82.8 |
| edge | sayısal | 100 | %77.0 | 67.8–84.2 | 0 | 536 | %69.8 |

Dosyalar: gecikme_duzeyleri.csv, kesisim.json, adaptive_yollar.csv, saha_dogrulugu.csv, fig_rtt_esigi.png, fig_rtt_esigi.pdf; her kaydın ayrıntısı alt klasörlerde (analyze_logs.py çıktısı).
Şekil: noktalar düzey medyanı, çubuklar %25–%75; mavi bant edge'in %25–%75 aralığı.
