# Kalibrasyon özeti

Hoparlör: ?  (Hoparlörler (2- Realtek(R) Audio)), TV ses düzeyi –, Windows %70; konum: laptopun sol yanında, kenarından 2 cm, ekran yukarı; tablet, uzun kenarı laptopun kenarına paralel

## Gecikme

- Çalma anından telefona varışa: **75,1 ms** (16 vuruş; baş 74,74 ms ±0,02, son 75,48 ms ±0,03)
- Sonda − başta: 0,74 ms; zarf hizalamasıyla 80 ms
- Laptop hoparlörüne göre HDMI + TV'nin eklediği: yaklaşık **5 ms** (laptop 70 ms, havadaki yol 0,1 ms)

## Frekans yanıtı (500–4000 Hz ortalamasına göre, dB)

| Bant (Hz) | 0–177 | 177–250 | 250–354 | 354–500 | 500–707 | 707–1000 | 1000–1414 | 1414–2000 | 2000–2828 | 2828–4000 | 4000–5657 | 5657–8000 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Bu hoparlör (ölçüm) | – | −36,6 | −19,9 | −13 | −9,6 | −0,3 | 5,8 | 2,3 | 2 | −0,3 | 7,7 | 13,8 |
| Laptop hoparlörü (kestirim) | −17,8 | −16,1 | −14 | −11,2 | −4,6 | 2,1 | 1,4 | 0,7 | 0,6 | −0,2 | −1 | −1,7 |

- 500–4000 Hz ortalama kazancı −20,44 dB (1–2 kHz: −15,67 dB); 1 kHz'den aşağı inerken yanıt bu ortalamanın 10 dB altına 566 Hz altında düşüyor
- En alt bant yalnızca gürültünün üstünde kalan kareleri içerir; süpürmenin gürültüye gömüldüğü frekanslar tabloda yoktur
- İki süpürme arasındaki fark (%95): 3,3 dB; süpürme ile pembe gürültü arasındaki fark (%95): 11,26 dB

## Düzey doğrusallığı (pembe gürültü)

| Çalınan (dBFS) | Telefonda (dB) | Kazanç (dB) | Son − ilk saniye (dB) | Ortamın üstünde (dB) |
|---|---|---|---|---|
| −50 | −61,47 | −11,47 | 0,07 | 14,5 |
| −40 | −49,71 | −9,71 | 0,16 | 26,2 |
| −30 | −40,97 | −10,97 | −0,56 | 34,9 |
| −20 | −34,82 | −14,82 | −0,17 | 41 |
| −16 | −34,13 | −18,13 | −0,33 | 41,8 |
| −40 | −51,07 | −11,07 | −0,02 | 24,8 |

- Eğim: **0,805 dB/dB** (5 basamak; 1 = doğrusal); kazanç yayılımı 8,42 dB; −40 dBFS yinelenince fark −1,36 dB
- Ortam gürültüsü −75,86 dBFS (sessizlik kapısı −70,5 dBFS)

## Tonlar

| Ton (Hz) | Çalınan (dBFS) | Kazanç (dB) | En düşük – en yüksek (dB) | En büyük ani değişim (dB) | 2. harmonik (dB) | 3. harmonik (dB) |
|---|---|---|---|---|---|---|
| 100 | −12 | – | – | – | – | – |
| 200 | −12 | −56,39 | −69,37 … −67,19 | 1,16 | −20,7 | −28 |
| 440 | −12 | −32,35 | −44,51 … −43,68 | 0,16 | −60,6 | −48,8 |
| 1000 | −12 | −15,25 | −27,28 … −27,08 | 0,09 | −49,7 | −46,8 |
| 3000 | −12 | −31,37 | −44,29 … −42,17 | 0,3 | −28,1 | – |
| 1000 (10 sn) | −12 | −15,45 | −27,66 … −27,12 | 0,05 | −52,4 | −45,8 |
| 1000 | −32 | −11,74 | −44,13 … −43,72 | 0,16 | −63,8 | −40,3 |

## Düzey

- Referans gürültü (telefonda, pencere RMS): −33,08 dBFS, −32,48 dBFS (laptop hoparlörüyle 7.1'de −37 … −40 dBFS)
- Kırpılan örnek: 0; tepe −13,8 dBFS
- Ham ses: 382 pencere, 104,4 sn; zaman doğrusunda kalan hata (ortanca) 5,54 ms

## Uyarılar

- iki süpürmenin yanıtı 2 dB'den fazla ayrışıyor; ortam değişmiş ya da telefon oynamış olabilir
- düzey doğrusal değil: 0,81 dB/dB (sıkıştırma ya da otomatik kazanç)
