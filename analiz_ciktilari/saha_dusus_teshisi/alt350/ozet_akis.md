# Aynı sınama, telefonun gerçek pencere zamanlarıyla

Her modda yalnızca sahada çıkarım yapılmış ve bir kayda düşen pencereler; benzetimde aynı pencereler, aynı çoğunluk oyu.

## edge (telefon modeli; 950 pencere, 99 kayıt, çalınan 100)

| Sınıf | Sahada | Yalnız pencere zamanları | Düz yanıt + gürültü | Yalnız 350 Hz altı kayıp | 350 Hz altı kayıp (TV ölçümü) | Yalnız 350–700 Hz kaybı | + ölçülen frekans yanıtı |
|---|---|---|---|---|---|---|---|
| air_conditioner | 10 | 50 | 50 | 10 | 0 | 40 | 0 |
| car_horn | 40 | 80 | 80 | 100 | 90 | 70 | 80 |
| children_playing | 70 | 100 | 100 | 80 | 80 | 90 | 80 |
| dog_bark | 70 | 90 | 90 | 80 | 80 | 60 | 70 |
| drilling | 90 | 90 | 90 | 100 | 100 | 90 | 90 |
| engine_idling | 0 | 30 | 30 | 10 | 30 | 30 | 20 |
| gun_shot | 0 | 100 | 100 | 80 | 90 | 100 | 90 |
| jackhammer | 80 | 100 | 100 | 70 | 70 | 90 | 60 |
| siren | 30 | 60 | 60 | 40 | 40 | 70 | 50 |
| street_music | 50 | 80 | 80 | 70 | 70 | 90 | 70 |
| **Toplam (kayıt, %)** | **44** | **78** | **78** | **64** | **65** | **73** | **61** |
| Pencere doğruluğu (%) | 43.6 | 69.6 | 70.2 | 57.7 | 57.7 | 66.6 | 54.8 |
| Sahadaki kararla aynı pencere (%) | – | 47.1 | 47.7 | 58.0 | 56.1 | 46.5 | 56.1 |
| Sınıf doğruluklarının sahayla ilintisi | – | 0.64 | 0.64 | 0.65 | 0.58 | 0.49 | 0.53 |
| Sınıf başına ortalama mutlak fark (puan) | – | 34 | 34 | 22 | 25 | 31 | 23 |

## cloud (CNN14; 957 pencere, 99 kayıt, çalınan 100)

| Sınıf | Sahada | Yalnız pencere zamanları | Düz yanıt + gürültü | Yalnız 350 Hz altı kayıp | 350 Hz altı kayıp (TV ölçümü) | Yalnız 350–700 Hz kaybı | + ölçülen frekans yanıtı |
|---|---|---|---|---|---|---|---|
| air_conditioner | 0 | 80 | 80 | 30 | 40 | 50 | 0 |
| car_horn | 80 | 60 | 80 | 90 | 90 | 70 | 80 |
| children_playing | 80 | 90 | 100 | 90 | 90 | 90 | 100 |
| dog_bark | 80 | 80 | 80 | 90 | 90 | 80 | 80 |
| drilling | 100 | 90 | 90 | 100 | 100 | 80 | 100 |
| engine_idling | 10 | 80 | 80 | 70 | 70 | 90 | 70 |
| gun_shot | 60 | 100 | 100 | 100 | 100 | 100 | 100 |
| jackhammer | 80 | 100 | 100 | 100 | 100 | 100 | 100 |
| siren | 40 | 80 | 80 | 60 | 60 | 90 | 70 |
| street_music | 40 | 80 | 80 | 70 | 70 | 60 | 60 |
| **Toplam (kayıt, %)** | **57** | **84** | **87** | **80** | **81** | **81** | **76** |
| Pencere doğruluğu (%) | 52.5 | 80.5 | 80.9 | 70.3 | 73.6 | 75.1 | 69.8 |
| Sahadaki kararla aynı pencere (%) | – | 53.8 | 54.2 | 71.5 | 67.9 | 52.6 | 67.2 |
| Sınıf doğruluklarının sahayla ilintisi | – | 0.20 | 0.50 | 0.87 | 0.88 | 0.39 | 0.80 |
| Sınıf başına ortalama mutlak fark (puan) | – | 33 | 32 | 23 | 24 | 30 | 19 |

