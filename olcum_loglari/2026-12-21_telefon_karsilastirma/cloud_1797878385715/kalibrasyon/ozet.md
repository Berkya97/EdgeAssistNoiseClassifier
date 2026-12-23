# Kalibrasyon özeti

Hoparlör: ?  (Hoparlörler (2- Realtek(R) Audio)), TV ses düzeyi –, Windows %70; konum: laptopun sol yanında, kenarından 2 cm, ekran yukarı

## Gecikme

- Çalma anından telefona varışa: **71,9 ms** (16 vuruş; baş 71,7 ms ±0,02, son 72,18 ms ±0,02)
- Sonda − başta: 0,48 ms; zarf hizalamasıyla 70 ms
- Laptop hoparlörüne göre HDMI + TV'nin eklediği: yaklaşık **1,9 ms** (laptop 70 ms, havadaki yol 0,1 ms)

## Frekans yanıtı (500–4000 Hz ortalamasına göre, dB)

| Bant (Hz) | 0–177 | 177–250 | 250–354 | 354–500 | 500–707 | 707–1000 | 1000–1414 | 1414–2000 | 2000–2828 | 2828–4000 | 4000–5657 | 5657–8000 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Bu hoparlör (ölçüm) | – | −37,7 | −22,2 | −16,7 | −11,2 | 2,1 | 4,5 | 3,2 | 1,1 | 0,2 | 2,9 | 2,3 |
| Laptop hoparlörü (kestirim) | −17,8 | −16,1 | −14 | −11,2 | −4,6 | 2,1 | 1,4 | 0,7 | 0,6 | −0,2 | −1 | −1,7 |

- 500–4000 Hz ortalama kazancı −25,7 dB (1–2 kHz: −21,37 dB); 1 kHz'den aşağı inerken yanıt bu ortalamanın 10 dB altına 635 Hz altında düşüyor
- En alt bant yalnızca gürültünün üstünde kalan kareleri içerir; süpürmenin gürültüye gömüldüğü frekanslar tabloda yoktur
- İki süpürme arasındaki fark (%95): 3,12 dB; süpürme ile pembe gürültü arasındaki fark (%95): 11,13 dB

## Düzey doğrusallığı (pembe gürültü)

| Çalınan (dBFS) | Telefonda (dB) | Kazanç (dB) | Son − ilk saniye (dB) | Ortamın üstünde (dB) |
|---|---|---|---|---|
| −50 | −70,85 | −20,97 | – | 15,5 |
| −40 | −59,34 | −19,34 | −0,02 | 27,1 |
| −30 | −50,48 | −20,48 | −0,61 | 35,9 |
| −20 | −44,4 | −24,4 | −0,06 | 42 |
| −16 | −43,61 | −27,61 | −0,25 | 42,8 |
| −40 | −60,52 | −20,52 | −0,12 | 25,9 |

- Eğim: **0,806 dB/dB** (5 basamak; 1 = doğrusal); kazanç yayılımı 8,27 dB; −40 dBFS yinelenince fark −1,18 dB
- Ortam gürültüsü −86,35 dBFS (sessizlik kapısı −70,5 dBFS)

## Tonlar

| Ton (Hz) | Çalınan (dBFS) | Kazanç (dB) | En düşük – en yüksek (dB) | En büyük ani değişim (dB) | 2. harmonik (dB) | 3. harmonik (dB) |
|---|---|---|---|---|---|---|
| 100 | −12 | – | – | – | – | – |
| 200 | −12 | – | – | – | – | – |
| 440 | −12 | −38,7 | −50,91 … −50,16 | 0,25 | −60,2 | −52 |
| 1000 | −12 | −19,01 | −31,07 … −30,68 | 0,11 | −66,7 | −53,4 |
| 3000 | −12 | −25,7 | −37,98 … −37,45 | 0,14 | −47,5 | – |
| 1000 (10 sn) | −12 | −19,82 | −32,88 … −31,1 | 0,09 | −64,8 | −51,8 |
| 1000 | −32 | −15,52 | −48,16 … −47,49 | 0,22 | −72,3 | −53,2 |

## Düzey

- Referans gürültü (telefonda, pencere RMS): −41,88 dBFS, −40,86 dBFS (laptop hoparlörüyle 7.1'de −37 … −40 dBFS)
- Kırpılan örnek: 0; tepe −27,2 dBFS
- Ham ses: 355 pencere, 96,6 sn; zaman doğrusunda kalan hata (ortanca) 4,81 ms

## Uyarılar

- iki süpürmenin yanıtı 2 dB'den fazla ayrışıyor; ortam değişmiş ya da telefon oynamış olabilir
- düzey doğrusal değil: 0,81 dB/dB (sıkıştırma ya da otomatik kazanç)
