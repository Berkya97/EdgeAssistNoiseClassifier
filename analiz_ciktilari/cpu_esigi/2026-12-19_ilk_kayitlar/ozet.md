# CPU eşiği (7.2): yük altında yolların gecikmesi

Her basamağın ilk 4,0 sn'si atıldı. Gecikme: ortanca [tekrar ortancalarının en küçüğü–en büyüğü], ms. Baskı: o kayıtta ölçülen CPU baskısının ortancası, %.

Tekrar / n: hesaba giren basamak sayısı ve bu basamaklardaki çıkarım sayısı.

| İş parçacığı | Edge: gecikme | baskı | tekrar / n | Cloud, ham ses: gecikme | baskı | tekrar / n | Cloud, Mel: gecikme | baskı | tekrar / n |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 32 [31–33] | 2 | 2 / 59 | 56 [55–60] | 2 | 3 / 88 | 51 [48–55] | 3 | 2 / 53 |
| 1 | 32 [31–36] | 1 | 3 / 85 | 64 [63–64] | 2 | 2 / 55 | 51 [50–52] | 2 | 2 / 55 |
| 2 | 61 [50–82] | 9 | 2 / 59 | 58 [55–59] | 4 | 3 / 84 | 66 [66–66] | 4 | 1 / 30 |
| 4 | 59 [58–60] | 7 | 2 / 59 | 66 [64–69] | 11 | 3 / 79 | 84 [84–84] | 11 | 1 / 28 |
| 6 | 82 [76–86] | 36 | 3 / 82 | 71 [62–76] | 27 | 3 / 85 | 104 [104–104] | 22 | 1 / 28 |
| 8 | 119 [111–149] | 51 | 3 / 83 | 78 [76–87] | 54 | 3 / 81 | 132 [132–132] | 48 | 1 / 27 |
| 12 | 132 [132–132] | 63 | 2 / 57 | 77 [74–82] | 64 | 3 / 76 | 158 [158–158] | 55 | 1 / 26 |
| 16 | 173 [147–187] | 73 | 3 / 83 | 89 [75–94] | 61 | 3 / 85 | 178 [156–205] | 63 | 2 / 51 |
| 32 | 198 [182–222] | 77 | 3 / 75 | 89 [88–97] | 79 | 2 / 58 | 193 [192–199] | 79 | 2 / 49 |

## Edge ile karşılaştırma

Fark = Edge − diğer yol (ms); pozitifse Edge daha yavaş. %95 güven aralığı basamak bloklu bootstrap ile.

| Diğer yol | İş parçacığı | Fark (ms) | %95 GA | Sonuç | Tekrarlar ayrık mı | Edge kaydında baskı (%) |
|---|---|---|---|---|---|---|
| Cloud, ham ses | 0 | −24,5 | −28,0 … −21,0 | Edge hızlı | evet | 2 |
| Cloud, ham ses | 1 | −32,0 | −35,0 … −27,0 | Edge hızlı | evet | 1 |
| Cloud, ham ses | 2 | 3,0 | −8,5 … 29,0 | ayırt edilemiyor | hayır | 9 |
| Cloud, ham ses | 4 | −7,0 | −11,0 … −1,0 | Edge hızlı | evet | 7 |
| Cloud, ham ses | 6 | 10,5 | 0,5 … 22,5 | diğer yol hızlı | hayır | 36 |
| Cloud, ham ses | 8 | 41,0 | 28,0 … 68,5 | diğer yol hızlı | evet | 51 |
| Cloud, ham ses | 12 | 55,0 | 43,0 … 68,5 | diğer yol hızlı | evet | 63 |
| Cloud, ham ses | 16 | 84,0 | 51,0 … 115,0 | diğer yol hızlı | evet | 73 |
| Cloud, ham ses | 32 | 109,0 | 73,0 … 192,0 | diğer yol hızlı | evet | 77 |
| Cloud, Mel | 0 | −19,0 | −25,5 … −15,0 | Edge hızlı | evet | 2 |
| Cloud, Mel | 1 | −19,0 | −22,0 … −14,0 | Edge hızlı | evet | 1 |
| Cloud, Mel | 2 | −5,5 | −19,0 … 21,0 | ayırt edilemiyor | hayır | 9 |
| Cloud, Mel | 4 | −24,5 | −28,5 … −18,0 | Edge hızlı | evet | 7 |
| Cloud, Mel | 6 | −22,5 | −39,0 … −13,0 | Edge hızlı | evet | 36 |
| Cloud, Mel | 8 | −13,0 | −36,0 … 17,0 | ayırt edilemiyor | hayır | 51 |
| Cloud, Mel | 12 | −26,5 | −70,0 … −5,0 | Edge hızlı | evet | 63 |
| Cloud, Mel | 16 | −5,0 | −62,0 … 40,0 | ayırt edilemiyor | hayır | 73 |
| Cloud, Mel | 32 | 5,0 | −58,5 … 84,0 | ayırt edilemiyor | hayır | 77 |

## Ölçülen baskıya göre (pencere bazında)

Pencereler kendi satırlarındaki baskıya göre dilimlendi. 'Düzey ortancaları' o dilime düşen yük düzeylerinin gecikme ortancalarının aralığıdır: aynı baskı okumasının hangi gecikmelere karşılık gelebildiğini gösterir.

| Kayıt | Baskı (%) | n | Gecikme, ortanca (ms) | Düzey ortancaları (ms) | Dilime düşen düzeyler |
|---|---|---|---|---|---|
| Edge | 0–10 | 222 | 36 | 32–60 | 0/1/2/4 |
| Edge | 10–20 | 29 | 74 | 55–84 | 2/4/6 |
| Edge | 20–30 | 27 | 80 | 76–108 | 2/6/8 |
| Edge | 30–40 | 58 | 86 | 74–96 | 2/6/8 |
| Edge | 40–50 | 57 | 100 | 83–115 | 6/8/12 |
| Edge | 50–60 | 43 | 136 | 116–176 | 8/12/16/32 |
| Edge | 60–70 | 67 | 159 | 130–177 | 8/12/16/32 |
| Edge | 70–80 | 103 | 158 | 134–192 | 8/12/16/32 |
| Edge | 80–90 | 36 | 226 | 216–229 | 16/32 |
| Cloud, ham ses | 0–10 | 247 | 59 | 56–64 | 0/1/2/4 |
| Cloud, ham ses | 10–20 | 68 | 69 | 66–72 | 4/6 |
| Cloud, ham ses | 20–30 | 50 | 68 | 68–69 | 4/6 |
| Cloud, ham ses | 30–40 | 24 | 70 | 64–76 | 6/8 |
| Cloud, ham ses | 40–50 | 49 | 78 | 75–93 | 6/8/16 |
| Cloud, ham ses | 50–60 | 63 | 81 | 74–93 | 8/12/16 |
| Cloud, ham ses | 60–70 | 69 | 80 | 71–97 | 8/12/16/32 |
| Cloud, ham ses | 70–80 | 75 | 83 | 74–90 | 8/12/16/32 |
| Cloud, ham ses | 80–90 | 46 | 86 | 75–93 | 12/16/32 |
| Cloud, Mel | 0–10 | 144 | 55 | 50–86 | 0/1/2/4 |
| Cloud, Mel | 10–20 | 28 | 78 | 52–92 | 0/4/6 |
| Cloud, Mel | 20–30 | 22 | 106 | 106–106 | 6 |
| Cloud, Mel | 40–50 | 18 | 129 | 128–134 | 8/12 |
| Cloud, Mel | 50–60 | 42 | 167 | 142–205 | 8/12/16 |
| Cloud, Mel | 60–70 | 48 | 174 | 140–200 | 8/16/32 |
| Cloud, Mel | 70–80 | 25 | 163 | 163–231 | 16/32 |
| Cloud, Mel | 80–90 | 20 | 231 | 231–231 | 32 |

## Bozulan basamaklar (hesaba girmedi)

Basamak içinde mikrofonu sessize alınmış (rms tam 0), ağı olmayan ya da cloud isteği başarısız olan pencere var. Sayılar o basamaktaki pencere sayısıdır.

| Kayıt | Basamağın başı (sn) | İş parçacığı | Neden |
|---|---|---|---|
| Edge | 191,5 | 12 | ağ yok 5 |
| Edge | 208,0 | 0 | mikrofon sessiz 48, ağ yok 48 |
| Edge | 224,5 | 2 | mikrofon sessiz 48, ağ yok 48 |
| Edge | 241,0 | 4 | mikrofon sessiz 1 |
| Cloud, ham ses | 290,5 | 32 | ağ yok 3, cloud isteği başarısız 2 |
| Cloud, ham ses | 307,0 | 1 | mikrofon sessiz 57, cloud isteği başarısız 1 |
| Cloud, Mel | 59,5 | 6 | ağ yok 2, cloud isteği başarısız 2 |
| Cloud, Mel | 76,0 | 2 | ağ yok 2, cloud isteği başarısız 2 |
| Cloud, Mel | 92,5 | 8 | ağ yok 2, cloud isteği başarısız 2 |
| Cloud, Mel | 109,1 | 32 | mikrofon sessiz 36, ağ yok 37, cloud isteği başarısız 1 |
| Cloud, Mel | 125,5 | 12 | mikrofon sessiz 48, ağ yok 48 |
| Cloud, Mel | 142,0 | 4 | mikrofon sessiz 49, ağ yok 49 |
| Cloud, Mel | 158,5 | 1 | mikrofon sessiz 48, ağ yok 48 |
| Cloud, Mel | 175,0 | 16 | mikrofon sessiz 47, ağ yok 47 |
| Cloud, Mel | 191,5 | 12 | mikrofon sessiz 47, ağ yok 47 |
| Cloud, Mel | 208,0 | 0 | mikrofon sessiz 48, ağ yok 48 |
| Cloud, Mel | 224,5 | 2 | mikrofon sessiz 49, ağ yok 49 |
| Cloud, Mel | 241,0 | 4 | mikrofon sessiz 47, ağ yok 47 |
| Cloud, Mel | 257,5 | 6 | mikrofon sessiz 48, ağ yok 48 |
| Cloud, Mel | 274,0 | 8 | mikrofon sessiz 47, ağ yok 47 |

## Kayıtlar

| Kayıt | Klasör | Satır | Kayıp pencere | En uzun kuyruk (ms) | Cihaza düşen | Geçiş gecikmesi, en çok (ms) | Sıcaklık (°C) |
|---|---|---|---|---|---|---|---|
| Edge | `olcum_loglari/2026-12-19_cpu_esigi/edge_1797706251536` | 1907 | 0 | 1745 | 0 | 48 | 27 → 31 |
| Cloud, ham ses | `olcum_loglari/2026-12-19_cpu_esigi/cloud_1797708072640` | 2207 | 0 | 17844 | 3 | 38 | 26 → 31 |
| Cloud, Mel | `olcum_loglari/2026-12-19_cpu_esigi/cloud_1797709402182` | 1767 | 0 | 53120 | 10 | 63 | 31 → 32 |

Şekil: `fig_cpu_esigi.png`, `fig_cpu_esigi.pdf`
