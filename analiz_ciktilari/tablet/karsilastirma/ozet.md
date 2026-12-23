# İki cihazın karşılaştırması (7.4)

- A: Redmi 13C — Edge `olcum_loglari/2026-12-17_rtt_esigi/edge_1797533508787`, Cloud `olcum_loglari/2026-12-19_rtt_esigi/cloud_1797680905420`, yük `analiz_ciktilari/cpu_esigi/2026-12-20`
- B: Galaxy Tab S6 Lite — Edge `olcum_loglari/2026-12-21_tablet_rtt_esigi/edge_1797876094530`, Cloud `olcum_loglari/2026-12-21_tablet_rtt_esigi/cloud_1797876647824`, yük `analiz_ciktilari/tablet/cpu_esigi`

## Yüksüz gecikme ve kesişme

| | Redmi 13C | Galaxy Tab S6 Lite |
|---|---|---|
| Edge gecikmesi, ortanca / %95 (ms) | 32 / 39 (n=1567) | 41 / 82 (n=1613) |
| Edge: Mel / model, ortanca (ms) | 24 / 2 | 31 / 3 |
| Cloud, gecikme eklenmeden, ortanca / %95 (ms) | 51 / 67 | 57 / 70 |
| İsteğin gidiş-dönüşü, gecikme eklenmeden (ms) | 19 | 23 |
| Edge − Cloud, gecikme eklenmeden (ms) | −19 | −16 |
| Uyum: cloud gecikmesi = a + b × gidiş-dönüş | 32,7 + 0,999 × (en büyük sapma 2,1 ms) | 35,1 + 0,997 × (en büyük sapma 2,4 ms) |
| Kesişme (gidiş-dönüş, ms) | −1 — ölçülen aralığın dışında | 6 — ölçülen aralığın dışında |
| 150 ms gidiş-dönüşte cloud gecikmesi (uyum, ms) | 183 | 185 |
| Cloud'un 250 ms'ye yetişemediği gidiş-dönüş (ara değer / uyum, ms) | 218 / 218 | 217 / 215 |
| Cihaza düşen cloud isteği | 0 / 1582 | 0 / 1607 |

## Gecikme düzeyleri

| Düzey (ms) | Redmi 13C: gidiş-dönüş | /ping RTT (7.1) | Cloud ortanca | %95 | kuyruk %95 | Galaxy Tab S6 Lite: gidiş-dönüş | Cloud ortanca | %95 | kuyruk %95 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 19 | 8 | 51 | 67 | 4 | 23 | 57 | 70 | 4 |
| 25 | 51 | 40 | 84 | 100 | 4 | 53 | 88 | 107 | 4 |
| 50 | 71 | 70 | 104 | 121 | 4 | 77 | 112 | 143 | 416 |
| 75 | 96 | 89 | 127 | 149 | 4 | 100 | 135 | 150 | 8 |
| 100 | 127 | 115 | 162 | 217 | 14 | 130 | 167 | 202 | 35 |
| 150 | 204 | 165 | 236 | 264 | 136 | 209 | 242 | 270 | 431 |
| 200 | 260 | 212 | 292 | 382 | 1042 | 262 | 296 | 316 | 1430 |
| 300 | 372 | 351 | 406 | 499 | 3748 | 361 | 396 | 420 | 3825 |
| 400 | 500 | 454 | 532 | 574 | 5664 | 507 | 541 | 651 | 6206 |

## Yük altında (ortanca gecikme, ms; baskı %)

| İş parçacığı | Redmi 13C: Edge | Cloud + ham ses | Edge − ham ses [%95 GA] | Edge kaydında baskı | Galaxy Tab S6 Lite: Edge | Cloud + ham ses | Edge − ham ses [%95 GA] | Edge kaydında baskı |
|---|---|---|---|---|---|---|---|---|
| 0 | 32 | 56 | −24 [−29 … −22] | 1 | 41 | 57 | −16 [−18 … −12] | 1 |
| 1 | 32 | 59 | −27 [−30 … −22] | 2 | 37 | 52 | −15 [−17 … −11] | 0 |
| 2 | 53 | 52 | 1 [−4 … 4] | 2 | 39 | 53 | −14 [−17 … −11] | 0 |
| 4 | 60 | 55 | 5 [0 … 9] | 6 | 140 | 54 | 86 [84 … 90] | 1 |
| 6 | 78 | 57 | 21 [14 … 25] | 14 | 111 | 56 | 55 [36 … 80] | 21 |
| 8 | 97 | 67 | 30 [15 … 42] | 43 | 78 | 49 | 30 [20 … 55] | 40 |
| 12 | 134 | 76 | 58 [45 … 72] | 57 | 109 | 48 | 61 [52 … 97] | 53 |
| 16 | 132 | 76 | 56 [40 … 84] | 62 | 136 | 52 | 84 [68 … 120] | 65 |
| 32 | 155 | 82 | 73 [45 … 92] | 83 | 286 | 49 | 237 [185 … 404] | 84 |

- Redmi 13C: ham ses yolunun açıkça hızlı olduğu ilk düzey 6 iş parçacığı (Edge kaydında baskı %14); Edge'in açıkça hızlı olduğu son düzey 1; baskı ortancasının %80'i geçtiği düzeyler: [32].
- Galaxy Tab S6 Lite: ham ses yolunun açıkça hızlı olduğu ilk düzey 4 iş parçacığı (Edge kaydında baskı %1); Edge'in açıkça hızlı olduğu son düzey 2; baskı ortancasının %80'i geçtiği düzeyler: [32].

## Saha doğruluğu (cihazlar arasında karşılaştırılmaz)

| Cihaz | Kayıt grubu | Mod | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere doğruluğu |
|---|---|---|---|---|---|---|---|
| Redmi 13C | gecikme | edge | 100 | %44 | 35–54 | 1 | %43,6 |
| Redmi 13C | gecikme | cloud | 100 | %57 | 47–66 | 1 | %52,5 |
| Redmi 13C | yük | edge | 100 | %44 | 35–54 | 1 | %46,3 |
| Redmi 13C | yük | cloud | 100 | %49 | 39–59 | 1 | %47,8 |
| Galaxy Tab S6 Lite | gecikme | edge | 100 | %40 | 31–50 | 0 | %40,3 |
| Galaxy Tab S6 Lite | gecikme | cloud | 100 | %53 | 43–62 | 0 | %51,0 |
| Galaxy Tab S6 Lite | yük | edge | 100 | %42 | 33–52 | 0 | %40,8 |
| Galaxy Tab S6 Lite | yük | cloud | 100 | %54 | 44–63 | 0 | %50,8 |
| – | sayısal | cloud | 100 | %86 | 78–91 | 0 | %82,8 |
| – | sayısal | edge | 100 | %77 | 68–84 | 0 | %69,8 |

Dosyalar: rtt_duzeyleri.csv, kesisim.json, cpu_duzeyleri.csv, saha_dogrulugu.csv, fig_cihazlar.png, fig_cihazlar.pdf.
Şekil: renk yolu (mavi Edge, turuncu Cloud), çizgi cihazı gösterir (düz A, kesikli ve içi boş B); altta çubuklar tekrar ortancalarının aralığı.
