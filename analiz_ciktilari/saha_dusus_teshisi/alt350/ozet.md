# Saha doğruluğundaki düşüşün teşhisi

## Toplam (100 kayıt, çoğunluk oyu)

| Mod | Sahada | Dosyadan, özgün | Düz yanıt + gürültü | Yalnız 350 Hz altı kayıp (laptop kestirimi) | Yalnız 350 Hz altı kayıp (TV ölçümü) | Yalnız 350–700 Hz kaybı | Ölçülen frekans yanıtı |
|---|---|---|---|---|---|---|---|
| edge | %44 | %77 | %75 | %68 | %67 | %72 | %64 |
| cloud | %57 | %86 | %86 | %76 | %78 | %81 | %74 |

## Sınıf bazında kayıt doğruluğu (%)

**edge**

| Sınıf | Sahada | Özgün | Düz yanıt | 350 Hz altı | 350 Hz altı (TV) | 350–700 Hz | Frekans yanıtı |
|---|---|---|---|---|---|---|---|
| air_conditioner | 10 | 50 | 50 | 10 | 10 | 40 | 0 |
| car_horn | 40 | 80 | 80 | 100 | 90 | 80 | 100 |
| children_playing | 70 | 90 | 80 | 70 | 70 | 80 | 70 |
| dog_bark | 70 | 70 | 70 | 80 | 80 | 50 | 70 |
| drilling | 90 | 80 | 80 | 100 | 100 | 80 | 90 |
| engine_idling | 0 | 30 | 30 | 20 | 20 | 30 | 20 |
| gun_shot | 0 | 100 | 100 | 100 | 100 | 100 | 100 |
| jackhammer | 80 | 100 | 100 | 80 | 80 | 100 | 70 |
| siren | 30 | 80 | 70 | 50 | 50 | 70 | 50 |
| street_music | 50 | 90 | 90 | 70 | 70 | 90 | 70 |

**cloud**

| Sınıf | Sahada | Özgün | Düz yanıt | 350 Hz altı | 350 Hz altı (TV) | 350–700 Hz | Frekans yanıtı |
|---|---|---|---|---|---|---|---|
| air_conditioner | 0 | 80 | 80 | 20 | 40 | 50 | 0 |
| car_horn | 80 | 80 | 90 | 100 | 100 | 70 | 90 |
| children_playing | 80 | 90 | 80 | 80 | 80 | 80 | 80 |
| dog_bark | 80 | 70 | 80 | 80 | 80 | 80 | 80 |
| drilling | 100 | 90 | 90 | 100 | 100 | 80 | 100 |
| engine_idling | 10 | 80 | 80 | 50 | 60 | 100 | 60 |
| gun_shot | 60 | 100 | 100 | 100 | 100 | 100 | 100 |
| jackhammer | 80 | 100 | 100 | 100 | 100 | 100 | 100 |
| siren | 40 | 90 | 80 | 60 | 60 | 90 | 70 |
| street_music | 40 | 80 | 80 | 70 | 60 | 60 | 60 |

## Sahadaki sınıf örüntüsü yeniden üretiliyor mu

| Mod | Koşul | Sınıf doğruluklarının sahayla ilintisi | Ortalama mutlak fark (puan) |
|---|---|---|---|
| edge | ozgun | 0.47 | 35 |
| edge | duz_ref | 0.46 | 33 |
| edge | alt350 | 0.52 | 24 |
| edge | alt350_tv | 0.54 | 23 |
| edge | bant_350_700 | 0.38 | 34 |
| edge | yanit | 0.44 | 24 |
| cloud | ozgun | 0.27 | 33 |
| cloud | duz_ref | 0.47 | 31 |
| cloud | alt350 | 0.89 | 19 |
| cloud | alt350_tv | 0.87 | 21 |
| cloud | bant_350_700 | 0.24 | 30 |
| cloud | yanit | 0.84 | 17 |
