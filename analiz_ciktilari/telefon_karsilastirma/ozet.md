# İki telefonun aynı kalibrasyon sesini kaydetmesi

- A: Redmi 13C (<phone-serial>) — `olcum_loglari\2026-12-21_telefon_karsilastirma\cloud_1797878385715`
- B: Galaxy Tab S6 Lite (<tablet-serial>) — `olcum_loglari\2026-12-21_telefon_karsilastirma\cloud_1797875506408`
- Düzenek iki kayıtta AYNI DEĞİL (konum metni); kayıtlar arası 48 dk; konum: laptopun sol yanında, kenarından 2 cm, ekran yukarı

## Sonuç (350 Hz altı)

**İki telefon 350 Hz altını aynı oranda kaydediyor (fark −1,4 dB). Kayıp A telefonuna özgü değil: düzeneğe (hoparlör, oda, konum) ait ya da iki telefonda ortak.**

- Ortalama fark (A − B): −1,4 dB (4 nokta, 224 Hz ve üstü; en küçük −3,5, en büyük +1,7)
- 350 Hz altı, her telefonun kendi 500–4000 Hz ortalamasına göre: A −28,8 dB, B −27,4 dB
- Süpürme yinelemesindeki fark (%95): 3,4 dB

## Bant bant (500–4000 Hz ortalamasına göre, dB)

| Bant (Hz) | 0–177 | 177–250 | 250–354 | 354–500 | 500–707 | 707–1000 | 1000–1414 | 1414–2000 | 2000–2828 | 2828–4000 | 4000–5657 | 5657–8000 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A: Redmi 13C | – | −38,5 | −23,0 | −15,8 | −12,6 | 2,3 | 5,9 | 3,2 | 3,9 | 0,9 | 3,0 | 3,4 |
| B: Galaxy Tab S6 Lite | – | −36,5 | −22,5 | −12,3 | −9,5 | −0,8 | 7,0 | 2,8 | 4,0 | 0,5 | 6,7 | 15,0 |
| Fark (A − B) | – | −2,0 | −0,5 | −3,5 | −3,1 | +3,1 | −1,1 | +0,4 | −0,1 | +0,4 | −3,7 | −11,6 |

Boş hücre: o bantta süpürme en az bir kayıtta gürültünün altında.

## Diğer

| | A | B |
|---|---|---|
| 500–4000 Hz kazancı (dB) | −25,7 | −20,4 |
| Gecikme (ms) | 71,9 | 75,1 |
| Düzey doğrusallığı (dB/dB) | 0,81 | 0,81 |
| Ortam gürültüsü (dBFS) | −86,3 | −75,9 |
| Referans gürültü (dBFS) | −41,9; −40,9 | −33,1; −32,5 |
| UNPROCESSED desteğini bildiriyor | False | False |

## Uyarılar

- düzenek iki kayıtta aynı değil: konum metni
- A kaydı: iki süpürmenin yanıtı 2 dB'den fazla ayrışıyor; ortam değişmiş ya da telefon oynamış olabilir
- A kaydı: düzey doğrusal değil: 0,81 dB/dB (sıkıştırma ya da otomatik kazanç)
- B kaydı: iki süpürmenin yanıtı 2 dB'den fazla ayrışıyor; ortam değişmiş ya da telefon oynamış olabilir
- B kaydı: düzey doğrusal değil: 0,81 dB/dB (sıkıştırma ya da otomatik kazanç)
- 350 Hz altında süpürme yinelemesi 3,4 dB oynuyor; karar eşiğine göre gürültülü
