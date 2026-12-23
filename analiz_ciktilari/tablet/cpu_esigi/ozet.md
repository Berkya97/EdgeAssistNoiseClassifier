# CPU eşiği (7.2): yük altında yolların gecikmesi

Her basamağın ilk 4,0 sn'si atıldı. Gecikme: ortanca [tekrar ortancalarının en küçüğü–en büyüğü], ms. Baskı: o kayıtta ölçülen CPU baskısının ortancası, %.

Tekrar / n: hesaba giren basamak sayısı ve bu basamaklardaki çıkarım sayısı.

| İş parçacığı | Edge: gecikme | baskı | tekrar / n | Cloud, ham ses: gecikme | baskı | tekrar / n |
|---|---|---|---|---|---|---|
| 0 | 41 [40–43] | 1 | 3 / 84 | 57 [54–58] | 1 | 3 / 89 |
| 1 | 37 [37–37] | 0 | 3 / 82 | 52 [48–54] | 1 | 3 / 85 |
| 2 | 39 [38–41] | 0 | 3 / 84 | 53 [52–56] | 1 | 3 / 85 |
| 4 | 140 [139–141] | 1 | 3 / 76 | 54 [50–56] | 1 | 3 / 80 |
| 6 | 111 [104–117] | 21 | 3 / 85 | 56 [55–60] | 27 | 3 / 82 |
| 8 | 78 [75–98] | 40 | 3 / 80 | 49 [47–55] | 44 | 3 / 84 |
| 12 | 109 [103–137] | 53 | 3 / 77 | 48 [47–50] | 56 | 3 / 81 |
| 16 | 136 [129–166] | 65 | 3 / 85 | 52 [52–54] | 65 | 3 / 86 |
| 32 | 286 [267–426] | 84 | 3 / 61 | 49 [49–50] | 80 | 3 / 88 |

## Edge ile karşılaştırma

Fark = Edge − diğer yol (ms); pozitifse Edge daha yavaş. %95 güven aralığı basamak bloklu bootstrap ile.

| Diğer yol | İş parçacığı | Fark (ms) | %95 GA | Sonuç | Tekrarlar ayrık mı | Edge kaydında baskı (%) |
|---|---|---|---|---|---|---|
| Cloud, ham ses | 0 | −16,0 | −18,0 … −12,0 | Edge hızlı | evet | 1 |
| Cloud, ham ses | 1 | −15,0 | −17,0 … −11,0 | Edge hızlı | evet | 0 |
| Cloud, ham ses | 2 | −14,0 | −17,0 … −11,0 | Edge hızlı | evet | 0 |
| Cloud, ham ses | 4 | 86,0 | 83,5 … 90,0 | diğer yol hızlı | evet | 1 |
| Cloud, ham ses | 6 | 55,0 | 36,0 … 80,0 | diğer yol hızlı | evet | 21 |
| Cloud, ham ses | 8 | 29,5 | 20,0 … 55,0 | diğer yol hızlı | evet | 40 |
| Cloud, ham ses | 12 | 61,0 | 51,5 … 97,0 | diğer yol hızlı | evet | 53 |
| Cloud, ham ses | 16 | 84,0 | 68,0 … 120,0 | diğer yol hızlı | evet | 65 |
| Cloud, ham ses | 32 | 237,0 | 185,0 … 404,0 | diğer yol hızlı | evet | 84 |

## Ölçülen baskıya göre (pencere bazında)

Pencereler kendi satırlarındaki baskıya göre dilimlendi. 'Düzey ortancaları' o dilime düşen yük düzeylerinin gecikme ortancalarının aralığıdır: aynı baskı okumasının hangi gecikmelere karşılık gelebildiğini gösterir.

| Kayıt | Baskı (%) | n | Gecikme, ortanca (ms) | Düzey ortancaları (ms) | Dilime düşen düzeyler |
|---|---|---|---|---|---|
| Edge | 0–10 | 328 | 40 | 37–140 | 0/1/2/4/6 |
| Edge | 10–20 | 33 | 125 | 125–125 | 6 |
| Edge | 20–30 | 57 | 104 | 72–105 | 6/8 |
| Edge | 30–40 | 30 | 77 | 77–77 | 8 |
| Edge | 40–50 | 65 | 101 | 92–130 | 8/12 |
| Edge | 50–60 | 62 | 116 | 107–276 | 12/16 |
| Edge | 60–70 | 78 | 134 | 134–134 | 16 |
| Edge | 70–80 | 8 | 520 | 520–520 | 32 |
| Edge | 80–90 | 46 | 269 | 269–269 | 32 |
| Edge | 90–100 | 7 | 254 | 254–254 | 32 |
| Cloud, ham ses | 0–10 | 339 | 54 | 52–57 | 0/1/2/4 |
| Cloud, ham ses | 10–20 | 5 | 56 | 56–56 | 6 |
| Cloud, ham ses | 20–30 | 58 | 56 | 56–56 | 6 |
| Cloud, ham ses | 30–40 | 36 | 53 | 49–56 | 6/8 |
| Cloud, ham ses | 40–50 | 80 | 50 | 49–51 | 8/12 |
| Cloud, ham ses | 50–60 | 70 | 48 | 48–54 | 12/16 |
| Cloud, ham ses | 60–70 | 84 | 52 | 52–52 | 16 |
| Cloud, ham ses | 70–80 | 48 | 50 | 50–50 | 32 |
| Cloud, ham ses | 80–90 | 40 | 49 | 49–49 | 32 |

## Kayıtlar

| Kayıt | Klasör | Satır | Kayıp pencere | En uzun kuyruk (ms) | Cihaza düşen | Geçiş gecikmesi, en çok (ms) | Sıcaklık (°C) |
|---|---|---|---|---|---|---|---|
| Edge | `olcum_loglari/2026-12-21_tablet_cpu_esigi/edge_1797877188337` | 1917 | 0 | 5502 | 0 | 162 | 26 → 26 |
| Cloud, ham ses | `olcum_loglari/2026-12-21_tablet_cpu_esigi/cloud_1797877741065` | 1918 | 0 | 634 | 0 | 94 | 26 → 27 |

Şekil: `fig_cpu_esigi.png`, `fig_cpu_esigi.pdf`
