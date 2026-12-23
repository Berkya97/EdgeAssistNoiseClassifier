# Saha doğruluğundaki düşüşün teşhisi

## Toplam (100 kayıt, çoğunluk oyu)

| Mod | Sahada | Dosyadan, özgün | Yalnız düzey + gürültü + 16 bit | Ölçülen frekans yanıtı | Yanıt, 1 kHz altı kayıpsız |
|---|---|---|---|---|---|
| edge | %44 | %77 | %75 | %64 | %74 |
| cloud | %57 | %86 | %85 | %74 | %83 |

## Sınıf bazında kayıt doğruluğu (%)

**edge**

| Sınıf | Sahada | Özgün | Düzey | Frekans yanıtı | 1 kHz altı kayıpsız |
|---|---|---|---|---|---|
| air_conditioner | 10 | 50 | 50 | 0 | 50 |
| car_horn | 40 | 80 | 80 | 100 | 70 |
| children_playing | 70 | 90 | 80 | 70 | 80 |
| dog_bark | 70 | 70 | 70 | 70 | 70 |
| drilling | 90 | 80 | 80 | 90 | 80 |
| engine_idling | 0 | 30 | 30 | 20 | 30 |
| gun_shot | 0 | 100 | 100 | 100 | 100 |
| jackhammer | 80 | 100 | 100 | 70 | 100 |
| siren | 30 | 80 | 70 | 50 | 70 |
| street_music | 50 | 90 | 90 | 70 | 90 |

**cloud**

| Sınıf | Sahada | Özgün | Düzey | Frekans yanıtı | 1 kHz altı kayıpsız |
|---|---|---|---|---|---|
| air_conditioner | 0 | 80 | 70 | 0 | 60 |
| car_horn | 80 | 80 | 80 | 90 | 80 |
| children_playing | 80 | 90 | 90 | 80 | 80 |
| dog_bark | 80 | 70 | 80 | 80 | 80 |
| drilling | 100 | 90 | 90 | 100 | 90 |
| engine_idling | 10 | 80 | 80 | 60 | 80 |
| gun_shot | 60 | 100 | 100 | 100 | 100 |
| jackhammer | 80 | 100 | 100 | 100 | 100 |
| siren | 40 | 90 | 80 | 70 | 80 |
| street_music | 40 | 80 | 80 | 60 | 80 |

## Sahadaki sınıf örüntüsü yeniden üretiliyor mu

| Mod | Koşul | Sınıf doğruluklarının sahayla ilintisi | Ortalama mutlak fark (puan) |
|---|---|---|---|
| edge | ozgun | 0.47 | 35 |
| edge | duzey | 0.46 | 33 |
| edge | yanit | 0.44 | 24 |
| edge | yanit_duz_alcak | 0.47 | 32 |
| cloud | ozgun | 0.27 | 33 |
| cloud | duzey | 0.60 | 30 |
| cloud | yanit | 0.84 | 17 |
| cloud | yanit_duz_alcak | 0.60 | 28 |
