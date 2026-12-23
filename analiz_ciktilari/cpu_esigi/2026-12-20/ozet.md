# CPU eşiği (7.2): yük altında yolların gecikmesi

Her basamağın ilk 4,0 sn'si atıldı. Gecikme: ortanca [tekrar ortancalarının en küçüğü–en büyüğü], ms. Baskı: o kayıtta ölçülen CPU baskısının ortancası, %.

Tekrar / n: hesaba giren basamak sayısı ve bu basamaklardaki çıkarım sayısı.

| İş parçacığı | Edge: gecikme | baskı | tekrar / n | Cloud, ham ses: gecikme | baskı | tekrar / n | Cloud, Mel: gecikme | baskı | tekrar / n |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 32 [32–32] | 1 | 3 / 82 | 56 [54–61] | 2 | 3 / 83 | 50 [48–50] | 1 | 3 / 81 |
| 1 | 32 [32–32] | 2 | 3 / 78 | 59 [54–62] | 2 | 3 / 77 | 50 [48–53] | 2 | 3 / 78 |
| 2 | 53 [50–53] | 2 | 3 / 81 | 52 [49–54] | 4 | 3 / 80 | 72 [70–73] | 3 | 3 / 80 |
| 4 | 60 [59–60] | 6 | 3 / 69 | 55 [53–60] | 7 | 3 / 70 | 81 [78–86] | 4 | 3 / 71 |
| 6 | 78 [75–79] | 14 | 3 / 84 | 57 [55–59] | 11 | 3 / 83 | 100 [92–114] | 14 | 3 / 81 |
| 8 | 97 [95–104] | 43 | 3 / 79 | 67 [64–82] | 38 | 3 / 80 | 125 [122–130] | 40 | 3 / 79 |
| 12 | 134 [134–136] | 57 | 3 / 74 | 76 [69–89] | 46 | 3 / 71 | 169 [153–184] | 61 | 3 / 71 |
| 16 | 132 [121–156] | 62 | 3 / 75 | 76 [71–86] | 57 | 3 / 79 | 198 [175–240] | 60 | 3 / 75 |
| 32 | 155 [150–159] | 83 | 3 / 77 | 82 [77–90] | 76 | 3 / 79 | 237 [201–269] | 73 | 3 / 73 |

## Edge ile karşılaştırma

Fark = Edge − diğer yol (ms); pozitifse Edge daha yavaş. %95 güven aralığı basamak bloklu bootstrap ile.

| Diğer yol | İş parçacığı | Fark (ms) | %95 GA | Sonuç | Tekrarlar ayrık mı | Edge kaydında baskı (%) |
|---|---|---|---|---|---|---|
| Cloud, ham ses | 0 | −24,0 | −29,0 … −22,0 | Edge hızlı | evet | 1 |
| Cloud, ham ses | 1 | −27,0 | −30,0 … −22,0 | Edge hızlı | evet | 2 |
| Cloud, ham ses | 2 | 1,0 | −4,0 … 4,0 | ayırt edilemiyor | hayır | 2 |
| Cloud, ham ses | 4 | 5,0 | 0,0 … 9,0 | ayırt edilemiyor | hayır | 6 |
| Cloud, ham ses | 6 | 21,0 | 14,5 … 25,0 | diğer yol hızlı | evet | 14 |
| Cloud, ham ses | 8 | 30,0 | 15,0 … 42,0 | diğer yol hızlı | evet | 43 |
| Cloud, ham ses | 12 | 58,0 | 45,0 … 72,0 | diğer yol hızlı | evet | 57 |
| Cloud, ham ses | 16 | 56,0 | 40,0 … 84,0 | diğer yol hızlı | evet | 62 |
| Cloud, ham ses | 32 | 73,0 | 45,0 … 92,0 | diğer yol hızlı | evet | 83 |
| Cloud, Mel | 0 | −18,0 | −19,0 … −15,5 | Edge hızlı | evet | 1 |
| Cloud, Mel | 1 | −18,0 | −22,0 … −16,0 | Edge hızlı | evet | 2 |
| Cloud, Mel | 2 | −18,5 | −23,0 … −16,0 | Edge hızlı | evet | 2 |
| Cloud, Mel | 4 | −21,0 | −27,0 … −17,0 | Edge hızlı | evet | 6 |
| Cloud, Mel | 6 | −22,0 | −35,0 … −13,0 | Edge hızlı | evet | 14 |
| Cloud, Mel | 8 | −28,0 | −40,5 … −11,0 | Edge hızlı | evet | 43 |
| Cloud, Mel | 12 | −35,0 | −61,0 … −13,0 | Edge hızlı | evet | 57 |
| Cloud, Mel | 16 | −66,0 | −115,0 … −22,0 | Edge hızlı | evet | 62 |
| Cloud, Mel | 32 | −82,0 | −142,0 … −27,0 | Edge hızlı | evet | 83 |

## Ölçülen baskıya göre (pencere bazında)

Pencereler kendi satırlarındaki baskıya göre dilimlendi. 'Düzey ortancaları' o dilime düşen yük düzeylerinin gecikme ortancalarının aralığıdır: aynı baskı okumasının hangi gecikmelere karşılık gelebildiğini gösterir.

| Kayıt | Baskı (%) | n | Gecikme, ortanca (ms) | Düzey ortancaları (ms) | Dilime düşen düzeyler |
|---|---|---|---|---|---|
| Edge | 0–10 | 314 | 42 | 32–76 | 0/1/2/4/6 |
| Edge | 10–20 | 80 | 78 | 78–78 | 6 |
| Edge | 20–30 | 9 | 95 | 95–95 | 8 |
| Edge | 30–40 | 24 | 96 | 96–96 | 8 |
| Edge | 40–50 | 44 | 122 | 105–139 | 8/12/16/32 |
| Edge | 50–60 | 95 | 120 | 102–132 | 8/12/16 |
| Edge | 60–70 | 62 | 134 | 93–163 | 12/16/32 |
| Edge | 70–80 | 19 | 156 | 112–228 | 12/16/32 |
| Edge | 80–90 | 52 | 157 | 157–157 | 32 |
| Cloud, ham ses | 0–10 | 331 | 55 | 52–59 | 0/1/2/4/6 |
| Cloud, ham ses | 10–20 | 62 | 57 | 57–57 | 6 |
| Cloud, ham ses | 20–30 | 1 | 104 | 104–104 | 12 |
| Cloud, ham ses | 30–40 | 73 | 69 | 66–108 | 8/12/16 |
| Cloud, ham ses | 40–50 | 79 | 75 | 68–78 | 8/12/16 |
| Cloud, ham ses | 50–60 | 42 | 79 | 76–92 | 12/16/32 |
| Cloud, ham ses | 60–70 | 35 | 75 | 75–75 | 16 |
| Cloud, ham ses | 70–80 | 61 | 82 | 70–87 | 8/12/32 |
| Cloud, ham ses | 80–90 | 18 | 74 | 74–74 | 32 |
| Cloud, Mel | 0–10 | 310 | 62 | 50–117 | 0/1/2/4/6 |
| Cloud, Mel | 10–20 | 71 | 94 | 50–96 | 0/4/6 |
| Cloud, Mel | 20–30 | 16 | 106 | 101–121 | 6/8 |
| Cloud, Mel | 30–40 | 29 | 123 | 123–123 | 8 |
| Cloud, Mel | 40–50 | 57 | 131 | 130–194 | 8/12/16/32 |
| Cloud, Mel | 50–60 | 59 | 177 | 130–200 | 8/12/16 |
| Cloud, Mel | 60–70 | 76 | 193 | 173–224 | 12/16/32 |
| Cloud, Mel | 70–80 | 52 | 254 | 169–263 | 12/16/32 |
| Cloud, Mel | 80–90 | 11 | 231 | 231–231 | 32 |
| Cloud, Mel | 90–100 | 8 | 175 | 175–175 | 32 |

## Kayıtlar

| Kayıt | Klasör | Satır | Kayıp pencere | En uzun kuyruk (ms) | Cihaza düşen | Geçiş gecikmesi, en çok (ms) | Sıcaklık (°C) |
|---|---|---|---|---|---|---|---|
| Edge | `olcum_loglari/2026-12-20_cpu_esigi/edge_1797757610961` | 1912 | 0 | 1055 | 0 | 40 | 29 → 32 |
| Cloud, ham ses | `olcum_loglari/2026-12-20_cpu_esigi/cloud_1797758243085` | 1916 | 0 | 659 | 0 | 68 | 31 → 34 |
| Cloud, Mel | `olcum_loglari/2026-12-20_cpu_esigi/cloud_1797756823010` | 1902 | 0 | 3210 | 0 | 64 | 24 → 30 |

Şekil: `fig_cpu_esigi.png`, `fig_cpu_esigi.pdf`
