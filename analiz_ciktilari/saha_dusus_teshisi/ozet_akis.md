# Aynı sınama, telefonun gerçek pencere zamanlarıyla

Her modda yalnızca sahada çıkarım yapılmış ve bir kayda düşen pencereler; benzetimde aynı pencereler, aynı çoğunluk oyu.

## edge (telefon modeli; 950 pencere, 99 kayıt, çalınan 100)

| Sınıf | Sahada | Yalnız pencere zamanları | + düzey ve gürültü | + ölçülen frekans yanıtı | Yanıt, 1 kHz altı kayıpsız |
|---|---|---|---|---|---|
| air_conditioner | 10 | 50 | 50 | 0 | 40 |
| car_horn | 40 | 80 | 80 | 80 | 80 |
| children_playing | 70 | 100 | 100 | 80 | 100 |
| dog_bark | 70 | 90 | 90 | 70 | 90 |
| drilling | 90 | 90 | 90 | 90 | 80 |
| engine_idling | 0 | 30 | 30 | 20 | 50 |
| gun_shot | 0 | 100 | 100 | 90 | 100 |
| jackhammer | 80 | 100 | 100 | 60 | 100 |
| siren | 30 | 60 | 60 | 50 | 70 |
| street_music | 50 | 80 | 80 | 70 | 80 |
| **Toplam (kayıt, %)** | **44** | **78** | **78** | **61** | **79** |
| Pencere doğruluğu (%) | 43.6 | 69.6 | 70.3 | 54.8 | 69.3 |
| Sahadaki kararla aynı pencere (%) | – | 47.1 | 47.8 | 56.1 | 46.7 |
| Sınıf doğruluklarının sahayla ilintisi | – | 0.64 | 0.64 | 0.53 | 0.55 |
| Sınıf başına ortalama mutlak fark (puan) | – | 34 | 34 | 23 | 37 |

## cloud (CNN14; 957 pencere, 99 kayıt, çalınan 100)

| Sınıf | Sahada | Yalnız pencere zamanları | + düzey ve gürültü | + ölçülen frekans yanıtı | Yanıt, 1 kHz altı kayıpsız |
|---|---|---|---|---|---|
| air_conditioner | 0 | 80 | 80 | 0 | 70 |
| car_horn | 80 | 60 | 80 | 80 | 80 |
| children_playing | 80 | 90 | 100 | 100 | 90 |
| dog_bark | 80 | 80 | 80 | 80 | 80 |
| drilling | 100 | 90 | 90 | 100 | 90 |
| engine_idling | 10 | 80 | 80 | 70 | 80 |
| gun_shot | 60 | 100 | 100 | 100 | 100 |
| jackhammer | 80 | 100 | 100 | 100 | 100 |
| siren | 40 | 80 | 80 | 70 | 80 |
| street_music | 40 | 80 | 80 | 60 | 80 |
| **Toplam (kayıt, %)** | **57** | **84** | **87** | **76** | **85** |
| Pencere doğruluğu (%) | 52.5 | 80.5 | 80.7 | 69.8 | 80.6 |
| Sahadaki kararla aynı pencere (%) | – | 53.8 | 54.5 | 67.2 | 54.1 |
| Sınıf doğruluklarının sahayla ilintisi | – | 0.20 | 0.50 | 0.80 | 0.60 |
| Sınıf başına ortalama mutlak fark (puan) | – | 33 | 32 | 19 | 30 |

