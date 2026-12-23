# Sonuç özetleri

Her ölçüm ya da eğitim grubunun sonunda buraya kısa bir özet eklenir: ne yapıldı, hangi
dosyalardan, ana sayılar, bilinen sorunlar. Makale tarafı bu dosyadan beslenir; ayrıntı ve ham
veri, her başlığın altında adı geçen dosyalardadır.

---

## Telefon modelinin tüm pencerelerle yeniden eğitilmesi (14–15 Aralık 2026)

Çalışma planı 3. bölüm. Doğruluk değerleri yüzde, UrbanSound8K'nın resmi 10 katı
üzerinde; "±" kat bazında örneklem standart sapmasıdır (n − 1).

**Ana sonuç.** Yeni tarif 10 katlı çapraz doğrulamada tek pencerede %68,87 ± 5,46, pencere
oylamasında %72,88 ± 5,85 verdi. Eski 10 katlı koşuya (%59,02 ± 7,77 ve %63,29 ± 8,25) göre
kat bazında eşli fark +9,86 [%95: +5,33 ; +14,39] ve +9,59 [+4,77 ; +14,41] puan; 10 katın
10'unda artış var. Telefondaki ve sunucudaki model 15 Aralık 2026'da bu koşunun Fold 10
modeliyle değiştirildi.

### Tarif

| | Eski (`train.py`, `train_10fold.py`) | Yeni (`train_10fold_v2.py --fixed-epochs 30`) |
|---|---|---|
| Eğitim örnekleri | Her kayıttan 1 sn'lik orta pencere + bir çoğaltılmış kopya (kat başına yaklaşık 14 200) | Kaydın tüm 1 sn'lik pencereleri (0,5 sn adım) + her birinin bir çoğaltılmış kopyası (kat başına yaklaşık 89 000) |
| Doğrulama ayrımı | Pencere bazında, %10 | Kaynak kayıt (fsID) bazında, sınıf başına dengeli, pencerelerin yaklaşık %10,5'i; yalnızca izleme için |
| Epoch ve model seçimi | En çok 100 epoch, doğrulama kaybına göre erken durdurma, en iyi epoch | Sabit 30 epoch, erken durdurma yok, son epoch'un ağırlıkları |
| Öğrenme oranı | 5 epoch ısınma, sonra kosinüs (tepe 1e-3) | 5 epoch ısınma, sonra kosinüsle sıfıra (tepe 1e-3) |
| Rastgelelik | 10 katlı koşuda tohum = 42 + test katı, deterministik işlemler kapalı; `train.py` (önceki telefon modeli) tohumsuz | Tohum = 42 + test katı, deterministik işlemler açık |

Değişmeyenler: mimari (286 090 parametre), Mel parametreleri (16 kHz, n_fft 1024, hop 512,
64 bant, 64×30), min–max normalizasyon, mixup (α = 0,1), etiket yumuşatma (0,1), batch 64,
dynamic-range quantization. Değerlendirme iki koşuda da aynı: "tek pencere" kaydın orta
penceresi, "oylama" kaydın tüm pencerelerinin softmax ortalaması.

Tarif, test katlarına bakılmadan sabitlendi: takvim seçimi yalnızca doğrulama verisiyle yapıldı
(`tarif_denemeleri_v2/sabit30_kosinus/`), çözümleme yöntemi koşudan önce betiğe yazılıp commit
edildi (`1f9762c`), 10 kat bir kez koşuldu ve sonuç olduğu gibi raporlandı.

### 10 kat tablosu (yeni tarif)

| Test katı | Kayıt | Tek pencere: Keras | quantize TFLite | Oylama: Keras | quantize TFLite |
|---|---|---|---|---|---|
| 1 | 873 | 69,07 | 69,07 | 75,14 | 75,26 |
| 2 | 888 | 63,74 | 63,74 | 66,89 | 67,00 |
| 3 | 925 | 62,05 | 61,30 | 65,08 | 65,51 |
| 4 | 990 | 63,43 | 62,83 | 70,30 | 70,51 |
| 5 | 936 | 76,07 | 75,43 | 80,56 | 79,91 |
| 6 | 823 | 70,84 | 70,96 | 75,21 | 74,73 |
| 7 | 838 | 71,00 | 70,64 | 75,18 | 75,06 |
| 8 | 806 | 63,40 | 63,03 | 64,64 | 64,39 |
| 9 | 816 | 72,18 | 72,06 | 75,49 | 75,49 |
| 10 | 837 | 76,94 | 77,18 | 80,29 | 80,05 |
| **Ortalama ± std** | | **68,87 ± 5,46** | **68,62 ± 5,61** | **72,88 ± 5,85** | **72,79 ± 5,66** |
| Havuzlanmış (8732 kayıt) | 8732 | 68,77 | 68,51 | 72,84 | 72,76 |

Quantize TFLite modeller Keras modeliyle pencerelerin %98,2–99,1'inde aynı kararı veriyor;
10 dosyanın hepsi 301 896 bayt. Pencere bazında doğruluk (her pencere ayrı örnek, Keras):
%66,43 ± 5,55.

### Eski koşuyla kat bazında eşli karşılaştırma (Keras, yeni − eski, puan)

| Test katı | Tek pencere: eski | yeni | fark | Oylama: eski | yeni | fark |
|---|---|---|---|---|---|---|
| 1 | 57,73 | 69,07 | +11,34 | 64,15 | 75,14 | +10,99 |
| 2 | 62,61 | 63,74 | +1,13 | 66,67 | 66,89 | +0,22 |
| 3 | 45,30 | 62,05 | +16,75 | 48,65 | 65,08 | +16,43 |
| 4 | 57,98 | 63,43 | +5,45 | 64,44 | 70,30 | +5,86 |
| 5 | 60,90 | 76,07 | +15,17 | 66,24 | 80,56 | +14,32 |
| 6 | 68,04 | 70,84 | +2,80 | 72,90 | 75,21 | +2,31 |
| 7 | 49,88 | 71,00 | +21,12 | 52,63 | 75,18 | +22,55 |
| 8 | 53,72 | 63,40 | +9,68 | 56,70 | 64,64 | +7,94 |
| 9 | 64,22 | 72,18 | +7,96 | 66,42 | 75,49 | +9,07 |
| 10 | 69,77 | 76,94 | +7,17 | 74,07 | 80,29 | +6,22 |
| **Ortalama ± std** | 59,02 ± 7,77 | 68,87 ± 5,46 | | 63,29 ± 8,25 | 72,88 ± 5,85 | |

| Ölçüt | Ortalama fark | Farkların std'si | %95 aralık | İyileşen kat |
|---|---|---|---|---|
| Tek pencere | +9,86 | 6,33 | +5,33 ; +14,39 | 10/10 |
| Pencere oylaması | +9,59 | 6,73 | +4,77 ; +14,41 | 10/10 |

Aralık, 10 katın farkları üzerinden t dağılımıyla (9 serbestlik derecesi) hesaplandı
(t = 4,92 ve 4,50; eşli t testi p = 0,0008 ve 0,0015).

### Sınıf bazında (10 katın tamamı, 8732 kayıt havuzlanmış, Keras)

Duyarlılık = o sınıfın tüm katlardaki kayıtlarından doğru bulunanların oranı. Kesinlik ve F1,
10 katın toplam karışıklık matrisinden; eski koşu için yalnızca duyarlılık hesaplanabiliyor.

| Sınıf | Kayıt | Tek pencere duyarlılık: eski | yeni | Oylama duyarlılık: eski | yeni | Yeni, oylama: kesinlik | F1 |
|---|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 31,3 | 37,4 | 33,1 | 39,0 | 67,5 | 49,4 |
| car_horn | 429 | 71,8 | 78,3 | 72,3 | 81,1 | 98,9 | 89,1 |
| children_playing | 1000 | 52,4 | 78,9 | 62,7 | 88,3 | 71,3 | 78,9 |
| dog_bark | 1000 | 73,1 | 82,7 | 79,5 | 88,1 | 77,6 | 82,5 |
| drilling | 1000 | 53,1 | 73,4 | 54,8 | 77,1 | 59,8 | 67,3 |
| engine_idling | 1000 | 62,1 | 53,6 | 65,4 | 55,4 | 69,8 | 61,8 |
| gun_shot | 374 | 83,4 | 90,9 | 87,2 | 93,6 | 98,6 | 96,0 |
| jackhammer | 1000 | 50,5 | 53,6 | 51,8 | 56,0 | 64,4 | 59,9 |
| siren | 929 | 65,0 | 76,6 | 70,4 | 80,1 | 83,5 | 81,8 |
| street_music | 1000 | 69,3 | 82,1 | 75,7 | 87,9 | 71,5 | 78,8 |
| **Makro ortalama (yeni)** | | | 70,8 | | 74,7 | | 74,6 |

- Dokuz sınıfta duyarlılık yükseldi; `engine_idling` 8,5 (tek pencere) ve 10,0 (oylama) puan
  geriledi.
- `air_conditioner` en zayıf sınıf: oylamada 1000 kaydın 390'ı doğru; kalanlar en çok
  `engine_idling` (131), `street_music` (124), `dog_bark` (101) ve `drilling` (87) olarak
  sınıflanıyor.
- En sık karışıklık `jackhammer` → `drilling`: 1000 kaydın 295'i. Ardından `engine_idling` →
  `jackhammer` (142).

### Telefon modeli (Fold 1–9 eğitim, Fold 10 test)

| Model | Tek pencere | Oylama | Pencere bazında |
|---|---|---|---|
| Yeni, Keras | 76,94 | 80,29 | 73,60 |
| **Yeni, quantize TFLite (telefona ve sunucuya konan)** | **77,18** | **80,05** | 73,65 |
| Önceki telefon modeli (eski tarif, quantize TFLite) | 76,22 | 82,80 | 74,14 |
| Eski 10 katlı koşunun Fold 10 modeli (Keras) | 69,77 | 74,07 | – |

- **Değişim kararı** 10 kat ortalamasına göre verildi (Berkay, 15 Aralık 2026). Fold 10'da yeni
  ve önceki telefon modeli ayırt edilemiyor: yeni − önceki farkı tek pencerede +0,96
  [%95: −4,3 ; +5,8], oylamada −2,75 [−9,4 ; +2,5] puan (124 kaynak kayıt üzerinden eşli
  bootstrap, 5000 tekrar).
- Fold 10'da yeni model oylamada `air_conditioner` (67'ye karşı 82) ve `engine_idling` (59'a
  karşı 77) sınıflarında daha düşük; `dog_bark` (82'ye karşı 77), `drilling` (79'a karşı 73) ve
  `children_playing` (91'e karşı 88) sınıflarında daha yüksek.
- **Dosyalar:** yeni `model.tflite` SHA-256 `b7a96b36fb9d7c6e…`, önceki `1cad3e67d781036c…`;
  ikisi de 301 896 bayt. `norm_params.json` içeriği değişmedi (`x_min = −80`, `x_max ≈ 3,8e−6`).
  Tam özetler ve geri alma adımları `OLCUM_NOTLARI.md` 8. bölümde; önceki dosyalar
  `_yedek_model_degisimi_2026-12-15/` klasöründe.
- **Hangi ölçüm hangi modelle:** 13 Aralık 2026 ve öncesindeki tüm telefon logları önceki
  modelle alındı.

### Değişimden sonra doğrulama (15 Aralık 2026)

- **Dosyalar:** Kökteki (sunucu) ve `assets` içindeki (uygulama) `model.tflite` ile
  `norm_params.json` birbirinin ve Fold 10 modelinin aynısı; derlenen APK'nın içindeki dosyalar
  da aynı (`verify_model_swap.py apk`).
- **Sunucu:** Yeni modelle başlatılan sunucuya Fold 10'dan 200 Mel penceresi (10 sınıfın hepsinden)
  gönderildi; 200'ünde de etiket ve güven değeri, eğitim koşusunda aynı pencere için kaydedilen
  quantize TFLite çıktısıyla aynı (`2026-12-15_model_dogrulama/sunucu_denetimi.csv`).
- **Telefonda çıkarım süresi (Edge modu, 172,8 sn, 383 sesli pencere):** ortalama 2,08 ms,
  medyan 2 ms, en yüksek 6 ms. Önceki modelle 13 Aralık'taki 135 cihaz çıkarımında medyan 2 ms,
  ortalama 2,31 ms (136 ms'lik tek ısınma değeri hariç). Mel çıkarımı medyan 24 ms (önce 25),
  toplam gecikme medyan 32 ms (önce 34). Telefon süreleri tam milisaniye olarak yazıyor; fark
  ölçüm çözünürlüğünün içinde.
- **Telefonda etiketler (Edge modu):** Başka bir cihazın hoparlöründen sırayla çalınan YouTube
  ses efektleri, her biri yaklaşık 20 sn. Doğruluk ölçümü değildir (denetimsiz çalma; bölüm
  sınırları logdaki sessizlik aralarından 30, 65 ve 115. saniye olarak alındı).

  | Çalınan ses | Sesli pencere | Beklenen etiketin payı (ham tahmin) | Diğer tahminler |
  |---|---|---|---|
  | Köpek havlaması | 77 | `dog_bark` %100 | – |
  | Polis sireni | 84 | `siren` %95 | `dog_bark` %2, `children_playing` %2 |
  | Matkap | 106 | `drilling` %67 | `jackhammer` %16, `dog_bark` %16 |
  | Korna | 116 | `car_horn` %50 | `street_music` %21, `dog_bark` %14, `drilling` %13 |

- **Telefon ve sunucu, aynı Mel girdisi (Cloud modu, 107 pencere):** Kayıt sırasında 8000
  portunda, telefonun gönderdiği Mel'i kaydedip bilerek hata dönen bir yakalama sunucusu
  çalıştı; uygulama bu durumda aynı Mel'i cihazda çalıştırıyor (`cloud_fallback = 1`). Kaydedilen
  107 Mel sonra gerçek sunucuya gönderildi. 107'sinde de telefonun ham etiketi sunucununkiyle
  aynı; güven farkı en çok 0,0021, ortalama 0,00005 (telefon logu 4 ondalık basamak yazıyor).
  Sunucunun yanıtı, bilgisayarda aynı dosyayla çalıştırılan yorumlayıcıyla birebir aynı.
  **Sınırı:** çalınan ses köpek havlamasıydı ve 107 pencerenin hepsi `dog_bark`; telefon
  tarafındaki eşleşme tek bir sınıfın girdileriyle gösterildi.
- **`cloud_fallback` yolu ilk kez çalıştı:** 107 başarısız isteğin 107'si logda
  `cloud_fallback = 1`, `path = edge` olarak görünüyor; bu pencerelerde toplam gecikme medyanı
  63 ms (Edge modunda 32 ms).
- Dosyalar: `olcum_loglari/2026-12-15_model_dogrulama/` (ham loglar, yakalanan Mel'ler, logcat,
  karşılaştırma tabloları, `run.json`). Kayıtlardan sonra `server.py` 8000 portunda yeni modelle
  yeniden başlatıldı.

### Çekinceler

- **Eski taban tek bir koşu.** Eski tarifin koşudan koşuya oynaması büyük: aynı tarif Fold 10'da
  eski 10 katlı koşuda %69,77, önceki telefon modelinde %76,22 vermiş. Eşli karşılaştırma eski
  tarifin tek bir koşusuna dayanıyor.
- **Yeni tarif de kat başına bir kez koşuldu** (sabit tohum); tohum değişkenliği ölçülmedi.
  Tekrarlanabilirlik yalnızca Fold 10'da bit düzeyinde gösterildi (resmi koşunun doğrulama eğrisi
  tarif denemesiyle aynı); diğer katlar ikinci kez koşulmadı.
- **Fold 10 bir kez önceden görüldü.** Bırakılan erken durdurma tarifiyle 14 Aralık'ta tek kat
  (Fold 10) koşulup test sonucu raporlandı (Keras %72,40 / %77,18;
  `results_10fold_v2_erken_durdurma/`). Tarif bundan sonra yalnızca doğrulama verisiyle
  değiştirildi; diğer dokuz kat resmi koşudan önce hiç değerlendirilmedi.
- **Eğitim–test açığı.** Son epoch'ta eğitim doğruluğu her katta yaklaşık %97,7; test ortalaması
  %69. Katlar arası yayılım hâlâ geniş (tek pencere %62,1–76,9).
- **Kat tanımları.** UrbanSound8K'nın resmi katlarında 5 kaynak kayıt (fsID) iki ayrı kata
  dağılmış; kat tanımlarına dokunulmadı. Doğrulama ile test katı arasında hiçbir katta ortak
  kaynak kayıt yok.
- **Ortam.** Eğitim CPU'da (i9-13900HX), Python 3.12.6 / TensorFlow 2.18.0; Mel özellikleri
  Python 3.9 / librosa 0.10.2.post1 ile çıkarıldı (3.12 ortamında librosa çalışmıyor). Yeni
  özellikler eski önbellekle 10 katın hepsinde 0,00002 dB içinde aynı. Toplam eğitim süresi
  6,5 saat (kat başına 32–45 dakika).
- **`--eval-deployed` artık yeni modeli değerlendirir.** `train_10fold_v2.py --eval-deployed`
  kökteki `model.tflite` dosyasını okur. `results_10fold_v2/deployed_model_fold10.*` dosyaları
  değişimden önce üretildi ve önceki modele aittir (içindeki `sha256` alanı `1cad3e67…`); bu
  komut yeniden çalıştırılırsa üzerlerine yeni modelin sonucu yazılır.

### Dosyalar

| Ne | Nerede |
|---|---|
| Karşılaştırma tabloları | `results_10fold_v2/karsilastirma.md`, `accuracies.csv`, `summary.json`, `karsilastirma_eslestirilmis.json`, `karsilastirma_sinif.csv` |
| Kat başına sonuç, tahmin olasılıkları, eğitim logları | `results_10fold_v2/fold{N}.json`, `fold{N}_probs.npz`, `logs/` |
| Kat başına quantize TFLite modeller | `results_10fold_v2/models/fold{N}/` (Keras ağırlıkları depoda değil) |
| Koşu kaydı (commit, donanım, komut) | `results_10fold_v2/run_info.json` |
| Tabloların bağımsız yeniden hesabı | `verify_10fold_v2.py` → `results_10fold_v2/bagimsiz_denetim.txt` |
| Tarif denemesi (yalnızca doğrulama verisi) | `tarif_denemeleri_v2/sabit30_kosinus/`, `analyze_recipe_trial.py` |
| Eski 10 katlı koşu | `results_10fold/` |
| Model değişimi doğrulaması | `olcum_loglari/2026-12-15_model_dogrulama/`, `verify_model_swap.py` |

---

## Sunucu için daha büyük CNN denemesi, seçenek A (15 Aralık 2026)

Çalışma planı 4. bölüm, seçenek A: aynı 64×30 Mel girdisiyle daha büyük bir CNN,
sıfırdan. **Bu bölümdeki bütün sayılar tek bir ayrımın doğrulama verisinden gelir; hiçbir test
katı yüklenmedi ve 10 katlı koşu yapılmadı.** Sayılar aday seçimi içindir, resmi sonuç değildir
ve 10 katlı tablolarla doğrudan karşılaştırılamaz.

**Ana sonuç.** Telefon modelinin üç büyütülmüş hâli (1,1 – 10,8 milyon parametre) aynı tarifle
eğitildi; hiçbiri doğrulamada telefon modelini geçmedi. Kayıt bazında (oylama) telefon modeli
%76,66; adaylar %74,45 (A), %68,52 (B) ve %67,83 (C). Önceden sabitlenen kural gereği 10 katlı
koşu başlatılmadı; sunucu modeli olarak seçenek A'dan bir aday önerilmedi.

### Ne denendi

Değişen tek şey mimarinin boyutu. Veri ve pencereleme (`cache_10fold_v2`), çoğaltma, mixup,
normalizasyon ve eğitim takvimi (sabit 30 epoch, 5 epoch ısınma, kosinüsle sıfıra, son epoch'un
ağırlıkları, tohum 52) telefon modeliyle aynı. Katman türleri de aynı (3×3 konvolüsyon,
BatchNorm, aynı residual blok, aynı başlık); tanımlar `server_models.py` içinde.

| Koşu | Mimari | Parametre | Çarpma-toplama (pencere başına) |
|---|---|---|---|
| Telefon | Conv 32 → Conv 64 → residual 128 → Dense 256 | 286 090 | – |
| A: geniş | Bütün kanallar 2 katı (64-128-256, Dense 512), derinlik aynı | 1 133 322 | 139 M |
| B: derin | Genişlik aynı; ek 128'lik residual blok, üçüncü havuzlama, iki 256'lık residual blok | 2 718 602 | 119 M |
| C: geniş ve derin | B'nin bütün kanalları 2 katı (Dense 512) | 10 848 010 | 473 M |

Ayrım: Fold 10 ayrımının eğitim katları (Fold 1–9). Eğitim 89 170 örnek (44 585 pencere ve birer
çoğaltılmış kopya); doğrulama 5 242 pencere, 861 kayıt, 143 kaynak kayıt (fsID bazında ayrılmış,
telefon tarif denemesindekiyle birebir aynı küme).

### Karar kuralı (aday sonuçlarından önce sabitlendi)

Bir aday telefon modelini "belirgin biçimde" geçmiş sayılır, eğer son epoch'ta kayıt bazında
doğrulama doğruluğu telefon modelinden (CPU referansı) en az 3,0 puan yüksekse **ve** kaynak
kayıt bazında eşli bootstrap ile (10 000 tekrar) farkın %95 aralığı sıfırı dışlıyorsa. Hiçbiri
geçmezse 10 katlı koşu başlatılmaz. Kural, adaylar eğitilmeden önce `analyze_arch_trial.py`
içine yazıldı.

### Sonuçlar (son epoch, doğrulama kümesi, %)

Fark ve aralık: kayıt bazında, aday − telefon (CPU referansı).

| Koşu | Pencere | Kayıt (oylama) | Fark | %95 aralık | Son 5 epoch ort. (pencere / kayıt) | Eğitim doğr. |
|---|---|---|---|---|---|---|
| Telefon, CPU (referans; `tarif_denemeleri_v2/sabit30_kosinus`) | 69,21 | 76,66 | – | – | 69,03 / 76,63 | 97,7 |
| Telefon, GPU (aynı mimari, yeni ortam) | 69,42 | 75,38 | −1,28 | [−10,45 ; +7,90] | 69,14 / 74,84 | 97,7 |
| A: geniş | 68,33 | 74,45 | −2,21 | [−5,24 ; +0,77] | 67,70 / 73,33 | 98,8 |
| B: derin | 61,96 | 68,52 | −8,13 | [−16,91 ; −0,75] | 61,61 / 68,25 | 98,6 |
| C: geniş ve derin | 62,08 | 67,83 | −8,83 | [−17,78 ; −0,88] | 61,96 / 68,08 | 98,6 |

- Kuralı geçen aday yok; üç aday da sayıca telefon modelinin altında.
- Telefonun GPU koşusu referans alındığında da sonuç aynı: A −0,93 [−9,54 ; +6,92],
  B −6,85 [−15,06 ; −0,25], C −7,55 [−15,99 ; −0,30].
- Adaylar arası (kayıt bazında): A − B +5,92 [−0,14 ; +13,31], A − C +6,62 [+0,28 ; +13,75],
  B − C +0,70 [−2,06 ; +3,48].
- Büyük ağlar eğitim verisini biraz daha iyi öğreniyor (eğitim doğruluğu %98,6–98,8'e karşı
  %97,7) ama yeni kaynak kayıtlara daha iyi genellemiyor; bu tarifte darboğaz kapasite değil.

Sınıf bazında doğrulama duyarlılığı (kayıt bazında, son epoch, %):

| Sınıf | Kayıt | Telefon CPU | Telefon GPU | A | B | C |
|---|---|---|---|---|---|---|
| air_conditioner | 91 | 29,7 | 27,5 | 31,9 | 23,1 | 19,8 |
| car_horn | 55 | 89,1 | 89,1 | 83,6 | 94,5 | 94,5 |
| children_playing | 89 | 91,0 | 87,6 | 91,0 | 91,0 | 89,9 |
| dog_bark | 89 | 87,6 | 91,0 | 89,9 | 88,8 | 87,6 |
| drilling | 118 | 86,4 | 85,6 | 82,2 | 74,6 | 76,3 |
| engine_idling | 91 | 80,2 | 47,3 | 71,4 | 26,4 | 27,5 |
| gun_shot | 40 | 97,5 | 97,5 | 97,5 | 97,5 | 100,0 |
| jackhammer | 103 | 63,1 | 56,3 | 55,3 | 53,4 | 47,6 |
| siren | 94 | 60,6 | 90,4 | 61,7 | 66,0 | 67,0 |
| street_music | 91 | 97,8 | 98,9 | 97,8 | 97,8 | 97,8 |

### Ortam

- Adaylar ekran kartında eğitildi: RTX 4070 Laptop (8 GB), Docker Desktop (WSL2), imaj
  `edgeassist-tf-gpu:2.18.0` (`docker/gpu/Dockerfile`; resmi `tensorflow/tensorflow:2.18.0-gpu`
  üzerine cuDNN 9.3, Keras 3.6.0, pandas, librosa). TensorFlow 2.18.0, deterministik işlemler
  açık. Keras ekran kartı görünce XLA derlemesini kendiliğinden açıyor ve deterministik kipte
  eğitim duruyor; `train_10fold_server.py` XLA'yı kapatıyor (CPU koşularında zaten kapalıydı).
  `train_10fold_v2.py` ve `train.py` değişmedi.
- Eğitim girdileri iki ortamda bit düzeyinde aynı: `x_train`, `y_train`, `x_val`, `y_val` ve ilk
  ağırlıkların SHA-256 özetleri Windows/CPU ile Docker/GPU'da eşit
  (`mimari_denemeleri_server/_girdi_ozetleri/`).
- Aynı mimari (telefon) GPU'da aynı tarifle eğitildiğinde eğitim kaybı 30 epoch boyunca en çok
  0,0023 farkla örtüşüyor ve son epoch doğrulama sonucu aralık içinde aynı (yukarıdaki tablo).
  Ancak iki koşu bit düzeyinde aynı değil: son epoch'ta doğrulama pencerelerinin yalnızca
  %80,3'ünde aynı kararı veriyorlar ve sınıf bazında büyük kaymalar var (`engine_idling` 80 → 47,
  `siren` 61 → 90).
- GPU'da tekrarlanabilirlik: B mimarisi 2 epoch'luk iki ayrı koşuda bit düzeyinde aynı doğrulama
  olasılıklarını ve ağırlıkları verdi.

### Çekinceler

- **Tek ayrım, aday başına tek koşu, yalnızca doğrulama.** Doğrulama kümesi küçük (143 kaynak
  kayıt) ve aynı mimarinin iki koşusu arasındaki fark bile ±8–10 puanlık bir aralık veriyor. Bu
  deneme birkaç puanlık bir farkı ayırt edemez; A için küçük bir gerçek kazanç dışlanamaz
  (telefonun GPU koşusuna göre aralık −9,5 / +6,9).
- **Sonuç bu tarife özgü.** Adaylara ayrı düzenlileştirme, çoğaltma ya da öğrenme oranı ayarı
  yapılmadı (değişen tek şey mimarinin boyutuydu). Bulgu "bu tarifle ağı büyütmek doğrulamada
  kazanç getirmiyor"dur; "daha büyük bir model yardımcı olamaz" anlamına gelmez.
- **B ve C yalnızca derinlik değil.** Üçüncü bir havuzlama katmanı da içeriyorlar.
- **`engine_idling` ve `siren` bu kümede kararsız.** Telefon modelinin kendi iki koşusu arasında
  da onlarca puan oynuyorlar; sınıf bazındaki farklar tek başına yorumlanmamalı.
- **Epoch süreleri karşılaştırılamaz.** Adaylar kısmen aynı anda koşuldu (A 91 sn, C 135–186 sn;
  B tek başına kaldığında 49 sn); süreler `mimari_denemeleri_server/ortam.json` içinde.
- **Test katlarında sonuç yok.** Adayların hiçbiri için test değerlendirmesi, quantize olmayan
  TFLite dışa aktarımı ya da sunucu işlemcisinde çıkarım süresi ölçümü yapılmadı; kural gereği
  o adımlara geçilmedi.

### Dosyalar

| Ne | Nerede |
|---|---|
| Karşılaştırma tablosu, sınıf bazında tablo, eğriler | `mimari_denemeleri_server/karsilastirma.md`, `karsilastirma.json`, `sinif_bazinda.csv`, `dogrulama_egrileri.csv`, `fig_dogrulama_egrileri.png/.pdf` |
| Koşu başına doğrulama sonucu, mimari dökümü, eğitim logu | `mimari_denemeleri_server/{telefon_gpu,A_genis,B_derin,C_genis_derin}/` |
| Ortam kaydı (imaj kimlikleri, paket sürümleri, betik özetleri, koşu komutu) | `mimari_denemeleri_server/ortam.json`, `pip_freeze_docker.txt`, `docker/gpu/Dockerfile` |
| Mimari tanımları, eğitim sarmalayıcısı, çözümleme | `server_models.py`, `train_10fold_server.py`, `analyze_arch_trial.py` |
| Depoda olmayanlar | Epoch başına doğrulama olasılıkları (`*_val_epochs.npz`) ve Keras ağırlıkları (`.gitignore`); karşılaştırma tablosu bu olasılıklardan üretildiği için yalnızca depodan yeniden üretilemez |

---

## Ön eğitimli sunucu modeli adayları, seçenek B: doğrulama elemesi (15 Aralık 2026)

Çalışma planı 4. bölüm, seçenek B: AudioSet ile ön eğitilmiş iki model.
**Bu bölümdeki bütün sayılar tek bir ayrımın doğrulama verisinden gelir; hiçbir test katı
yüklenmedi.** Sayılar yalnızca hangi adayın 10 kata gireceğini belirlemek içindir, resmi sonuç
değildir ve 10 katlı tablolarla doğrudan karşılaştırılamaz. Resmi 10 kat sonuçları (yalnızca
CNN14) ayrı bir bölüm olarak eklenecek.

**Ana sonuç.** PANNs CNN14 (ince ayar) doğrulamada kayıt bazında %86,88 verdi (telefon modeli
%76,66; +10,22 puan) ve elemeyi geçti. YAMNet (gövde donuk) %79,09 verdi (+2,44 puan) ve 3 puanlık
eşiğin altında kaldı (681/861 doğru; eşik için 686 gerekiyordu). Önceden sabitlenen kural gereği
yalnızca CNN14 için resmi 10 kat koşulur; YAMNet koşulmaz.

### Adaylar

Ayrım, veri ve doğrulama kümesi telefon tarif denemesiyle aynı: Fold 1–9, 89 170 eğitim örneği
(44 585 pencere ve birer çoğaltılmış kopya), doğrulama 5 242 pencere / 861 kayıt / 143 kaynak
kayıt, tohum 52. Pencereler ham ses olarak yeniden üretildi (`cache_10fold_wave/`); telefon
tarifindeki Mel maskelemesi bu modellere uygulanamadığı için çoğaltılmış kopya yalnızca ses
çoğaltmalarını içerir.

| | YAMNet, gövde donuk | PANNs CNN14 (16 kHz), ince ayar |
|---|---|---|
| Ağırlıklar | `yamnet.h5` (tensorflow/models; depo Apache 2.0) | `Cnn14_16k_mAP=0.438.pth` (Zenodo 3987831, CC BY 4.0; kod MIT) |
| Ön eğitim verisi | AudioSet, 521 sınıf | AudioSet, 527 sınıf |
| Girdi | Pencerenin ilk 15 600 örneği → 96×64 log-Mel → 1024 boyutlu gömme | Pencerenin tamamı (16 000 örnek) → 101 kare × 64 Mel |
| Eğitilen | Yalnızca başlık: Dense 256 → Dropout 0,5 → Dense 10 (264 970 parametre) | Bütün katmanlar (79 694 282 parametre) ve yeni 10 sınıflı çıkış katmanı |
| Toplam parametre | 4 016 339 | 79 973 898 (279 616'sı donuk ön işleme) |
| Tarif | Telefon tarifi aynen (`train_10fold_v2.run_fold`): 30 epoch, tepe 1e-3, gömmeler üzerinde min–max ve mixup | 10 epoch (2 ısınma, 8 kosinüs), tepe 1e-4, Adam, batch 64, etiket yumuşatma 0,1, dalga biçiminde mixup (telefonla aynı eşleşmeler ve λ) |
| Ortam | TensorFlow 2.18, CPU | PyTorch 2.5.1+cu121, RTX 4070 Laptop, float32, cuDNN deterministik |
| Eğitim süresi | 3,1 dk | 45,5 dk |

Tarifler ve kural, adaylar indirilmeden önce `on_egitimli_denemeleri_server/ON_KAYIT.md` içine
yazıldı; doğrulama sonucuna bakılarak ayar değiştirilmedi.

### Karar kuralı (aday sonuçlarından önce sabitlendi)

Son epoch'ta kayıt bazında doğrulama doğruluğu telefon modelinden (76,66) en az 3,0 puan yüksek
olan aday 10 kata geçer. Farkın %95 aralığı (kaynak kayıt bazında eşli bootstrap, 10 000 tekrar)
raporlanır ama geçme şartı değildir; asıl karşılaştırma 10 katta, kat bazında eşli yapılır.

### Sonuçlar (son epoch, doğrulama kümesi, %)

Fark ve aralık: aday − telefon.

| Model | Pencere | Kayıt (oylama) | Kayıtta fark | %95 aralık | Pencerede fark | %95 aralık | Eğitim doğr. | Eleme |
|---|---|---|---|---|---|---|---|---|
| Telefon modeli (`tarif_denemeleri_v2/sabit30_kosinus`) | 69,21 | 76,66 (660/861) | – | – | – | – | 97,7 | – |
| YAMNet (donuk) + başlık | 71,29 | 79,09 (681/861) | +2,44 | [−9,10 ; +13,02] | +2,08 | [−8,28 ; +12,81] | 87,2 | geçmedi |
| CNN14 (ince ayar) | 83,38 | 86,88 (748/861) | +10,22 | [+2,09 ; +19,24] | +14,17 | [+6,30 ; +23,21] | 94,4 | geçti |

- CNN14 − YAMNet: kayıt bazında +7,78 [+0,00 ; +16,99], pencere bazında +12,09 [+4,94 ; +21,00].
- CNN14'ün kayıt bazında doğrulama eğrisi 2. epoch'tan sonra düz: 79,6 – 84,6 – 84,9 – 86,8 – 86,3
  – 86,8 – 85,9 – 86,1 – 85,8 – 86,9.
- Telefon modeliyle aynı kararı verdikleri pencere oranı: YAMNet %66,8, CNN14 %72,3.

Sınıf bazında doğrulama duyarlılığı (kayıt bazında, son epoch, %):

| Sınıf | Kayıt | Telefon | YAMNet | CNN14 |
|---|---|---|---|---|
| air_conditioner | 91 | 29,7 | 35,2 | 54,9 |
| car_horn | 55 | 89,1 | 89,1 | 92,7 |
| children_playing | 89 | 91,0 | 82,0 | 89,9 |
| dog_bark | 89 | 87,6 | 87,6 | 94,4 |
| drilling | 118 | 86,4 | 81,4 | 72,9 |
| engine_idling | 91 | 80,2 | 56,0 | 100,0 |
| gun_shot | 40 | 97,5 | 97,5 | 97,5 |
| jackhammer | 103 | 63,1 | 85,4 | 85,4 |
| siren | 94 | 60,6 | 91,5 | 95,7 |
| street_music | 91 | 97,8 | 97,8 | 97,8 |

CNN14'ün kazancı az sayıda kaynak kayıtta toplanıyor: 143 kaynağın 24'ünde telefon modelinden
daha iyi, 10'unda daha kötü, 109'unda eşit. Net 88 kayıtlık kazancın 46'sı telefon modelinin hiç
bilemediği iki kaynaktan geliyor (fsID 157868: 28 kayıt, 78651: 18 kayıt). CNN14'ün en çok
kaybettiği iki kaynak fsID 34621 (22 kayıtta 9 doğru; telefon 17) ve 58937 (16 kayıtta 1 doğru;
telefon 9).

### Sunucu işlemcisinde pencere başına çıkarım süresi

13th Gen Intel Core i9-13900HX, batch 1, 20 ısınma çağrısından sonra 200 pencere; medyan
(parantez içinde %95), ms. Telefon modeli hazır 64×30 Mel girdisinden olasılığa (sunucunun bugün
yaptığı iş); adaylar 1 sn'lik ham pencereden olasılığa (ön işleme dahil), eğitildikleri çatıda,
quantize edilmeden.

| Model | 1 iş parçacığı | 4 iş parçacığı |
|---|---|---|
| Telefon modeli (quantize TFLite) | 0,27 (0,35) | 0,10 (0,13) |
| YAMNet + başlık (TensorFlow) | 3,11 (4,31) | 3,36 (4,16) |
| CNN14 (PyTorch) | 57,7 (62,6) | 23,1 (25,7) |

### Denetimler

- **Ham ses önbelleği:** 10 katın hepsinde yeniden üretilen pencerelerin Mel'i `cache_10fold_v2`
  ile sıfır farkla aynı (özgün pencere, çoğaltılmış kopya ve orta pencere); pencere düzeni aynı.
- **YAMNet:** 110 ağırlık dizisinin hepsi yüklendi (3 751 369 değer); ön işleme resmi `features.py`
  ile bit düzeyinde aynı; eğitim pencerelerinde beklenen AudioSet sınıflarını veriyor.
- **CNN14:** kontrol noktasının MD5 özeti Zenodo kaydıyla aynı; 84 dizi `strict=True` ile yüklendi.
  Dosya eski PyTorch biçiminde olduğu için güvenli kip kapatılmadan, yalnızca dosyada geçen sekiz
  kurucuya izin veren kısıtlı bir okuyucuyla açıldı. Veri sırası, mixup eşleşmeleri ve λ dizisi
  telefon tarifiyle aynı (ayrı kodla karşılaştırıldı).
- **Sonuçlar** saklanan doğrulama olasılıklarından ayrı kodla yeniden hesaplandı; doğruluklar
  birebir aynı, aralık uçları farklı tohumla en çok 0,4 puan oynuyor.
- **Tekrarlanabilirlik (CNN14):** 2 epoch × 30 adımlık duman denemesi iki ayrı süreçte bit
  düzeyinde aynı ağırlıkları verdi. 10 epoch'luk koşunun kendisi ikinci kez çalıştırılmadı; resmi
  koşunun Fold 10'u aynı ayrım olduğu için bunun denetimi orada yapılır.

### Çekinceler

- **Tek ayrım, aday başına tek koşu, yalnızca doğrulama.** Doğrulama kümesi küçük (143 kaynak
  kayıt); aralıklar geniş ve CNN14 − YAMNet aralığının alt ucu sıfırda.
- **CNN14'ün kazancı birkaç kaynak kayda yoğun** (yukarıda). Resmi karşılaştırma 10 katta ve
  kaynak kayıt bazında ayrıca raporlanır.
- **YAMNet'in başlık tarifi gömmelere göre ayarlanmadı.** Telefon tarifindeki genel min–max
  normalizasyon gömmeleri çok küçük değerlere indiriyor ve eğitim doğruluğu %87'de kalıyor. Ön
  kayıttaki kural gereği tarife dokunulmadı; sonuç "YAMNet bu tarifle eşiği geçmedi" demektir,
  YAMNet'in ulaşabileceği en iyi değer değildir.
- **Dış veri.** İki model de AudioSet (YouTube) ile ön eğitilmiş; AudioSet sınıfları
  UrbanSound8K'nın on sınıfını da kapsıyor. UrbanSound8K (Freesound) ile kayıt düzeyinde örtüşme
  olup olmadığı doğrulanmadı. Makalede karşılaştırma yapılırken ayrıca belirtilmeli.
- **Yalnızca ham ses yolunda çalışır.** Adaylar sunucuda ham ses ister (5. bölüm); bugünkü Mel
  yoluna konamazlar. `server.py` ve uygulama bu aşamada değişmedi.
- **`drilling` CNN14'te daha kötü** (86,4 → 72,9); `engine_idling` ve `siren` bu kümede telefon
  modelinin kendi koşuları arasında da onlarca puan oynuyor, sınıf bazındaki farklar tek başına
  yorumlanmamalı.
- **YAMNet ağırlık dosyası için ayrı bir lisans metni doğrulanmadı** (depo Apache 2.0).

### Dosyalar

| Ne | Nerede |
|---|---|
| Ön kayıt (protokol, kural, tarifler, uygulama notları, resmi 10 kat notları) | `on_egitimli_denemeleri_server/ON_KAYIT.md` |
| Karşılaştırma tablosu, sınıf bazında tablo, eğriler | `on_egitimli_denemeleri_server/karsilastirma.md`, `karsilastirma.json`, `sinif_bazinda.csv`, `dogrulama_egrileri.csv`, `fig_dogrulama_egrileri.png/.pdf` |
| Aday başına doğrulama sonucu, model dökümü, eğitim logu | `on_egitimli_denemeleri_server/{yamnet_donuk,cnn14_ince_ayar}/` |
| Denetim çıktıları, çıkarım süresi, indirilenlerin kaynak / özet / lisans listesi | `on_egitimli_denemeleri_server/yamnet_denetim.json`, `cnn14_denetim.json`, `cikarim_suresi.json`, `indirilenler.json` |
| Betikler | `build_wave_cache.py`, `yamnet_server.py`, `cnn14_server.py`, `analyze_pretrained_trial.py`, `measure_server_inference.py`, `analyze_server_10fold.py` |
| Depoda olmayanlar (`.gitignore`) | Ham ses önbelleği (`cache_10fold_wave/`, 7,1 GB), YAMNet gömmeleri (`cache_10fold_yamnet/`), indirilen ağırlıklar (`pretrained_models/`, 357 MB), eğitilmiş ağırlıklar (`*.pth`, `*.weights.h5`) ve epoch başına doğrulama olasılıkları (`*_val_epochs.npz`); karşılaştırma tablosu bu olasılıklardan üretildiği için yalnızca depodan yeniden üretilemez |

## Sunucu modeli (PANNs CNN14, ince ayar): resmi 10 kat (15–16 Aralık 2026)

### Ana sonuç

AudioSet ile ön eğitilmiş CNN14, ince ayardan sonra resmi 10 katta tek pencerede **%78,71 ± 5,00**,
pencere oylamasında **%81,86 ± 4,80** verdi. Telefon modeline (68,87 ± 5,46 / 72,88 ± 5,85) göre
kat bazında eşli fark tek pencerede **+9,83 puan** (%95 aralık +7,55 ; +12,12), oylamada
**+8,98 puan** (%95 aralık +6,77 ; +11,20); 10 katın 10'unda daha yüksek. YAMNet doğrulama
elemesini geçemediği için 10 kat koşulmadı (önceki bölüm).

### Ne yapıldı

- **Koşu:** `cnn14_server.py train --folds 10 1 2 3 4 5 6 7 8 9 --same-split-dir results_10fold_v2
  --expect-val-from on_egitimli_denemeleri_server/cnn14_ince_ayar --out results_10fold_server`;
  15 Aralık 21:01 – 16 Aralık 03:37, ekran kartında (RTX 4070 Laptop), toplam 395 dakika, kat başına
  39–40 dakika. Kod sürümü `3c75c95`, izlenen dosyalarda değişiklik yok.
- **Tarif:** Doğrulama denemesindekiyle aynı ve koşudan önce `ON_KAYIT.md` içinde sabitlendi (10 epoch,
  2 epoch ısınma + kosinüs, tepe öğrenme oranı 1e-4, batch 64, son epoch'un ağırlıkları). Test
  sonuçları görüldükten sonra hiçbir ayar değişmedi.
- **Veri ve değerlendirme:** Telefon koşusuyla aynı pencereler (ham ses hâli), aynı kaynak bazlı
  doğrulama ayrımı, aynı üç ölçüt (tek orta pencere, pencere oylaması, pencere bazında). İki koşuda
  test kayıtları, etiketler ve pencere düzeni birebir aynı.
- **Karşılaştırma tabanı:** `results_10fold_v2/` (telefon modeli, Keras float, sabit 30 epoch tarifi).

### Modeller

| Model | Parametre | Dosya boyutu | Tek pencere | Oylama | Oylamada eşli fark | %95 aralık | İşlemci, pencere başına (1 / 4 iş parçacığı, medyan ms) |
|---|---|---|---|---|---|---|---|
| Telefon modeli (Mel girdisi, quantize TFLite) | 286 090 | 0,30 MB | 68,87 ± 5,46 | 72,88 ± 5,85 | – | – | 0,24 / 0,11 |
| CNN14 ince ayar (ham ses, PyTorch float32) | 79 973 898 | 320 MB | 78,71 ± 5,00 | 81,86 ± 4,80 | +8,98 | +6,77 ; +11,20 | 57,55 / 23,57 |

Telefon satırındaki doğruluklar Keras (float) modelindendir. Süre, telefon modelinde hazır Mel
girdisinden, CNN14'te 1 sn'lik ham pencereden (STFT/log-Mel dahil) olasılığa kadardır.

### Kat bazında (%)

| Test katı | Kayıt | Tek pencere: telefon | CNN14 | fark | Oylama: telefon | CNN14 | fark |
|---|---|---|---|---|---|---|---|
| 1 | 873 | 69,07 | 76,86 | +7,79 | 75,14 | 80,53 | +5,38 |
| 2 | 888 | 63,74 | 71,96 | +8,22 | 66,89 | 75,90 | +9,01 |
| 3 | 925 | 62,05 | 70,59 | +8,54 | 65,08 | 73,30 | +8,22 |
| 4 | 990 | 63,43 | 80,00 | +16,57 | 70,30 | 84,04 | +13,74 |
| 5 | 936 | 76,07 | 83,65 | +7,59 | 80,56 | 87,29 | +6,73 |
| 6 | 823 | 70,84 | 84,57 | +13,73 | 75,21 | 87,12 | +11,91 |
| 7 | 838 | 71,00 | 78,28 | +7,28 | 75,18 | 82,34 | +7,16 |
| 8 | 806 | 63,40 | 75,56 | +12,16 | 64,64 | 78,54 | +13,90 |
| 9 | 816 | 72,18 | 81,00 | +8,82 | 75,49 | 82,97 | +7,48 |
| 10 | 837 | 76,94 | 84,59 | +7,65 | 80,29 | 86,62 | +6,33 |
| **Ortalama ± std** | | 68,87 ± 5,46 | 78,71 ± 5,00 | +9,83 | 72,88 ± 5,85 | 81,86 ± 4,80 | +8,98 |

### Kat bazında eşli karşılaştırma (CNN14 − telefon, puan)

%95 aralık 10 katın farkları üzerinden t dağılımıyla (serbestlik derecesi 9).

| Ölçüt | Ortalama fark | Farkların std'si | %95 aralık | İyileşen kat |
|---|---|---|---|---|
| Tek pencere | +9,83 | 3,19 | +7,55 ; +12,12 | 10/10 |
| Pencere oylaması | +8,98 | 3,10 | +6,77 ; +11,20 | 10/10 |
| Pencere bazında | +11,31 | 2,69 | +9,39 ; +13,24 | 10/10 |

### Sınıf bazında (pencere oylaması, 10 katın 8732 kaydı havuzlanmış)

| Sınıf | Kayıt | Duyarlılık: telefon | CNN14 | fark | F1: telefon | CNN14 |
|---|---|---|---|---|---|---|
| air_conditioner | 1000 | 39,00 | 52,30 | +13,30 | 49,43 | 60,85 |
| car_horn | 429 | 81,12 | 84,38 | +3,26 | 89,12 | 88,94 |
| children_playing | 1000 | 88,30 | 92,30 | +4,00 | 78,91 | 88,79 |
| dog_bark | 1000 | 88,10 | 93,40 | +5,30 | 82,53 | 86,16 |
| drilling | 1000 | 77,10 | 79,90 | +2,80 | 67,34 | 78,41 |
| engine_idling | 1000 | 55,40 | 79,80 | +24,40 | 61,76 | 80,20 |
| gun_shot | 374 | 93,58 | 94,65 | +1,07 | 96,02 | 96,99 |
| jackhammer | 1000 | 56,00 | 71,40 | +15,40 | 59,93 | 73,38 |
| siren | 929 | 80,09 | 89,13 | +9,04 | 81,76 | 88,60 |
| street_music | 1000 | 87,90 | 91,10 | +3,20 | 78,83 | 86,31 |

Duyarlılık on sınıfın hepsinde arttı; en büyük kazanç `engine_idling`, `jackhammer` ve
`air_conditioner` sınıflarında. `air_conditioner` hâlâ en zayıf sınıf (%52,3; en sık `dog_bark`,
`engine_idling` ve `street_music` ile karışıyor). `car_horn` için F1 değişmedi (kesinlik 98,9 → 94,0).
Tek pencere tablosu ve kesinlik değerleri `results_10fold_server/karsilastirma.md` içinde.

### Kazancın kaynak kayıtlara dağılımı (pencere oylaması)

8732 kayıt 1297 kaynak kayıttan (fsID) geliyor.

- **Kayıt bazında:** ikisi de doğru 6008, yalnız CNN14 doğru 1138, yalnız telefon doğru 352, ikisi
  de yanlış 1234. Havuzlanmış fark +9,00 puan (kaynak bazlı bootstrap %95 aralık +6,57 ; +11,53).
- **Kaynak bazında:** CNN14 269 kaynakta daha iyi, 108 kaynakta daha kötü, 920 kaynakta eşit (835
  kaynakta iki model de bütün kayıtları doğru). Kazanılan 1042, kaybedilen 256, net +786 kayıt.
- **Yoğunlaşma:** Net kazancın yarısı en çok kazandıran 17 kaynaktan, %80'i 42 kaynaktan geliyor.
  En çok kazandıran 10 kaynak çıkarılınca havuzlanmış fark +6,13, 20 kaynak çıkarılınca +4,28 puan.
  Kaynaklar eşit ağırlıklı alınırsa ortalama fark +6,34 puan.
- **En büyük tekil kaynaklar:** fsID 125678 (`jackhammer`, 45 kayıt: 0 → 44), 204240
  (`air_conditioner`, 34: 0 → 33), 171305 (`jackhammer`, 31: 0 → 31). En büyük kayıplar: 167464,
  146714 (`air_conditioner`) ve 34621 (`drilling`), her biri −10 kayıt.

Tam liste `results_10fold_server/kaynak_kayit_bazinda.csv`.

### Fold 10 modeli (sunucu adayı: Fold 1–9 eğitim, Fold 10 test; 837 kayıt, 5314 pencere)

| Model | Tek pencere | Oylama | Pencere bazında |
|---|---|---|---|
| CNN14 ince ayar (PyTorch, float32) | 84,59 | 86,62 | 82,99 |
| Telefondaki model (quantize TFLite, kökteki `model.tflite`) | 77,18 | 80,05 | 73,65 |
| Telefon modeli, Keras (float) | 76,94 | 80,29 | 73,60 |

Oylamada telefondaki modele göre: ikisi de doğru 641, yalnız CNN14 doğru 84, yalnız telefon doğru 29,
ikisi de yanlış 83; 124 kaynağın 28'inde CNN14 daha iyi, 9'unda daha kötü. Net 55 kayıtlık kazancın
34'ü `engine_idling` sınıfından (59,14 → 95,70), 20'si tek bir kaynaktan (fsID 15544). Aday ağırlık
dosyası `results_10fold_server/models/fold10/model_state.pth` (319 988 858 bayt, sha256
`2a26b228de222b96…`); doğrulama denemesinin ağırlık dosyasıyla bayt bayt aynı.

### Sunucu işlemcisinde çıkarım süresi

i9-13900HX, batch 1, 20 ısınma + 200 ölçüm, ekran kartı kullanılmadı; CNN14 için resmi Fold 10
ağırlıkları. 16 Aralık 08:15–08:19 arasında üç kez ölçüldü; tabloda üç tekrarın medyanı olan ikinci
tekrar kullanıldı.

| Ölçüm | Telefon TFLite, 1 / 4 iş parçacığı (medyan ms) | CNN14, 1 / 4 iş parçacığı (medyan ms) | CNN14 %95 (1 / 4) |
|---|---|---|---|
| Tekrar 1 (`cikarim_suresi.json`) | 0,24 / 0,22 | 65,58 / 40,52 | 105,11 / 56,11 |
| Tekrar 2 (`cikarim_suresi_tekrar2.json`) | 0,24 / 0,11 | 57,55 / 23,57 | 85,24 / 26,10 |
| Tekrar 3 (`cikarim_suresi_tekrar3.json`) | 0,27 / 0,10 | 55,00 / 22,86 | 58,02 / 24,93 |
| Doğrulama denemesi (15 Aralık, aynı ağırlıklar) | 0,27 / 0,10 | 57,74 / 23,14 | 62,59 / 25,74 |

İlk tekrar belirgin biçimde yavaş ve dağınık çıktı; ölçümden hemen sonra işlemci yükü %0–3'tü, neden
saptanamadı. CNN14 pencere başına telefon modelinden yaklaşık 210–240 kat yavaş, ama 4 iş parçacığıyla
uygulamanın 0,25 sn'lik pencere adımının (250 ms) altında.

### Denetimler

- **Fold 10 doğrulama sonucu** doğrulama denemesiyle bit düzeyinde aynı (10 epoch'un kayıp ve
  doğruluk değerleri, son epoch olasılıkları; en büyük fark 0). Böylece tarifin bu ekran kartında
  koşudan koşuya tekrarlanabildiği Fold 10 için gösterildi.
- **Tablolar** olasılık dosyalarından, çözümleme ve eğitim betikleri içe aktarılmadan ayrı kodla
  yeniden hesaplandı; kat bazında değerler, ortalamalar, eşli farklar ve aralıklar, sınıf bazında
  duyarlılıklar, kaynak sayımları ve Fold 10 karşılaştırması birebir tuttu.
- **Test kümesi:** 8732 kaydın her biri tam bir kez test edildi; etiket, kat ve fsID veri setinin
  metadata dosyasıyla aynı. Olasılık satırları 1'e toplanıyor, NaN yok.
- **Ağırlıklar:** 10 katın ağırlık dosyalarının sha256 özeti kat sonuç dosyalarındaki değerle aynı.
- **Doğrulama ayrımı** her katta telefon koşusundakiyle aynı; hiçbir katta doğrulama ile test
  arasında ortak kaynak kayıt yok. Eğitim sırasında PyTorch uyarısı yok.
- **Çözümleme betiği** (`analyze_server_10fold.py`) koşudan önce commit edildi (`3c75c95`); yöntem
  test sonuçları görüldükten sonra seçilmedi.

### Çekinceler

- **Dış veri.** CNN14, AudioSet (YouTube) ile ön eğitilmiş; AudioSet sınıfları UrbanSound8K'nın on
  sınıfını da kapsıyor. UrbanSound8K (Freesound) ile kayıt düzeyinde örtüşme olup olmadığı
  doğrulanmadı. Telefon modeli sıfırdan eğitildi; karşılaştırma "aynı veriyle daha büyük model"
  değil, "ön eğitimli büyük model" karşılaştırmasıdır ve makalede böyle belirtilmeli.
- **Tarifler farklı.** CNN14 telefon tarifini kullanmıyor (farklı çatı, öğrenme oranı, epoch sayısı,
  ham ses girdisi); ortak olan veri, pencereler, doğrulama ayrımı ve değerlendirme.
- **Eleme kümesi test katlarının içinde.** CNN14'ün 10 kata geçme kararı, Fold 1–9'dan ayrılan 861
  kayıtlık doğrulama kümesiyle verildi; bu kayıtlar resmi koşuda kendi katlarında test verisidir.
  Tarif bu kümeyle ayarlanmadı (yalnızca geç/kal kararı verildi); Fold 10 bu etkiden bağımsızdır.
  Aynı durum telefon tarifinin seçimi için de geçerli.
- **Kazanç kaynak kayıtlara eşit dağılmıyor.** Net kazancın yarısı 17 kaynaktan geliyor; kaynak
  bazında eşit ağırlıkla fark +6,34 puan. CNN14 108 kaynakta telefon modelinden kötü.
- **Kat başına tek koşu.** Tohum başına bir kez koşuldu; tohumdan tohuma oynama ölçülmedi.
- **Resmi katların yapısı:** 5 kaynak kayıt iki ayrı kata dağılmış (Fold 10'da yok); kat tanımlarına
  dokunulmadı.
- **Yalnızca ham ses yolunda çalışır.** CNN14 sunucuda 1 sn'lik ham ses ister (5. bölüm); bugünkü Mel
  yoluna konamaz. `server.py`, uygulama, `model.tflite` ve `norm_params.json` değişmedi; sunucu hâlâ
  telefon modeliyle çalışıyor.
- **Çıkarım süresi** modelin kendisi içindir; ağ, ses çözme ve istek işleme süreleri dahil değil.
  Model quantize edilmedi ve ekran kartında ölçülmedi.

### Dosyalar

| Ne | Nerede |
|---|---|
| Karşılaştırma tabloları | `results_10fold_server/karsilastirma.md`, `karsilastirma.json`, `kat_bazinda.csv`, `sinif_bazinda.csv`, `kaynak_kayit_bazinda.csv` |
| Kat sonuçları ve olasılıklar | `results_10fold_server/fold{N}.json`, `fold{N}_probs.npz`, `summary.json`, `accuracies.csv` |
| Koşu kaydı, Fold 10 denetimi, eğitim logları | `results_10fold_server/run_info.json`, `fold10_val_check.json`, `logs/` |
| Çıkarım süresi (üç tekrar) | `results_10fold_server/cikarim_suresi.json`, `cikarim_suresi_tekrar2.json`, `cikarim_suresi_tekrar3.json` |
| Ön kayıt | `on_egitimli_denemeleri_server/ON_KAYIT.md` ("Resmi 10 kat: CNN14") |
| Betikler | `cnn14_server.py`, `analyze_server_10fold.py`, `measure_server_inference.py` |
| Depoda olmayanlar (`.gitignore`) | 10 katın ağırlıkları (`results_10fold_server/models/fold{N}/model_state.pth`, kat başına 320 MB, toplam 3,0 GB), ham ses önbelleği, indirilen ön eğitimli ağırlıklar |

## Ham ses yolu ve pencere başına RMS eşitleme (16 Aralık 2026)

Cloud yolu artık 1 sn'lik ham sesi (16 kHz, PCM16, 32 000 bayt) gönderebiliyor; sunucu Fold 10 CNN14
modelini çalıştırıyor, telefon bu yolda Mel çıkarmıyor. Eski Mel uç noktası ve küçük model duruyor.
Denemeler bilgisayarda ve emülatörde yapıldı; telefonda yalnızca bir ton testi var (17 Aralık, aşağıda).

### Neden RMS eşitleme

CNN14 mutlak ses düzeyiyle çalışır. 15 Aralık telefon kaydında sesli pencerelerin RMS medyanı 0,0026,
eğitim pencerelerinde 0,051: telefon yaklaşık 26 dB kısık. Eşitlemesiz CNN14 bu düzeyde telefon modelinin
altına iniyor. Sunucu bu yüzden her pencereyi `hedef / max(rms, 0,0003)` ile çarpıyor (hedef: o katın eğitim
pencerelerinin RMS medyanı; sunucuda 0,051255). Tanım ve durma kuralı hiçbir eşitlemeli test sonucu
görülmeden yazıldı ve commit edildi (`15702f6`, `on_egitimli_denemeleri_server/ON_KAYIT.md`).

### 10 kat, saklanan ağırlıklarla (eğitim yok; %, ort. ± std)

| Koşul | Tek pencere | Pencere oylaması | Pencere bazında |
|---|---|---|---|
| Telefon modeli, özgün düzey (resmi) | 68,87 ± 5,46 | 72,88 ± 5,85 | 66,43 ± 5,55 |
| Telefon modeli, −26 dB | 68,81 ± 5,56 | 72,97 ± 5,96 | 66,46 ± 5,53 |
| CNN14 eşitlemesiz, özgün düzey (resmi) | 78,71 ± 5,00 | 81,86 ± 4,80 | 77,75 ± 4,81 |
| **CNN14 + eşitleme, özgün düzey** | 78,25 ± 3,63 | 81,50 ± 3,97 | 76,83 ± 3,72 |
| **CNN14 + eşitleme, −26 dB** | 78,02 ± 3,70 | 81,19 ± 3,90 | 76,61 ± 3,83 |
| CNN14 eşitlemesiz, −26 dB | 60,01 ± 4,47 | 62,90 ± 4,79 | 58,84 ± 3,96 |

Durma kuralı: özgün düzeyde oylama 81,86 → 81,50; düşüş 0,36 puan, sınır 1,5. Sınır aşılmadı.

Kat bazında eşli farklar (pencere oylaması, puan, %95 aralık, t dağılımı):

| Karşılaştırma | Fark | %95 aralık | İyileşen kat |
|---|---|---|---|
| Özgün düzey: CNN14 + eşitleme − telefon | +8,62 | +5,51 ; +11,73 | 10 / 10 |
| −26 dB: CNN14 + eşitleme − telefon (aynı girdi) | +8,22 | +5,13 ; +11,31 | 10 / 10 |
| Özgün düzey: eşitlemeli − eşitlemesiz CNN14 | −0,36 | −1,64 ; +0,92 | 3 / 10 |
| Eşitlemeli CNN14: −26 dB − özgün düzey | −0,31 | −0,50 ; −0,12 | 1 / 10 |
| Telefon modeli: −26 dB − özgün düzey | +0,09 | −0,22 ; +0,40 | 4 / 10 |

Sınıf bazında duyarlılık (pencere oylaması, 8732 kayıt havuzlanmış, %):

| Sınıf | Telefon, özgün | Telefon, −26 dB | CNN14 eşitlemesiz, özgün | CNN14 + eşitleme, özgün | CNN14 + eşitleme, −26 dB |
|---|---|---|---|---|---|
| air_conditioner | 39,00 | 39,90 | 52,30 | 51,40 | 50,50 |
| car_horn | 81,12 | 81,59 | 84,38 | 86,71 | 85,78 |
| children_playing | 88,30 | 88,20 | 92,30 | 91,00 | 90,30 |
| dog_bark | 88,10 | 88,00 | 93,40 | 91,90 | 92,10 |
| drilling | 77,10 | 77,20 | 79,90 | 80,20 | 80,10 |
| engine_idling | 55,40 | 55,00 | 79,80 | 75,80 | 75,70 |
| gun_shot | 93,58 | 94,39 | 94,65 | 93,85 | 94,39 |
| jackhammer | 56,00 | 56,00 | 71,40 | 74,10 | 74,10 |
| siren | 80,09 | 80,19 | 89,13 | 89,02 | 88,27 |
| street_music | 87,90 | 87,60 | 91,10 | 92,10 | 91,90 |

Eşitlemenin en büyük bedeli engine_idling'de (79,80 → 75,80), en büyük kazancı jackhammer'da (71,40 →
74,10). F1 ve tek pencere tabloları: `results_10fold_server_rms/karsilastirma.md`.

**Fold 10 (sunucudaki model), eşitlemeyle:** oylama özgün düzeyde 84,95, −26 dB'de 84,35; eşitlemesiz 86,62;
telefon modeli 80,29.

### Sunucu

- **Saklanan olasılıklarla eşleşme.** Fold 10'un 5314 ham penceresi `/predict_raw` üzerinden geçirildi:
  eşitlemeli değerlendirmede saklanan olasılıklarla aynı karar 5314 / 5314 (fark medyanı 1,2e-4, en büyük
  0,016; saklananlar ekran kartında, sunucu işlemcide hesaplıyor). Aynı modelin doğrudan çağrısıyla bit
  düzeyinde aynı. Eski `/predict` 500 pencerede önceki sürümle bit düzeyinde aynı.
- **Süreler (medyan):** ön işleme 1,15 ms, model 22,5 ms, sunucuda sıra bekleme 0,05 ms (istekler art arda).
- **Çıkarım `/ping`'i tıkamıyor** (bu bilgisayar içinden, koşul başına 40 sn, ms):

| Koşul | Ayrı iş parçacığı (yeni), p50 / p95 | Olay döngüsünde (eski), p50 / p95 |
|---|---|---|
| Boşta | 0,79 / 1,41 | 0,84 / 1,63 |
| Ham ses, saniyede 4 istek | 0,83 / 1,38 | 0,89 / 19,64 |
| Ham ses, aralıksız | 1,02 / 1,59 | 18,96 / 43,54 |
| Mel, aralıksız | 0,95 / 1,77 | 1,55 / 2,82 |

  Eski düzende RTT, sunucunun kendi çıkarım süresini de ölçerdi. Aralıksız koşuda CNN14 yeni düzende
  daha yavaştı (pencere medyanı 45 ms, eskide 27 ms); nedeni araştırılmadı.

### Uygulama

- **Cloud yolu** ekrandan seçiliyor: ham ses (CNN14) ya da Mel (aynı model). Log'da `path` = `cloud_raw` /
  `cloud` / `edge` / `none`. İstek başarısız olursa Mel o anda çıkarılıyor, çıkarım cihazda yapılıyor
  (`edge`, `cloud_fallback` = 1).
- **Sessizlik kapısı** tüm modlarda yalnızca RMS < 0,0003. Eski Mel ölçütü (ortalama < −65 dB) sessizliği
  değil kısa ve yüksek sesleri eliyordu: UrbanSound8K'nın 55 141 penceresinden 390'ını tek başına eliyor,
  305'i dog_bark ya da gun_shot, RMS medyanları 0,07. Telefonun 15 Aralık kaydında (817 pencere) tek başına
  hiçbir pencereyi elememişti; o günün sonuçlarını bu değişiklik etkilemez.
- **CPU baskısı** her yolda saniyede bir örnek, son 4 örnek. Edge ve Mel yolunda mevcut Mel çıkarımından
  alınıyor; Mel çıkarılmayan pencerelerde (ham ses yolu ve her moddaki sessiz pencereler) sonuçtan sonra
  yalnızca ölçüm için bir Mel çıkarılıyor. Süresi `cpu_probe_ms` sütununda, gecikmeye dahil değil.
- **Yeni sütunlar** (ilk 29 sütunun sırası ve anlamı aynı, 15 yeni sütun sonda): `session_id, window_index,
  queue_ms, rms, server_preprocess_ms, server_model_ms, server_queue_ms, server_handler_ms, audio_check,
  cloud_failed_ms, cpu_probe_ms, cpu_pressure_samples, load_threads, load_duty_pct, rules_id`.
- **Anlamı değişen değerler:** ham ses yolunda `mel_extraction_ms` = 0; cloud satırlarında on olasılık artık
  gerçek (önceden yalnızca en yüksek sınıf biliniyordu), bu yüzden cloud yolunun `entropy`, `is_unknown` ve
  `prediction` değerleri 16 Aralık öncesi cloud kayıtlarıyla karşılaştırılamaz. `raw_prediction` etkilenmez.
- **Kurallar** tek dosyada (`files/config/experiment_config.json`; sıra, eşikler, sunucu adresi, yük), her
  kayıtta `run_<oturum>.json` dosyasına yazılıyor. Varsayılan sıra ve eşikler aynı (150 ms, %25, %80).
- **Yapay CPU yükü:** 0–64 iş parçacığı, %25–100 doluluk; log'a ve `run.json`'a yazılıyor.

### Emülatör denemeleri (Android 15, 4 çekirdek; gerçek sunucuyla, 19 kayıt, 2370 pencere)

Süreler emülatöre aittir, makalede kullanılmaz. Amaç yazılımın doğruluğu:

- **Uygulama denetimleri** (`app/src/androidTest`): 35 / 35. Varsayılan kurallar önceki sürümün koşuluyla
  175 durumda aynı; kapı, düşüş, örnekleme sıklığı, geçersiz ayar dosyası, ses çözme, yük üretici.
- **Ses doğru çözülüyor.** Emülatör mikrofonuna verilen 440 / 1000 / 3000 Hz tonlarda sunucudaki tepe en
  fazla 0,6 Hz sapıyor (sınır ±2 Hz); 107 / 107 ardışık pencerede ortak bölüm bit düzeyinde aynı; pencere
  sayısı geçen süreyle uyuşuyor. Ham sesle giden 1007 pencerenin hepsinde CRC, RMS ve uç değer denetimi `ok`.
- **Log eşleşmesi:** telefon günlüğündeki 1131 cloud penceresinin hepsi sunucu günlüğünde oturum ve pencere
  numarasıyla bulundu, etiketler aynı.
- **Uyarlanabilir mod:** sunucuya 300 ms yapay gecikme konunca `cloud_raw` → `edge` (`rtt_high`), kaldırılınca
  geri. 24 iş parçacığı yükte CPU baskısı medyanı %87, gerekçe `cpu_high`; yüksüz %8, 2 iş parçacığında %39.

### Telefonda ton testi (17 Aralık 2026, Xiaomi 23106RN0DA, Cloud modu, ham ses)

Bilgisayar hoparlöründen çalınan 440 / 1000 / 3000 Hz tonlar (onar saniye), tek kayıt: 46,5 sn, 188 pencere,
57'si sessiz (tonlardan önce ve sonra), 131'i sunucuya gitti.

- **Geçti.** En büyük sapma 1,19 / 0,09 / 0,27 Hz (sınır ±2 Hz). 130 / 130 ardışık pencerede ortak bölüm bit
  düzeyinde aynı. Pencere sayısının verdiği süre ile saat aynı (32,5 sn). 131 pencerenin hepsinde CRC, RMS
  ve uç değer denetimi `ok`; telefon ve sunucu etiketleri aynı. Cihaza düşüş yok.
- **Kayıt kaynağı** UNPROCESSED, 16 kHz. Kırpılan örnek yok (en büyük genlik 2048 / 32768).
- **Ses kesintisi yok:** art arda en çok 10 sıfır örnek. Emülatörde görülen kesinti telefonda çıkmadı.
- **Ses düzeyi:** RMS yaklaşık 0,001 (440 Hz), 0,027–0,043 (1000 Hz), 0,005 (3000 Hz). Aynı genlikte
  çalındılar; fark hoparlör, oda ve mikrofondan geliyor, hangisinden ne kadar olduğu ölçülmedi. Sessiz
  ortamda RMS medyanı 0,00006, kapı eşiğinin (0,0003) beşte biri.

Aynı kayıttan süreler (ms; 131 pencere, yüksüz telefon, sunucu aynı Wi-Fi'da). Tek ve kısa bir kayıt;
**gecikme sonucu olarak kullanılmamalı**, ölçüm 7. bölümde yapılacak:

| Bileşen | Medyan | %95 |
|---|---|---|
| Uçtan uca (`total_latency_ms`) | 65,0 | 79,5 |
| Sunucuda toplam | 43,0 | 54,2 |
| – ön işleme | 8,2 | 13,5 |
| – CNN14 | 33,5 | 43,0 |
| Ağ (istek süresi − sunucuda geçen süre) | 20,9 | 26,4 |
| Telefonda kuyruk (`queue_ms`, toplama dahil değil) | 3,0 | 4,3 |

Sunucu süreleri art arda istek gönderilen testtekinden (1,15 ve 22,5 ms) uzun; burada istekler saniyede 4
geliyor. Nedeni araştırılmadı. CPU baskısı medyanı %2,3; ölçüm için çıkarılan Mel saniyede bir, medyan 36 ms.

Kayıt: `olcum_loglari/2026-12-17_telefon_ton_testi/` (telefon ve sunucu günlükleri, `run_*.json`, gelen ses,
`ton_testi.json`).

### Bilinen sorunlar

- **CPU kuralının yönlendirmeye etkisi hâlâ yok:** varsayılan yol da `cpu_high` de cloud'a gidiyor. Artık
  cloud yolu Mel çıkarımını telefondan kaldırıyor, ama kararı değiştiren bir kural değil. Sıra ve eşikler
  7. bölümdeki ölçümlerden sonra belirlenecek.
- **Sunucu yanıt vermez olursa** Cloud modunda her pencere 5 sn'lik zaman aşımını bekliyor (4 pencerede 5,0
  sn); kuyruk 14 sn'ye çıktı ve ses kaybedildi. Süreler önceki sürümden, değiştirilmedi. Uyarlanabilir mod
  bu durumda RTT kuralıyla cihaza geçiyor.
- **Aşırı yükte uygulama yetişemiyor:** 24 iş parçacığında pencere gecikmesi 250 ms'lik adımı aştı, kuyruk
  21 sn'ye çıktı, 25 sn'de 29 pencere işlendi. `total_latency_ms` bunu göstermez; `queue_ms` birlikte
  raporlanmalı. Önceki kayıtlarda bu bekleme ölçülmemişti.
- **Pencere adımı tam 0,25 sn değil:** kayıt 1024 örneklik parçalarla okunduğu için pencereler 3072 ya da
  4096 örnek (0,192 / 0,256 sn) ilerliyor, ortalaması 0,25 sn. Her kaydın ilk 3 penceresinin başı sıfırla
  dolu. İkisi de eskiden beri böyle; dokunulmadı.
- **Emülatörde ses kesintisi:** 6 Edge kaydının 2'sinde ve tek Mel kaydının son 2 saniyesinde mikrofondan tam
  sıfır geldi. Aynı koşulların yinelemesinde (3 Edge, 3 ham ses) olmadı. Emülatörün ses sürücüsü geciken
  çerçevelerin yerine sessizlik koyuyor; neden büyük olasılıkla bu, ama o kayıtlar için kanıtlanmadı.
  Telefondaki ton testinde kesinti çıkmadı (Cloud modu, tek kayıt; Edge modunda telefonda denenmedi).
- **Fold 10 doğruluğu 10 kat ortalamasından yüksek** (84,95'e karşı 81,50); sunucu doğruluğu olarak 10 kat
  ortalaması verilmeli.

### Dosyalar

| Ne | Nerede |
|---|---|
| RMS eşitleme, 10 kat | `results_10fold_server_rms/` (`karsilastirma.md`, kat ve sınıf tabloları, olasılıklar, denetimler) |
| Plan öncesi ölçümler | `olcum_loglari/2026-12-16_ham_ses_on_olcumler/` |
| Sunucu testleri | `olcum_loglari/2026-12-16_sunucu_testleri/` |
| Emülatör denemeleri | `olcum_loglari/2026-12-16_emulator_denetimi/` (telefon ve sunucu günlükleri, `run_*.json`, ton testi) |
| Telefonda ton testi | `olcum_loglari/2026-12-17_telefon_ton_testi/` |
| Betikler | `raw_audio.py`, `eval_server_rms.py`, `measure_silence_overlap.py`, `measure_level_sensitivity.py`, `measure_int16_effect.py`, `test_server_raw.py`, `measure_ping_under_load.py`, `verify_raw_audio.py`, `analyze_logs.py` |

## Bilinen seslerle çalma: ilk sesli deneme (17 Aralık 2026)

Amaç çalma betiğini, zaman eşlemesini ve ses düzeyini denemekti; **doğruluk sonucu değildir.** Çalınan kayıtlar Fold 9'dan
(telefon modelinin eğitim verisi), bu yüzden doğruluk hesaplanıp raporlanmadı.

- **Loglar:** `2026-12-17_saha_deneme/` (program, ses zarfı, `telefon/` altında uygulama logları; oturum 1797532752832, Edge, 452 pencere).
- **Koşul:** 20 kayıt (sınıf başına 2, tohum 1), Windows ses düzeyi %70 (−5,3 dB), telefon laptopun hemen sol yanında
  (uzaklığı ve yönü kayda geçmedi), telefon şarjda.
- **Zaman:** saat farkı −595,8 ms (çalma öncesi ve sonrası 0,8 ms içinde aynı); sesin telefona ulaşma gecikmesi 65 ms,
  zarf ilintisi 0,95. 20 kaydın hepsine pencere düştü, ses akışında kesinti yok.
- **Düzey:** referans gürültü telefonda başta −38,8, sonda −39,2 dBFS; sessiz aralıklar −86,9 dBFS; sessizlik eşiği −70,5 dBFS.
  Hoparlör–telefon kaybı kayda göre 13–28 dB (medyan 21 dB).
- **Fold 10 için tahmin** (100 kayıt, tohum 1; denemedeki kayıplarla, modele bakılmadan): %70 düzeyde yaklaşık 3 kaydın tüm
  pencereleri sessizlik eşiğinin altında kalır (en kötü kayıpla 9), %100 düzeyde yaklaşık 1 (en kötü 3).
- **Yeniden üretim:** `python analyze_logs.py <log> --schedule <program>` ve `python olcum_loglari/2026-12-17_saha_deneme/duzey_denetimi.py`.

## RTT eşiği ölçümü ve saha doğruluğu (17 ve 19 Aralık 2026; çalışma planı 7.1)

**Ne ölçüldü:** Aynı çalma programı (Fold 10'dan 100 kayıt, sınıf başına 10, tohum 1) üç modda çalındı. Çalma sürerken
sunucuya dokuz yapay gecikme düzeyi (0–400 ms) karışık sırayla, üçer kez, 12 sn'lik basamaklarla uygulandı; basamak
aralarında gecikme 4,5 sn sıfırlandı. RTT uygulamada yalnızca Adaptive modda ölçüldüğü için düzey başına RTT o kayıttan alındı.

- **Loglar:** `2026-12-17_rtt_esigi/edge_1797533508787/`, `2026-12-19_rtt_esigi/cloud_1797680905420/`,
  `2026-12-19_rtt_esigi/adaptive_1797681483308/` (her birinde `run.json`, çalma programı, `olaylar.csv`, telefon ve sunucu logu).
- **Koşul:** Xiaomi 23106RN0DA (Redmi 13C, Android 15), Wi-Fi, sunucu aynı yerel ağda; Windows ses düzeyi %70, telefon
  laptopun sol yanında, kenarından 2 cm, ekran yukarı; telefon şarjda; `ASYNC_PROBING` açık; cloud yolu ham ses (CNN14).
- **Yeniden üretim:** `python analyze_rtt_threshold.py --edge <...> --cloud <...> --adaptive <...> --out analiz_ciktilari/rtt_esigi`
  (tablolar, `kesisim.json`, `fig_rtt_esigi`).

### Gecikme–RTT

| Düzey (ms) | RTT medyan (ms) | Cloud medyan (ms) | Cloud %95 (ms) | Cloud kuyruk medyan / %95 (ms) | Adaptive medyan (ms) | Adaptive'de cloud payı |
|---|---|---|---|---|---|---|
| 0 | 8 | 51 | 67 | 3 / 4 | 49 | %100 |
| 25 | 40 | 84 | 100 | 3 / 4 | 85 | %100 |
| 50 | 70 | 104 | 121 | 2 / 4 | 108 | %100 |
| 75 | 89 | 127 | 149 | 3 / 4 | 132 | %100 |
| 100 | 115 | 162 | 217 | 3 / 14 | 157 | %94 |
| 150 | 165 | 236 | 264 | 33 / 136 | 41 | %28 |
| 200 | 212 | 292 | 382 | 350 / 1042 | 34 | %8 |
| 300 | 351 | 406 | 499 | 2118 / 3748 | 34 | %6 |
| 400 | 454 | 532 | 574 | 3003 / 5664 | 34 | %3 |

- **Edge:** medyan 32 ms, %95 39 ms (1567 pencere); yapay gecikmeden etkilenmiyor.
- **Kesişme yok:** Cloud en iyi ağda bile (RTT 8 ms) 51 ms ile Edge'den yavaş. Doğrusal uyum: cloud gecikmesi = 40,8 + 1,08 × RTT
  (en büyük sapma 21 ms); Edge ile kesişme −8 ms'ye, yani ölçülebilir aralığın dışına düşüyor. **150 ms eşiği gecikme
  kesişimiyle gerekçelendirilemez.**
- **Yetişme sınırı:** Cloud'un pencere başına gecikmesi pencere adımını (250 ms) RTT ≈ 177 ms'de geçiyor (165 ve 212 ms
  düzeyleri arasında doğrusal ara değer; uyumdan 193 ms). Bunun üstünde istekler birikiyor: kuyrukta bekleme 200 ms düzeyinde
  medyan 0,35 sn, 400 ms düzeyinde 3 sn (en çok 6 sn). 150 ms eşiği bu sınırın altında kalıyor; eşikte cloud gecikmesi
  uyuma göre 203 ms.
- **Adaptive:** RTT eşiğin altındayken Cloud'la aynı (49–157 ms), üstündeyken Edge'e geçip 34–41 ms'de kalıyor. Gecikme
  ≥150 ms konduğunda 12 basamağın 12'sinde Edge'e geçti (medyan 1,1–2,3 sn, en çok 4,9 sn sonra); gecikme kalkınca
  medyan 1,2 sn'de Cloud'a döndü. Toplam 26 yol değişimi, `cloud_fallback` yok.

### Saha doğruluğu (hoparlörden çalınan 100 kayıt)

| Mod | Kayıt doğruluğu (çoğunluk oyu) | %95 aralık | Pencere doğruluğu | Aynı kayıtlar, sayısal (hoparlörsüz) |
|---|---|---|---|---|
| Edge (telefon modeli) | %44 | 34,7–53,8 | %43,6 (950) | %77 kayıt, %69,8 pencere |
| Cloud (CNN14) | %57 | 47,2–66,3 | %52,5 (957) | %86 kayıt, %82,8 pencere |
| Adaptive | %53 | 43,3–62,5 | %50,2 (942) | – |

- Her modda 100 kaydın hepsine pencere düştü; birer kayıtta tüm pencereler sessizlik eşiğinin altında kaldı (yanlış sayıldı).
- **Eşleme denetimi:** pencere–kayıt eşlemesi 5,5 sn kaydırılınca doğruluk %6–10'a (şans düzeyi) düşüyor, ±100 ms'de
  değişmiyor; düşüş eşlemeden kaynaklanmıyor.
- **Düşüş sınıfa bağlı:** `air_conditioner` (saha %0–10, sayısal %50–80) ve `engine_idling` (%0–10, sayısal %30–80) neredeyse
  hiç tanınmıyor, çoğu `drilling` ya da `jackhammer` çıkıyor; `gun_shot` Edge'de %0 (çoğu `dog_bark`). `drilling`,
  `jackhammer`, `dog_bark`, `children_playing` sayısal sonuca yakın (%70–100). Laptop hoparlörü alçak frekansları
  veremiyor; bu ölçüm gerçek ortam doğruluğunu değil, **laptop hoparlörü + oda + telefon mikrofonu** zincirindeki
  doğruluğu gösterir. *Güncelleme (19 Aralık): 350 Hz altındaki kayıp TV hoparlörüyle de aynı büyüklükte ölçüldü; bkz.
  "TV (HDMI) ile kalibrasyon" bölümü ve oradaki karar.*
- Sayısal sütun aynı 100 kaydın Fold 10 test olasılıklarından, aynı karar kuralıyla hesaplandı (pencere adımı orada 0,5 sn).

### Bilinen sorunlar

- Her mod için tek kayıt var; tekrarlar arası yayılım ölçülmedi. Edge kaydı 17 Aralık'ta, diğer ikisi 19 Aralık'ta alındı
  (aynı konum ve ses düzeyi; referans gürültü −40,1/−38,5, −39,3/−38,5 ve −37,4/−38,6 dBFS).
- Cloud kaydı beklerken telefon ve bilgisayar saatleri eşitlendi; betiğin yazdığı saat farkı geçersizdi, kayıt başında
  elle ölçülen değerle düzeltildi (`program_*.json` içinde `clock_note`). Düzeltmeden sonra ses gecikmesi 75 ms (Edge'de 70 ms).
- RTT düzey başına 15–18 ping ile ölçüldü. 300–400 ms düzeylerinde RTT uygulanan gecikmeden 42–49 ms fazla (düşük
  düzeylerde 8–17 ms); nedeni incelenmedi.
- Uygulanan gecikme hedeften 0–9 ms uzun (Windows zamanlayıcısı); analiz sunucunun ölçtüğü değeri kullanıyor.
- Sınıf başına 10 kayıt var; sınıf bazındaki oranlar kaba. `jackhammer` 4, `air_conditioner` 6, `siren` 7 kaynaktan geliyor.

## Saha doğruluğundaki düşüşün teşhisi (19 Aralık 2026; yeni kayıt alınmadı)

7.1'deki üç kaydın loglarıyla yapıldı. Modeller, tarifler ve eşikler değişmedi. Betik: `diagnose_field_drop.py`;
çıktılar: `analiz_ciktilari/saha_dusus_teshisi/` (`ozet.md`, `ozet_akis.md`, `frekans_yaniti.json`, `sinif_spektrum_ozeti.csv`,
`fig_sinif_spektrumlari`, `fig_frekans_yaniti`).

### Elde ne vardı

- **Telefonun kaydettiği ses saklanmadı.** Cloud kaydında sunucu `--dump-dir` olmadan çalıştı; `sunucu_log.csv` içinde pencere
  başına yalnızca düzey bilgisi var (`audio_rms`, `pcm_min/max`, `dc_offset`). Saklı tek telefon sesi 17 Aralık ton
  kaydı (`2026-12-17_telefon_ton_testi/ses/`). Bu yüzden telefondaki spektrum doğrudan ölçülmedi, tahmin edildi.
- **Yöntem:** çalınan ses örnek örnek biliniyor; telefonun her penceresinin RMS değeri logda. Her pencere için çalınan
  sesin 12 yarım oktav bandındaki gücü hesaplandı ve telefondaki güç `toplam(g_b · P_b) + n0` modeliyle uyduruldu (üç
  kayıt, 5622 pencere). `g_b` hoparlör + oda + mikrofon zincirinin bant kazancıdır; faz ve bant içi ayrıntı yok.

### Frekans yanıtı (hoparlör + oda + telefon mikrofonu)

| Bant (Hz) | 0–177 | 177–250 | 250–354 | 354–500 | 500–707 | 707–1000 | 1000–1414 | 1414–2000 | 2000–2828 | 2828–4000 | 4000–5657 | 5657–8000 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1–2 kHz'e göre (dB) | −18,9 | −17,1 | −15,1 | −12,3 | −5,6 | +1,0 | +0,3 | −0,3 | −0,5 | −1,2 | −2,1 | −2,7 |

- **Kaybolan bölge 700 Hz'in altı:** 500–700 Hz'de 6 dB, 350–500 Hz'de 12 dB, 350 Hz'in altında 15–19 dB kayıp. 700 Hz–8 kHz
  arası 4 dB içinde düz. 1–2 kHz'deki mutlak kazanç −15 dB (ortak −3 dB kazançtan sonra).
- **Uyum:** kalan hata 3,9–4,0 dB (frekanstan bağımsız tek kazançla 5,0–5,1 dB). Uyuma katılmayan 17 Aralık denemesinde
  (Fold 9, 348 pencere) 4,0 dB (tek kazançla 4,6 dB). Üç kayıt ayrı ayrı uydurulunca bantlar 2 dB içinde aynı.
- **Belirsizlik:** yalnızca deneme kaydından (20 kayıt) uydurulunca 350 Hz altındaki kayıp 6–12 dB çıkıyor; kaybın yönü
  kesin, büyüklüğü belirsiz (6–19 dB). Ton kaydında 440 Hz tonu 1 kHz tonundan 32 dB, 3 kHz tonu 18 dB zayıf (bant modeli 12 ve
  1 dB diyor): 1 kHz yakınında dar bir tepe var, yarım oktav çözünürlük bunu göstermiyor. Ton kaydının ses düzeyi ve
  konumu kayıtlı değil.
- Yanıtın hoparlöre mi mikrofona mı ait olduğu bu veriden ayrılamaz. Ton kaydındaki ortam gürültüsünde en güçlü bant
  177 Hz'in altı (−89 dB; diğer bantlar −92…−101 dB); mikrofon alçak frekansı alıyor, yani kaybın hoparlörde olması daha olası.

### Dört sınıfın ortalama spektrumu (kaynak ve telefondaki tahmin)

| Sınıf | 500 Hz altındaki güç payı: kaynak → telefon | Gücün yarısının altında kaldığı frekans | Toplam düzey kaybı |
|---|---|---|---|
| air_conditioner | %82 → %10 | 141 → 1070 Hz | −23,0 dB |
| engine_idling | %67 → %11 | 367 → 1266 Hz | −21,6 dB |
| dog_bark | %25 → %2 | 898 → 1086 Hz | −16,8 dB |
| drilling | %20 → %1 | 2117 → 2391 Hz | −17,1 dB |

`air_conditioner` ve `engine_idling` enerjisinin çoğunu kaybolan bölgede taşıyor; telefona ulaşan kısım 1 kHz çevresinde
toplanmış, yani başka bir sese benziyor. `dog_bark` ve `drilling` enerjisi zaten 700 Hz'in üstünde; biçimleri korunuyor.
Telefon tarafındaki eğriler ölçüm değil, yukarıdaki yanıtla hesaplanmış tahmindir.

### Yanıt aynı 100 dosyaya uygulanınca (kayıt doğruluğu, çoğunluk oyu)

Telefonun gerçek pencere zamanlarıyla (sahada çıkarım yapılan aynı 950 / 957 pencere):

| Mod | Sahada | Yalnız pencere zamanları | + düzey, ortam gürültüsü, 16 bit | + ölçülen frekans yanıtı | Yanıt, 1 kHz altındaki kayıp olmadan |
|---|---|---|---|---|---|
| Edge (telefon modeli) | %44 | %78 | %78 | %61 | %79 |
| Cloud (CNN14) | %57 | %84 | %87 | %76 | %85 |
| Edge, sahadaki kararla aynı pencere | – | %47 | %48 | %56 | %47 |
| Cloud, sahadaki kararla aynı pencere | – | %54 | %55 | %67 | %54 |

Dosyadan, 10 kat düzeniyle (536 pencere, adım 0,5 sn): Edge %77 → %75 → %64 → %74; Cloud %86 → %85 → %74 → %83. Saklanan
olasılıklar yeniden üretildi (en büyük fark Edge 0, Cloud 4,6e−4).

Sınıf bazında (sahada → ölçülen yanıtla benzetim; ayraç içinde yanıtsız benzetim):

| Sınıf | Edge | Cloud |
|---|---|---|
| air_conditioner | 10 → 0 (50) | 0 → 0 (80) |
| engine_idling | 0 → 20 (30) | 10 → 70 (80) |
| gun_shot | 0 → 90 (100) | 60 → 100 (100) |
| siren | 30 → 50 (60) | 40 → 70 (80) |
| street_music | 50 → 70 (80) | 40 → 60 (80) |
| car_horn | 40 → 80 (80) | 80 → 80 (80) |
| children_playing | 70 → 80 (100) | 80 → 100 (100) |
| dog_bark | 70 → 70 (90) | 80 → 80 (80) |
| drilling | 90 → 90 (90) | 100 → 100 (90) |
| jackhammer | 80 → 60 (100) | 80 → 100 (100) |

- **Düşüşün nedeni olmayanlar:** pencere zamanlaması ve kısa kayıtlardaki sessizlik (%78 / %84), ses düzeyi + ortam
  gürültüsü + 16 bit (%78 / %87), pencere–kayıt eşlemesi (7.1'de denetlendi).
- **Yeniden üretilen kısım:** 700 Hz altındaki kayıp, düşüşün yaklaşık yarısını veriyor (Edge 34 puanın 17'si, Cloud 30
  puanın 11'i) ve `air_conditioner` düşüşünün tamamını (iki modelde de %0). Yalnızca bu kayıp geri konunca doğruluk
  %79 / %85'e dönüyor. Cloud'da sınıf doğruluklarının sahayla ilintisi 0,50'den 0,80'e çıkıyor.
- **Yeniden üretilmeyen kısım:** `engine_idling` (sahada %0 / %10, benzetimde %20 / %70), `gun_shot` (Edge'de sahada %0,
  benzetimde %90) ve `siren`, `street_music`, Edge'de `car_horn` düşüşlerinin bir bölümü. Sahada bu sesler `drilling`,
  `jackhammer` ve `dog_bark` çıkıyor; benzetimde çıkmıyor. Pencerelerin üçte biri ile yarısı arasında benzetim sahadaki
  kararı vermiyor. Genlik yanıtı bunu açıklamıyor; olası nedenler sınanmadı: hoparlörün doğrusal olmayan bozulması,
  düzeye bağlı sıkıştırma, oda yankısı, dar bantlı tepeler, telefonun mikrofon işlemesi. Ayırmak için kaydedilmiş ses gerekir.

### Telefonun ses kaynağı

- Uygulama `UNPROCESSED` istiyor ve kayıt bu kaynakla açıldı (`dumpsys audio`: `src:UNPROCESSED`, 19 Aralık'taki iki
  oturum); `MIC`'e düşülmedi. Uygulama `MIC`'e yalnızca `AudioRecord` kurulamazsa düşüyor.
- **Cihaz `UNPROCESSED` desteğini bildirmiyor** (`config_supportAudioSourceUnprocessed = false`). Android belgelerine göre
  kaynak bu durumda varsayılan mikrofon kaynağı gibi davranır; işlenmemiş ses güvencesi yok. Uygulama bu bayrağı denetlemiyor.
- Android'in gürültü bastırma, otomatik kazanç ve yankı giderme efektleri bu telefonda yalnızca `voice_communication`
  kaynağına uygulanıyor (`/vendor/etc/audio_effects.xml`); uygulama da efekt eklemiyor. Bu kayıtlarda etkin değiller.
  Üreticinin HAL içindeki mikrofon ayarı dışarıdan görünmüyor; doğrulanamadı.
- **Veriden:** gürültü bastırma izi yok (4 saniyelik durağan seslerde düzey saniyede en çok 0,2 dB değişiyor).
  **Düzeye bağlı sıkıştırma izi var:** telefondaki düzey çalınan düzeyle 1'e 1 değil, kayıt içinde ortanca 0,84 dB/dB
  eğimle değişiyor; en yüksek düzeyli pencereler doğrusal beklentiden 6 dB düşük, en düşükler 5 dB yüksek. Ton kaydında
  1 kHz tonu 6,5 saniye sonra 3,7 dB düşüp öyle kalıyor. Bunun telefondan mı laptop hoparlöründen mi geldiği ayrılamadı;
  oda yankısı ve model hatası da eğimi düşürür.
- Üç ölçümün `run.json` dosyasına `audio` alanı eklendi (özgün dosyalar `run_yedek_20261219.json`). `run_measurement.py`
  bundan sonraki ölçümlerde bu alanı kendisi yazıyor.

### Bilinen sınırlar

- Frekans yanıtı ses kaydından değil, pencere RMS değerlerinden kestirildi; benzetim bir kayıt değil, hesaptır.
- Sınıf başına 10 kayıt var; sınıf bazındaki farkların 10–20 puanlık kısmı rastlantı olabilir.
- Adaptive kaydı (iki modelin karışımı) benzetime alınmadı.
- Windows'ta laptop hoparlörü için ses geliştirmelerinin açık olup olmadığına bakılmadı.
- *Güncelleme (19 Aralık):* kaybın kaynağına ilişkin yargı sonraki bölümdeki TV kalibrasyonuyla değişti; 350 Hz altındaki
  kayıp hoparlöre değil telefona bağlanıyor (bkz. oradaki karar).

### Yeniden üretme

```
python  diagnose_field_drop.py response && python diagnose_field_drop.py spectra
py -3.9 diagnose_field_drop.py mel      && python diagnose_field_drop.py models && python diagnose_field_drop.py report
python  diagnose_field_drop.py stream   && py -3.9 diagnose_field_drop.py stream-mel
python  diagnose_field_drop.py stream-models && python diagnose_field_drop.py stream-report
```

## TV (HDMI) ile kalibrasyon: gecikme, frekans yanıtı, doğrusallık (19 Aralık 2026)

Saha ölçümlerini laptop hoparlörü yerine HDMI ile bağlı TV'den yinelemeden önce, hoparlör → oda → telefon zinciri yapay bir
kalibrasyon sinyaliyle ölçüldü. Doğruluk ölçülmedi; veri kümesinden kayıt çalınmadı.

- **Kayıt:** `olcum_loglari/2026-12-19_tv_kalibrasyon/cloud_1797686502894/` (`run.json`, `program_*.json/.csv`, `telefon/`,
  `ses/` = telefonun sunucuya gönderdiği ham ses, 393 pencere; analiz çıktısı `kalibrasyon/`).
- **Koşullar:** iFFALCON 50U95A, HDMI; ses modu Standart; otomatik ses düzeyi, sanal surround, bas güçlendirme, diyalog
  netleştirme, Dolby Atmos kapalı; ekolayzer düz; TV ses düzeyi 30. Windows %100, ses geliştirmeleri ve uzamsal ses kapalı
  (ayarlar Berkay'ın bildirimi; `olcum_kosullari/tv_hdmi.json`). Telefon TV'nin ortasının önünde, 50 cm, ekran yukarı; Cloud modu.
- **Sinyal:** `calibration_signal.py` (125 sn: referans gürültü, 2 × 8 kısa cıvıltı, iki üstel süpürme 50–7800 Hz, pembe gürültü
  −50 … −16 dBFS, tonlar, sessizlik). Analiz: `python analyze_calibration.py <klasör> --distance-cm 50`.
- **Kaydın sağlamlığı:** çalma tamamlandı (5 983 084 örnek, boşluk yok, zamanlama sapması ortanca 1,4 ms); 16 vuruşun 16'sı
  bulundu; kırpılma yok (tepe −25 dBFS); baştaki ve sondaki referans gürültü −45,4 ve −45,4 dBFS; iki süpürmenin yanıtı
  1 dB içinde aynı (%95). Analiz yapay kayıtlarda sınandı: gecikme 2 ms, yanıt 5 kHz'e kadar 0,5 dB, sıkıştırma eğimi 0,001 içinde.

### Gecikme

| | ms |
|---|---|
| Çalma anından (Windows'un sesi aygıta verdiği an) telefonun örneği okuduğu ana | **157,8** (başta 157,4; sonda 158,2; vuruşlar arası yayılım 0,03) |
| Havadaki yol (50 cm) | 1,5 |
| Laptop hoparlöründe aynı süre (7.1 kayıtları, zarf hizalamasıyla) | 65–75 |
| HDMI + TV'nin eklediği | **yaklaşık 85–90** (±15) |

Belirsizlik laptop değerinden geliyor: o, vuruşlarla değil zarf hizalamasıyla ölçüldü ve bu yöntem yapay kayıtlarda 0–16 ms fazla
okuyor (bu kayıtta zarfla 170 ms). Gecikme saha doğruluğunu etkilemez; `analyze_logs.py` gecikmeyi her kayıtta kendisi bulur.

### Düzey doğrusallığı

Pembe gürültü basamaklarında telefondaki düzey çalınan düzeyle 0,98 dB/dB eğimle değişiyor (−40 … −16 dBFS; kazanç yayılımı
0,5 dB). Yüksek düzeyden sonra yinelenen −40 dBFS basamağı 0,1 dB içinde aynı; 10 saniyelik 1 kHz tonunda düzey 0,6 dB
içinde kalıyor. **Bu zincirde sıkıştırma ya da otomatik kazanç izi yok.** Laptop hoparlörüyle görülen 0,84 dB/dB eğim ve
tondaki 3,7 dB düşüş burada yok; ancak telefona ulaşan düzey burada daha düşüktü (en yüksek basamak −42,6 dBFS; 7.1'de
referans gürültü −37 … −40 dBFS), yani telefon o düzeylerde sınanmadı.

### Frekans yanıtı (500–4000 Hz ortalamasına göre, dB)

| Bant (Hz) | 0–177 | 177–250 | 250–354 | 354–500 | 500–707 | 707–1000 | 1000–1414 | 1414–2000 | 2000–2828 | 2828–4000 | 4000–5657 | 5657–8000 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TV, 50 cm (ölçüm) | −14,4 | −16,4 | −13,0 | 6,7 | 4,9 | 2,4 | −4,0 | −10,4 | 3,2 | 3,9 | −6,5 | −14,8 |
| Laptop hoparlörü (17 Aralık, kestirim) | −17,8 | −16,1 | −14,0 | −11,2 | −4,6 | 2,1 | 1,4 | 0,7 | 0,6 | −0,2 | −1,0 | −1,7 |

- **Alçak frekanslar TV ile de zayıf:** 126–318 Hz arası ortalamanın 10–19 dB altında, 100 Hz'de 29 dB, 89 Hz'de 36–39 dB
  altında; 89 Hz'in altında süpürme ortam gürültüsüne gömülüyor. Kayıp 356 Hz'in altında başlıyor. En alt banttaki değer
  yalnızca gürültünün üstündeki kareleri içerir, gerçek kayıp daha büyüktür.
- **Orta bölge düz değil:** 500 Hz'de +11 dB tepe, 1,6 kHz'de −15 dB çukur, 2,5–3,2 kHz'de +6 … +7 dB; 4,5 kHz'in üstü
  7–14 dB düşük. Laptop kestiriminde 700 Hz'in üstü ±2 dB içindeydi.
- Harmonik bozulma 200 Hz'in üstünde −23 dB'den düşük (1 kHz'de 2. harmonik −60, 3. harmonik −43 dB); 100 Hz'de −20 dB,
  89 Hz'de −13 dB.
- Düzey: aynı referans gürültü laptop hoparlörüyle −37 … −40 dBFS, burada −45,4 dBFS (6–8 dB düşük). Ortam −82,7 dBFS.

### Yorum ve bilinen sorunlar

- 350 Hz altındaki kayıp iki çok farklı hoparlörde aynı büyüklükte (TV 13–16 dB, laptop kestirimi 14–18 dB). Bu, bir önceki
  bölümdeki "kayıp büyük olasılıkla laptop hoparlöründen" yargısını zayıflatıyor: **ortak öğe telefonun mikrofon yolu**
  (cihaz `UNPROCESSED` desteğini bildirmiyor) ve telefonun yüzeydeki konumu. TV'nin bu konumdaki akustiği de aynı sonucu
  verebilir. Bu kayıtla ayrılamaz; ayırmak için başka konumda kalibrasyon, ikinci bir telefon ya da başka bir ses kaynağı gerekir.
- Bu konum (TV'nin 50 cm önü, aynı yüzey) orta bölgede ±10 dB'lik girişim deseni veriyor; saha ölçümü için uygun görünmüyor.
- TV ses düzeyi 30 bu konumda laptop koşullarından 6–8 dB düşük düzey veriyor.
- Konum ve TV ses düzeyi henüz sabitlenmedi; saha ölçümleri TV ile yinelenmedi.
- İlk sessiz HDMI denemesinde çalma 40. saniyede kendiliğinden durdu, yinelendiğinde ve bu kayıtta tamamlandı; neden bilinmiyor.
  `run.json` içindeki `playback_complete` alanı bunu kaydediyor.

### Karar (Berkay, 19 Aralık 2026)

- Kalibrasyon başka konumda ya da başka ses düzeyiyle yinelenmeyecek; saha ölçümleri TV ile tekrarlanmayacak.
- 350 Hz altındaki kayıp **telefonun kayıt zincirinin sınırı** olarak kabul edildi. Dayanak: kayıp iki çok farklı hoparlörde
  (laptop kestirimi 14–18 dB, TV ölçümü 13–16 dB) aynı büyüklükte; ortak öğe telefon.
- 7.1'deki saha doğruluğu sayıları (Edge %44, Cloud %57, Adaptive %53) olduğu gibi kalıyor.

Makalede yazarken:

- Dayanak dolaylıdır: mikrofon yolu ayrı bir mikrofonla ya da ikinci bir telefonla doğrulanmadı. Önerilen ifade: "kayıp iki
  farklı hoparlörde aynı büyüklükte ölçüldüğü için telefonun kayıt zincirine bağlandı".
- Telefona bağlanan kısım yalnızca 350 Hz'in altıdır. Laptop kestirimindeki 350–700 Hz arası kayıp (5–11 dB) TV'de yok;
  o kısım laptop hoparlörüne aittir. 7.1 sayıları bu yüzden hâlâ "laptop hoparlörü + telefon" zincirinin sayılarıdır.
- Teşhis bölümündeki benzetim (düşüşün yaklaşık yarısı: Edge 34 puanın 17'si, Cloud 30 puanın 11'i) laptop kestirimindeki
  kaybın tümüyle (700 Hz altı) yapıldı. Yalnızca 350 Hz altındaki kaybın payı sonradan hesaplandı: Edge'de 34 puanın
  13–14'ü, Cloud'da 30 puanın 6–7'si (aşağıda, "Yalnızca 350 Hz altındaki kayıpla benzetim").
- Düşüşün benzetimle açıklanmayan yarısının nedeni hâlâ bilinmiyor.

## Yalnızca 350 Hz altındaki kayıpla benzetim (19 Aralık 2026; yeni kayıt alınmadı)

Soru: saha doğruluğundaki düşüşün ne kadarı, telefonun sınırı sayılan 350 Hz altı kayıpla açıklanıyor? Teşhis bölümündeki
benzetim aynı 100 Fold 10 dosyasıyla, aynı yöntemle yinelendi; bu kez frekans yanıtı parçalara ayrıldı. Modeller, tarifler
ve eşikler değişmedi.

| Koşul | Uygulanan |
|---|---|
| Düz yanıt + gürültü | bütün bantlarda aynı kazanç (707–4000 Hz ortalaması, −15,2 dB) ve ölçülen ortam gürültüsü |
| Yalnız 350 Hz altı (laptop kestirimi) | 354 Hz altındaki üç bantta laptop kestirimindeki kayıp (düz düzeye göre −18,7 / −17,0 / −14,9 dB), üstü düz |
| Yalnız 350 Hz altı (TV ölçümü) | aynı üç bantta TV kalibrasyonunda ölçülen kayıp (−14,4 / −16,4 / −13,0 dB), üstü düz |
| Yalnız 350–700 Hz | laptop kestirimindeki 354–707 Hz kaybı (−12,1 / −5,5 dB), gerisi düz |
| Tam yanıt | laptop kestiriminin tümü (teşhis bölümündeki koşul) |

### Kayıt doğruluğu (%; çoğunluk oyu)

Telefonun gerçek pencere zamanlarıyla (Edge 950, Cloud 957 pencere; 100 kaydın 99'u):

| Mod | Sahada | Yalnız pencere zamanları | Düz yanıt + gürültü | Yalnız 350 Hz altı (laptop) | Yalnız 350 Hz altı (TV) | Yalnız 350–700 Hz | Tam yanıt |
|---|---|---|---|---|---|---|---|
| Edge | 44 | 78 | 78 | 64 | 65 | 73 | 61 |
| Cloud | 57 | 84 | 87 | 80 | 81 | 81 | 76 |

Dosyadan, dosyanın kendi pencereleriyle (536 pencere, 100 kayıt):

| Mod | Sahada | Özgün | Düz yanıt + gürültü | Yalnız 350 Hz altı (laptop) | Yalnız 350 Hz altı (TV) | Yalnız 350–700 Hz | Tam yanıt |
|---|---|---|---|---|---|---|---|
| Edge | 44 | 77 | 75 | 68 | 67 | 72 | 64 |
| Cloud | 57 | 86 | 86 | 76 | 78 | 81 | 74 |

- **350 Hz altı kayıp tek başına** Edge'de 34 puanlık düşüşün 13–14 puanını, Cloud'da 30 puanlık düşüşün 6–7 puanını
  açıklıyor (gerçek pencere zamanlarıyla; düz yanıta göre). Dosya pencereleriyle aynı fark Edge'de 7–8, Cloud'da 8–10 puan.
  Laptop kestirimi ile TV ölçümü aynı sonucu veriyor (en çok 2 puan fark).
- **350–700 Hz kaybı tek başına** (laptop hoparlörüne ait kısım) Edge'de 5, Cloud'da 6 puan.
- **İkisi birlikte** Edge'de 17, Cloud'da 11 puan. Düşüşün kalan yarısı (Edge 17, Cloud 19 puan) frekans yanıtıyla
  açıklanmıyor; nedeni hâlâ bilinmiyor.

### Sınıf bazında (gerçek pencere zamanlarıyla, kayıt doğruluğu %)

| Sınıf | Edge: sahada | düz | 350 Hz altı | Cloud: sahada | düz | 350 Hz altı |
|---|---|---|---|---|---|---|
| air_conditioner | 10 | 50 | 10 | 0 | 80 | 30 |
| engine_idling | 0 | 30 | 10 | 10 | 80 | 70 |
| gun_shot | 0 | 100 | 80 | 60 | 100 | 100 |
| siren | 30 | 60 | 40 | 40 | 80 | 60 |
| street_music | 50 | 80 | 70 | 40 | 80 | 70 |
| jackhammer | 80 | 100 | 70 | 80 | 100 | 100 |
| car_horn | 40 | 80 | 100 | 80 | 80 | 90 |
| children_playing | 70 | 100 | 80 | 80 | 100 | 90 |
| dog_bark | 70 | 90 | 80 | 80 | 80 | 90 |
| drilling | 90 | 90 | 100 | 100 | 90 | 100 |

"350 Hz altı" sütunu laptop kestirimiyledir; TV ölçümüyle en çok 20 puan (2 kayıt) oynuyor.

- `air_conditioner` düşüşünün çoğu 350 Hz altı kayıpla yeniden üretiliyor (Edge 50 → 10, sahada 10; Cloud 80 → 30, sahada 0).
- `engine_idling` (Cloud 80 → 70, sahada 10) ve Edge'deki `gun_shot` (100 → 80, sahada 0) yeniden üretilmiyor; bu iki
  sınıftaki düşüşün nedeni frekans yanıtı değil.
- Sahadaki pencere kararlarıyla aynı karar: Cloud'da düz yanıtla %54, 350 Hz altı kayıpla %72, tam yanıtla %67; Edge'de
  %48, %58, %56. Sınıf doğruluklarının sahayla ilintisi Cloud'da 0,50 → 0,87 (tam yanıtla 0,80), Edge'de 0,64 → 0,65
  (tam yanıtla 0,53). Yani sahadaki örüntüye en çok yaklaşan tek parça 350 Hz altı kayıp; 350–700 Hz kaybını eklemek
  örüntüyü iyileştirmiyor.

### Bilinen sınırlar

- 100 kayıt: her yüzde yaklaşık ±9 puan belirsiz; sınıf başına 10 kayıt olduğundan sınıf satırlarındaki 10–20 puanlık
  farklar rastlantı olabilir. Koşullar aynı kayıtlar üzerinde karşılaştırıldı, ama eşli güven aralığı hesaplanmadı.
- Laptop yanıtı ölçüm değil kestirimdir (teşhis bölümü); 350 Hz altı için TV ölçümü de aynı sonucu verdi.
- Benzetim doğrusal bir süzgeç ve gürültüdür; sıkıştırma, bozulma ve oda yankısı yok.

### Yeniden üretme

```
py -3.9 diagnose_field_drop.py mel --set alt350
python diagnose_field_drop.py models --set alt350
python diagnose_field_drop.py report --set alt350
python diagnose_field_drop.py stream --set alt350
py -3.9 diagnose_field_drop.py stream-mel --set alt350
python diagnose_field_drop.py stream-models --set alt350
python diagnose_field_drop.py stream-report --set alt350
```

Çıktılar `analiz_ciktilari/saha_dusus_teshisi/alt350/` (`ozet.md`, `ozet_akis.md`, `kosullar.json`, kayıt ve sınıf
tabloları). Betiğe koşul kümesi seçeneği eklendi; varsayılan küme yeniden çalıştırıldığında önceki `ozet.md`,
`ozet_akis.md`, `karsilastirma.json`, `akis_karsilastirma.json` ve `sinif_karsilastirma.csv` bayt bayt aynı çıktı.

## Kalan ölçümlerin (7.2–7.5) düzeni ve laptop hoparlöründeki ses işleme (19 Aralık 2026)

### Düzen (Berkay, 19 Aralık 2026)

7.2–7.5 ölçümleri 7.1 ile aynı düzende alınacak: **laptop hoparlörü, Windows ses düzeyi %70, telefon laptopun sol
yanında, kenarından 2 cm, ekran yukarı.** 19 Aralık akşamı denetlendiğinde varsayılan çıkış laptop hoparlörüydü ("Hoparlörler
(2- Realtek(R) Audio)", TV uç noktası etkin değil); ses düzeyi %72'de bulundu ve %70'e (−5,33 dB) getirildi. Başka
hiçbir ses ayarı değiştirilmedi.

### Laptop hoparlöründe etkin ses işleme (yalnızca okundu)

| | Durum (19 Aralık 2026, 18.59) |
|---|---|
| Windows ses geliştirmeleri | **açık** (aygıt varsayılanı; "geliştirmeleri kapat" bayrağı ayarlı değil) |
| Uzamsal ses | kapalı |
| Akış etkileri | Dolby (`DolbyDax3Apo.dll`), intelliGo (`IGOAPO2.dll`) |
| Kip etkileri | intelliGo |
| Uç nokta etkileri | Dolby, Realtek (`RltkAPOU642.dll`) |
| Dolby | **etkin**; seçili profil "game"; ses düzeyi dengeleyici (volume leveler) açık, sanal surround açık, grafik ekolayzer düz |
| Uygulamalar ve hizmetler | Dolby Access 3.27, Realtek Audio Control 1.52; DolbyDAXAPI, IgoAudioService, RtkAudioUniversalService çalışıyor |

- **Sonuç:** laptop hoparlörüne giden ses işlenmiş sestir: Dolby'nin ses düzeyi dengeleyicisi ve hoparlör ayarı,
  intelliGo ve Realtek etkileri zincirde. Realtek ve intelliGo etkilerinin iç ayarları okunamıyor (üreticiye özgü,
  belgelenmemiş); yalnızca kurulu ve zincirde oldukları biliniyor.
- **7.1 sırasında aynı ayarlar geçerli miydi: bilinmiyor.** O kayıtlarda çıkıştaki ses işleme kaydedilmedi. Dolby'nin
  ayar dosyası (`C:\ProgramData\Dolby\DAX3\Runtime.xml`) 19 Aralık 15.53'te, yani üç 7.1 kaydından da sonra (Edge 17
  Aralık; Cloud ve Adaptive 19 Aralık 14.48–15.06) yazılmış; önceki içeriği saklı değil. Kayıt defterindeki ilgili
  anahtar ses hizmetlerince sürekli yeniden yazıldığı için ondan da tarih çıkmıyor. Bilinen tek şey bileşenlerin
  ölçümlerden önce kurulu olduğu (sürücü deposu: Dolby DAX3 1 Ocak 2025, Realtek APO 21 Ekim 2025, intelliGo 5 Kasım 2024).
- **Olası bağlantı (kanıtlanmadı):** laptop kayıtlarında görülen düzeye bağlı sıkıştırma (0,84 dB/dB; teşhis bölümü)
  TV kalibrasyonunda yoktu (0,98 dB/dB). Dolby'nin ses düzeyi dengeleyicisi bunun olası nedenidir; sınanmadı.
- Hiçbir ayar kapatılmadı. Kapatılırsa 7.1 ile kalan ölçümler aynı düzende olmaz; bu yüzden karar Berkay'da.

Bundan sonra her ölçümün `run.json` dosyasına `playback_processing` alanı yazılıyor (`audio_processing_state.py`:
aygıt, geliştirme durumu, etki zinciri, Dolby ayarları, ayarların parmak izi; ölçümden önce ve sonra okunur, arada
değişen ayar varsa adıyla uyarır). Kayıt defterindeki bir değer ayar değil durum çıktı (ses akışı etkinken 2–3, boştayken
0); parmak izine girmiyor, ayrıca yazılıyor. Sessiz denemede (1 dakika) parmak izi sabit kaldı; sesli, 8 dakikalık bir
çalmada başka bir değerin oynayıp oynamadığı ilk ölçümde görülecek. Üç 7.1 kaydının `run.json` dosyasına bugünkü durum `"valid_at_measurement": "bilinmiyor"`
notuyla eklendi (özgün dosyalar: `run_yedek_20261219.json`; diğer alanlar değişmedi).

## Sunucuda ham ses kaydının yanıt süresine etkisi (19 Aralık 2026)

Kalan Cloud ve Adaptive kayıtlarında sunucu telefonun gönderdiği sesi saklayacak (`--dump-dir`). Soru: bu, yanıt süresini
etkiliyor mu? `server.py` değişmedi: saklama zaten yanıt yolunun dışında. Pencere log iş parçacığına bırakılıyor, yazma
orada yapılıyor; sunucunun bildirdiği işlem süresi (`handler_ms`) bu noktadan önce ölçülüyor.

**Sonuç: fark saptanmadı; saklama açık kalıyor.** Çözünürlük uygulamanın hızında ±1 ms, art arda isteklerde ±0,5 ms.

### Yazma işinin süresi (sunucusuz, doğrudan)

Sunucunun pencere başına yaptığı işin aynısı (32 000 bayt ekleme + dizin satırı), 1900 pencere, dosya 0'dan 61 MB'a:
ortanca 0,30 ms, %95'lik 0,42 ms, en uzun 1,6 ms. Dosya büyüdükçe artmıyor (çeyreklere göre ortanca 0,32 / 0,29 / 0,29 /
0,29 ms). Yazma yanıttan sonra başlıyor ve bir sonraki pencereden (250 ms sonra) çok önce bitiyor.

### Karşılaştırma

Bu bilgisayarda, yalnızca 127.0.0.1 üzerinde üç ölçüm sunucusu: biri saklamalı, ikisi saklamasız (aynı ayarlı iki süreç,
süreçler arası farkı görmek için). Telefonun TV kalibrasyonunda gönderdiği 393 gerçek pencere, kısa bloklarla ve sırası her
turda ters çevrilerek gönderildi. Fark blok bazında eşli hesaplandı (her blokta ortanca, ilk 2 istek atılır; t dağılımıyla
%95 güven aralığı). Gidiş-dönüş süresi, ms:

| Düzen | Saklamalı − saklamasız (1.) | Saklamalı − saklamasız (2.) | Aynı ayarlı iki süreç |
|---|---|---|---|
| Art arda (30 tur × 30 istek) | +0,14 [−0,31; +0,59] | +0,26 [−0,03; +0,54] | +0,12 [−0,35; +0,59] |
| 4 pencere/sn (48 tur × 20 istek) | +0,20 [−0,75; +1,16] | −0,56 [−1,56; +0,44] | −0,76 [−2,16; +0,63] |

- Bütün aralıklar sıfırı içeriyor; saklamalı sunucunun farkı, aynı ayarlı iki sürecin kendi farkından büyük değil.
- Sunucu ortancaları 4 pencere/sn'de 34,5 / 35,4 (saklamalı) / 34,7 ms; art arda 24,8 / 25,1 (saklamalı) / 24,9 ms.
  Sunucunun kendi `handler_ms` ve `model_ms` sürelerinde de aynı tablo (bkz. `ozet.json`).
- Saklanan ses eksiksiz: 1900 / 1900 pencere, gönderilenle bayt bayt aynı (önceki iki denemede 800 / 800 ve 1540 / 1540).

### Bilinen sorunlar

- **İlk iki deneme yanıltıcıydı ve tasarım değiştirildi.** Uzun bloklarla (80 ve 200 istek; 2 ve 6 tur) yapılan ilk
  denemelerde istekler tek tek bağımsız sayılarak hesaplanan aralık 4 pencere/sn'de +0,69 ms [+0,10; +1,27] verdi, yani
  "fark var" görünüyordu. Blok bazında bakınca aynı veride bloktan bloğa fark −3,8 ile +9,3 ms oynuyor; doğru hesap
  +1,05 ms [−3,7; +5,8] (6 tur), yani o deneme hiçbir şey ayıramıyor. Bilgisayarın durumu bloktan bloğa birkaç ms
  değişiyor; kısa bloklar ve çok tur bunu dengeliyor. İlk denemelerin verisi `kisa/` ve `uzun/` klasörlerinde duruyor.
- **1 ms'den küçük bir etki bu karşılaştırmayla dışlanamaz.** Yazma süresi (0,3 ms, yanıttan sonra) böyle bir etki için
  mekanizma olmadığını gösteriyor. Karşılaştırma için: Cloud yolunun telefondaki ortanca gecikmesi 51 ms.
- Ölçüm bu bilgisayarın içinde yapıldı (telefon ve Wi-Fi yok); asıl sunucuya ve `server_metrics.csv` dosyasına dokunulmadı.

Betik `measure_dump_overhead.py` (`--layout NDN --blocks 30 --block-size 30 --paced-blocks 48 --paced-size 20`; yazma
süresi için `--write-cost 1900`). Ham veriler `olcum_loglari/2026-12-19_sunucu_ham_ses_kaydi/` (`kisa_bloklar/`:
`istekler.csv`, `ozet.json`, sunucu logları; `yazma_suresi.json`).

## İki telefonlu kalibrasyon karşılaştırması: hazırlık (19 Aralık 2026; kayıt alınmadı)

İkinci telefonla ölçüm gününde (7.4) iki telefon aynı konuma sırayla konup aynı kalibrasyon sesini kaydedecek. İki
kaydın göreli frekans yanıtları (her biri kendi 500–4000 Hz ortalamasına göre) birbirinden çıkarılınca hoparlör ve oda
düşer, telefonlar arasındaki fark kalır. Böylece 350 Hz altı kaybın bu telefona özgü olup olmadığı doğrudan görülür.

- **Betik:** `compare_calibrations.py <A klasörü> <B klasörü>`; çıktı `analiz_ciktilari/telefon_karsilastirma/`
  (`ozet.md`, `karsilastirma.json`, `fig_telefon_karsilastirma.png/pdf`). `run_measurement.py` artık `--serial` alıyor
  (iki telefon aynı anda bağlıyken) ve cihazın seri numarasını `run.json`'a yazıyor.
- **Karar kuralı (önceden sabit):** 350 Hz altında, iki kayıtta da gürültünün üstünde kalan noktalardaki ortalama fark
  (A − B) ±3 dB içindeyse "aynı" (kayıp bu telefona özgü değil); −6 dB ya da daha fazlaysa "A daha zayıf" (kaybın en
  az bu kadarı A'nın kayıt zincirine ait); arası "belirsiz". Eşikler incelenen kaybın büyüklüğüne (13–16 dB) ve süpürme
  yinelemesindeki farka (yaklaşık 1 dB) göre seçildi.
- **Yapay kayıtlarla sınandı:** aynı düzenekte (hoparlör 200 Hz yüksek geçiren) mikrofonu 300 Hz yüksek geçiren bir
  telefon ile düz bir telefon: beklenen ortalama fark −12,36 dB, bulunan −12,36 dB (en büyük nokta sapması 0,11 dB);
  karar "A daha zayıf". Aynı yanıtlı, kazancı 4 dB farklı iki telefon: fark 0,0 dB, karar "aynı".
- **Betik ayrıca denetliyor:** iki kayıtta kalibrasyon sinyali, konum metni, Windows ses düzeyi, çıkış aygıtı ve
  bilgisayarın ses işleme ayarları aynı mı; kayıtlar arası süre; her kaydın kendi uyarıları.
- **Sınırlar:** B'de de görülen kayıp düzeneğe mi yoksa iki telefona birden mi ait, bu karşılaştırma ayıramaz. Laptop
  hoparlörü alçak frekansta zayıf olduğundan karşılaştırma yalnızca iki kayıtta da gürültünün üstünde kalan
  frekanslarda yapılır; hangi frekansa kadar inildiği raporda yazar. Üç noktadan azsa "yapılamadı" der.

Kayıt adımları `compare_calibrations.py` başlığında ve README'de.

## 7.2 hazırlık: kayıt içi yük programı ve ön deneme (19 Aralık 2026)

7.2 (CPU eşiği) için yapay yükün kayıt içinde değişmesi gerekiyordu (Berkay'ın onayıyla uygulama değişti). Asıl ölçüm
henüz alınmadı; bu bölüm değişikliği, denetimleri ve düzeyleri seçmek için alınan ön denemeyi kaydeder.

### Uygulamadaki değişiklik

- Ayar dosyasında `load.schedule` (isteğe bağlı): `{threads, duty_percent, seconds}` basamakları kaydın başından
  itibaren sırayla uygulanır, sonuncusu bitince sabit düzeye dönülür. Liste yoksa dosya ve davranış eskisiyle aynı.
- `load_threads` ve `load_duty_pct` sütunları artık pencere işlenmeye başlarken geçerli olan düzeyi yazar (sütun
  sayısı aynı, 44). Geçişlerin planlanan ve gerçekleşen anları telefondaki `run_<oturum>.json` dosyasına
  (`load_steps`) yazılır. Kurallar, eşikler, Mel ve model değişmedi.
- `run_measurement.py --load-levels`: programı telefondaki ayar dosyasına yazar, kayıt görülünce dosyayı eski haline
  döndürür, uygulamanın beklenen ayarla başladığını ve programın tamamlandığını denetler.

### Denetimler

- Uygulama denetimleri (emülatör): 44 / 44; 18'i yük programı için yeni. Sunucu gerektiren 9 denetim bu kez
  çalıştırılmadı (ilgili kod değişmedi).
- Emülatörde programlı kayıt: 6 geçiş planlanan andan en çok 8 ms sonra; 83 satırın hepsinde düzey basamağıyla aynı.
- Telefonda, kayıt sürerken: yük iş parçacıkları boru hattı iş parçacıklarıyla aynı öncelikte (nice 0), sayıları
  basamakla aynı (31. sn'de 1, 59. sn'de 3, 88. sn'de 6).

### Kullanılmayan iki kayıt

- **Öncelik hatası (20.18, `edge_1797700727726`).** İlk sürümde yük iş parçacıkları, kendilerini oluşturan program iş
  parçacığının yüksek önceliğini devralıyordu (Java 10, nice -8; olması gereken 5, nice 0). Yük boru hattının önüne
  geçti: 12 iş parçacığı ve üstünde pencere başına süre 0,7–2,5 sn, kuyruk 8,4 sn. Denetimle doğrulandı ve düzeltildi.
  Loglar klasörde, içinde `NOT.md` var; sayıları kullanılmaz. Sabit yükte (programsız) bu hata yoktu.
- **Yüksüz başlayan kayıt (20.57).** Telefonda kayıt 1,1 sn sonra durup 5 sn sonra yeniden başladı; betik ayarı ilk
  kayıtta geri aldığı için ikinci kayıt programsız başladı. Çalma durduruldu, loglar çekilmedi. Betik artık kaydın
  ilk 7 saniyede durdurulduğunu görünce çalmayı kesiyor (gerçek bir durdurmayla sınanmadı).

### Ön deneme (21.01, `olcum_loglari/2026-12-19_cpu_esigi_on_deneme/edge_1797703279411`)

Edge modu, Fold 9'dan 50 kayıt (doğruluğa bakılmadı), 7.1 düzeni. 14 düzey artan sırayla, tek tekrar, 10 sn yük +
4 sn ara; her basamağın ilk 4 sn'si atıldı (basamak başına 6 sn, 11–23 çıkarım).

| İş parçacığı | CPU baskısı, ortanca (%10–%90) | Gecikme, ortanca (ms) | %95 (ms) | Mel, ortanca (ms) | En uzun kuyruk (ms) |
|---|---|---|---|---|---|
| 0 | 6,6 (1,1–6,7) | 33,5 | 48 | 24,5 | 4 |
| 1 | 5,9 (1,4–7,4) | 32 | 40 | 24 | 4 |
| 2 | 5,5 (2,2–6,3) | 52,5 | 65 | 41 | 3 |
| 3 | 6,4 (5,1–8,3) | 52 | 81 | 41 | 3 |
| 4 | 5,9 (3,0–6,4) | 58,5 | 80 | 44,5 | 5 |
| 6 | 17,2 (15,6–18,4) | 80 | 94 | 62,5 | 5 |
| 8 | 48,7 (34,0–65,9) | 99 | 175 | 77 | 12 |
| 10 | 64,0 (52,7–70,9) | 124 | 172 | 95 | 141 |
| 12 | 71,6 (70,8–74,8) | 161 | 302 | 127,5 | 225 |
| 16 | 86,2 (76,6–86,9) | 181 | 334 | 137 | 256 |
| 24 | 74,9 (62,8–84,7) | 165 | 518 | 136 | 929 |
| 32 | 84,6 (78,4–90,3) | 131 | 342 | 108 | 650 |
| 48 | 86,2 (70,8–90,4) | 171 | 588 | 103 | 1606 |
| 64 | 84,3 (79,4–89,2) | 145 | 597 | 130 | 857 |

- **Baskı, gecikmenin arttığı ilk bölgeyi görmüyor.** 0–4 iş parçacığında baskı %6 dolayında kalırken Edge gecikmesi
  2 iş parçacığında 33'ten 52 ms'ye çıkıyor (Mel 24 → 41 ms). Baskı, Mel çıkarımının CPU süresinin duvar süresine
  oranından hesaplanıyor; işlem yavaş çekirdekte çalışınca ikisi birlikte uzuyor. Olası neden iki hızlı çekirdeğin
  yükle dolması (telefonda 2 hızlı + 6 yavaş çekirdek var); ayrıca sınanmadı.
- **Baskı çekirdek sayısı aşılınca yükseliyor:** 6 iş parçacığında %17, 8'de %49, 12'de %72, 16'da %86. 16'dan sonra
  artmıyor (%75–86 arasında oynuyor).
- **Gecikme 12 iş parçacığından sonra 130–180 ms arasında kalıyor,** %95'lik değer 600 ms'ye kadar çıkıyor. Kuyruk 24
  ve üstünde 0,7–1,6 sn'ye ulaşıyor, 4 sn'lik arada boşalıyor. Hiçbir pencere kaybolmadı (1026 satır).
- Geçişler planlanan andan en çok 107 ms sonra. Program bittikten sonra yüksüz gecikme 33 ms (baştaki 34 ms);
  batarya sıcaklığı 27 → 29 °C.

Bilinen sınırlar: tek tekrar ve basamak başına 6 sn, yani düzey başına 11–23 çıkarım; düzeyler artan sırada (ısınma
ve sıra etkisi ayrılamaz); yalnızca Edge. Yüksek düzeylerdeki iniş çıkışlar (ör. 24 iş parçacığında %75) bu
belirsizliğin içinde. Sayılar düzey seçmek içindir, makalede kullanılmaz.

Tablo `analyze_cpu_threshold.py` ile üretildi; çıktılar `analiz_ciktilari/cpu_esigi/on_deneme/`.

## 7.2 ilk kayıtlar (19 Aralık 2026): ekran kapanması sorunu ve ön sonuç

Üç kayıt alındı (Edge; Cloud + ham ses; Cloud + Mel), ama telefonun ekranı kayıtlar sırasında kapandığı için
basamakların bir bölümü kullanılamıyor. Aşağıdaki sayılar **ön sonuçtur**. Üç kayıt 20 Aralık'ta ekran açıkken
yinelendi; **asıl sonuç bir sonraki bölümdedir**, bu bölümdeki geçerli basamaklar orada ikinci tekrar olarak kullanılır.

### Düzen

7.1 düzeni (laptop hoparlörü, Windows %70, telefon laptopun sol yanında 2 cm, ekran yukarı), aynı 100 Fold 10 kaydı
(tohum 1). Kayıt içinde 9 yük düzeyi (0, 1, 2, 4, 6, 8, 12, 16, 32 iş parçacığı, %100 doluluk) × 3 tekrar, karışık
sırayla (tohum 1; üç kayıtta aynı sıra), 12 sn yük + 4,5 sn ara, ilk basamak kaydın 10. saniyesinde. Düzeyler ön
denemeden seçildi: baskının 0–86 aralığını kapsayacak biçimde, ayrıca gecikmenin baskı yükselmeden arttığı 1–4 bölgesi
için 1, 2 ve 4 eklendi (plandaki "yalnızca baskıya göre" ölçütünden sapma; doğruluğa bakılmadı). Yapay gecikme yok
(yerel ağ). Loglar `olcum_loglari/2026-12-19_cpu_esigi/`.

### Sorun: ekran kapanınca uygulama arka plana düşüyor

Telefonun uyku süresi 60 sn. Ekran kapanınca yaklaşık 5 sn içinde uygulamanın **mikrofonu sessize alınıyor** (logda rms
tam 0) ve **ağı kesiliyor** (network_type NONE; sistem uygulamanın TCP soketlerini kapatıyor). Cloud istekleri 5'er sn
bekleyip cihaza düşüyor, pencereler birikiyor. Ekran açılıp kilit kaldırıldıktan yaklaşık 5 sn sonra düzeliyor. Bu,
moddan bağımsız (Edge kaydında da mikrofon sustu). Kanıt: telefonun günlüğündeki ekran olayları
(`telefon_gunlugu_ekran_olaylari.txt`, `ekran_olaylari.json`) loglardaki rms ve network_type ile aynı anlara düşüyor.

| Kayıt | Ekranın kapalı olduğu aralık (sn) | Bozulan basamak (27'de) | Bozulan düzeyler |
|---|---|---|---|
| Edge (`edge_1797706251536`) | 197–236 | 4 | 12, 0, 2, 4 (ikinci tekrarları) |
| Cloud + ham ses (`cloud_1797708072640`) | 291–308 (ve çalma bittikten sonra 524–543) | 2 | 32 (ikinci), 1 (üçüncü) |
| Cloud + Mel (`cloud_1797709402182`) | 60–67, 77–282 | 14 | 4.–17. basamaklar |

Önceki kayıtlar etkilenmedi: 7.1'in üç kaydında (17 ve 19 Aralık), TV kalibrasyonunda ve geçerli ön denemede rms tam 0
olan ya da ağı NONE olan satır yok (aynı denetimle bakıldı).

**Ayıklama kuralı** (`analyze_cpu_threshold.py`, gecikmeye bakmaz): bir basamak, süresi içinde işlenen pencerelerden
herhangi birinde rms tam 0, network_type NONE ya da cloud isteği başarısız ise düzey istatistiklerine girmez.
`--keep-disturbed` ile hepsi hesaba katılabilir.

### Ön sonuç (yalnızca geçerli basamaklar)

Her basamağın ilk 4 sn'si atıldı. Gecikme: pencere başına ortanca, ms; köşeli ayraçta tekrar ortancalarının aralığı.
Baskı: o kayıtta ölçülen CPU baskısının ortancası, %. T: hesaba giren tekrar sayısı.

| İş parçacığı | Edge: gecikme | baskı | T | Cloud + ham ses: gecikme | baskı | T | Cloud + Mel: gecikme | baskı | T |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 32 | 2 | 2 | 56,5 | 2 | 3 | 51 | 4 | 2 |
| 1 | 32 | 1 | 3 | 64 | 2 | 2 | 51 | 2 | 2 |
| 2 | 61 | 9 | 2 | 58 | 4 | 3 | 66,5 | 4 | 1 |
| 4 | 59 | 7 | 2 | 66 | 11 | 3 | 83,5 | 11 | 1 |
| 6 | 81,5 | 36 | 3 | 71 | 28 | 3 | 104 | 22 | 1 |
| 8 | 119 | 52 | 3 | 78 | 54 | 3 | 132 | 48 | 1 |
| 12 | 132 | 63 | 2 | 77 | 64 | 3 | 158,5 | 55 | 1 |
| 16 | 173 | 73 | 3 | 89 | 61 | 3 | 178 | 63 | 2 |
| 32 | 198 | 77 | 3 | 89 | 79 | 2 | 193 | 79 | 2 |

Edge − Cloud + ham ses (ms; pozitifse Edge daha yavaş; %95 güven aralığı basamak bloklu bootstrap, 4000 örnek):

| İş parçacığı | Fark | %95 GA | Sonuç | Edge kaydında baskı (%) |
|---|---|---|---|---|
| 0 | −24,5 | −28 … −21 | Edge hızlı | 2 |
| 1 | −32 | −35 … −27 | Edge hızlı | 1 |
| 2 | 3 | −8,5 … 29 | ayırt edilemiyor | 9 |
| 4 | −7 | −11 … −1 | Edge hızlı | 7 |
| 6 | 10,5 | 0,5 … 22,5 | ham ses hızlı (tekrarlar örtüşüyor) | 36 |
| 8 | 41 | 28 … 68,5 | ham ses hızlı | 52 |
| 12 | 55 | 43 … 68,5 | ham ses hızlı | 63 |
| 16 | 84 | 51 … 115 | ham ses hızlı | 73 |
| 32 | 109 | 73 … 192 | ham ses hızlı | 77 |

- **Ham ses yolu yükten az etkileniyor:** 56,5 ms'den 89 ms'ye çıkıyor (telefonda Mel çıkarımı yok). Edge aynı
  aralıkta 32'den 198 ms'ye, Cloud + Mel 51'den 193 ms'ye çıkıyor.
- **Kesişme 4 ile 8 iş parçacığı arasında:** 4'te Edge hâlâ biraz hızlı (baskı %7), 6'da ham ses 10 ms hızlı ama
  tekrarlar örtüşüyor (baskı %36), 8 ve üstünde ham ses açıkça hızlı (baskı %52 ve üstü). Yani ham ses yolu Edge'i
  **%80'in çok altında bir baskıda** geçiyor; kesin değer bu veriyle %10–50 aralığından dar verilemez.
- **Baskı ölçüsünün iki sınırı** (ön denemeyle aynı): 2–4 iş parçacığında Edge gecikmesi ikiye katlanırken baskı %10'un
  altında kalıyor; en ağır yükte bile baskının ortancası %80'e ulaşmıyor (Edge kaydında %77, tekrarlar %76–88).
- **Cloud + Mel hiçbir düzeyde Edge'den açıkça hızlı değil** (Mel telefonda çıkarıldığı için yükten Edge kadar
  etkileniyor); ama bu yolun çoğu düzeyi tek tekrara dayanıyor.

Eşiğe dokunulmadı. Kesişme yerel ağda (yapay gecikme yok) ölçüldü; başka RTT'ler için 7.1 eğrisiyle hesap gerekir.

### Bu oturumdaki diğer aksaklıklar

- **Cloud + Mel'in ilk denemesi (22.33):** betiğe Mel yolunda geçersiz olan `--dump-dir` seçeneği verildi (benim hatam);
  betik "ham ses saklanmıyor" deyip çalmayı 20 sn sonra durdurdu. Betik artık bu birleşimi baştan reddediyor. O kayıt
  telefonda 9,5 dk sürdü (ses çalmadan), logları çekilmedi.
- **Cloud + ham ses kaydındaki kesinti** önce Wi-Fi kesintisi sanıldı; ekran kapanması olduğu sonradan anlaşıldı.

### Alınan önlem

- `run_measurement.py`: ekran çalma bitmeden kapanabilecekse (uyku süresi çalmadan kısa ve "şarjdayken uyanık kal"
  kapalı) ölçüm başlamıyor; kayıt bitince ekran olayları ve bozulan satır sayıları `run.json`'a (`phone_screen`)
  yazılıyor, çalma sırasında bozulma varsa kayıt "EKSİK" sayılıyor. Kayıt sırasında telefon yoklanmıyor (ölçümü
  etkilemesin). Yardımcı işlevler 19 Aralık kayıtlarıyla sınandı; başlangıç denetimi gerçek bir ölçümle henüz sınanmadı.
- 7.3–7.5 için de geçerli: ekran açık ve uygulama önde olmalı. Batarya ölçümünde (7.5) telefon şarjda olmayacağı için
  "şarjdayken uyanık kal" işe yaramaz; o ölçümden önce ayrıca karar gerekiyor (uyku süresini uzatmak ya da uygulamada
  kayıt sırasında ekranı açık tutmak; ikincisi kod değişikliği, onay ister).

### Yineleme için önceden sabitlenen kural

Kayıtlar ekran açıkken yinelenirse **asıl sonuç yinelenen kayıtlardan** verilir; 19 Aralık kayıtlarının geçerli
basamakları ikinci tekrar olarak ayrıca raporlanır (birleştirilmez). Bu kural yeni kayıtlar alınmadan yazıldı.

Çıktılar: `analiz_ciktilari/cpu_esigi/2026-12-19_ilk_kayitlar/` (`duzeyler.csv`, `basamaklar.csv`, `karsilastirma.csv`,
`baski_dilimleri.csv`, `ozet.md`, `fig_cpu_esigi.png`). Yeniden üretmek için:
`python analyze_cpu_threshold.py olcum_loglari/2026-12-19_cpu_esigi/edge_1797706251536 olcum_loglari/2026-12-19_cpu_esigi/cloud_1797708072640 olcum_loglari/2026-12-19_cpu_esigi/cloud_1797709402182 --out analiz_ciktilari/cpu_esigi/2026-12-19_ilk_kayitlar`

## 7.2 CPU eşiği: asıl sonuç (20 Aralık 2026; ekran açıkken yineleme)

Yük altında üç yolun gecikmesi ölçüldü: Edge, Cloud + ham ses, Cloud + Mel. 19 Aralık kayıtları ekran kapanması
yüzünden eksik kaldığı için üçü de ekran açıkken yinelendi. Önceden yazılan kurala göre **asıl sonuç bu kayıtlardır**;
19 Aralık'ın geçerli basamakları ayrı bir tekrar olarak aşağıda karşılaştırılıyor, birleştirilmedi.

### Düzen

19 Aralık ile aynı: 7.1 düzeni (laptop hoparlörü, Windows %70, telefon laptopun sol yanında 2 cm, ekran yukarı), aynı
100 Fold 10 kaydı (tohum 1), 9 yük düzeyi × 3 tekrar, aynı karışık sıra (tohum 1), 12 sn yük + 4,5 sn ara, yapay
gecikme yok (yerel ağ; 7.1'de bu ağda RTT yaklaşık 8 ms ölçülmüştü, Edge ve Cloud modlarında RTT yoklaması olmadığı için
bu kayıtlarda RTT yok). Tek fark: telefonda "şarjdayken uyanık kal" açık ve uyku süresi 10 dk (Berkay telefonda ayarladı;
adb ile ayarlanamadı, Xiaomi bunun için ayrı güvenlik izni istiyor). Kayıt sırası: Cloud + Mel (11.53), Edge (12.06),
Cloud + ham ses (12.17). Loglar `olcum_loglari/2026-12-20_cpu_esigi/`, çıktılar `analiz_ciktilari/cpu_esigi/2026-12-20/`.

### Denetimler

| Kayıt | Klasör | Pencere | Kayıp | Geçerli basamak | Ekran olayı | Sessiz / ağsız satır | Cihaza düşen | En uzun kuyruk (ms) | Sıcaklık (°C) |
|---|---|---|---|---|---|---|---|---|---|
| Edge | `edge_1797757610961` | 1912 | 0 | 27 / 27 | 0 | 0 / 0 | – | 1055 | 29 → 32 |
| Cloud + ham ses | `cloud_1797758243085` | 1916 | 0 | 27 / 27 | 0 | 0 / 0 | 0 | 659 | 31 → 34 |
| Cloud + Mel | `cloud_1797756823010` | 1902 | 0 | 27 / 27 | 0 | 0 / 0 | 0 | 3210 | 24 → 30 |

Üç kayıtta da yük programı tam (geçişler planlanan andan en çok 68 ms sonra), çalma tam, ayar dosyası kayıttan sonra
özgün haline döndü, hoparlörün ses işleme ayarları kayıt boyunca değişmedi. Cloud isteklerinin hepsi sunucu loguyla
eşleşti (1558 ve 1552); ham ses kaydında sunucu 1558 pencerenin sesini sakladı. Yüksüz basamaklar kayıt boyunca kaymadı
(Edge 32 / 32 / 32 ms; ham ses 54 / 61 / 58; Mel 48 / 50 / 50), yani ısınma kayıt içinde sonucu kaydırmadı.

### Sonuç

Her basamağın ilk 4 sn'si atıldı (baskı ölçüsü son 4 sn'nin ortalaması). Gecikme: pencere başına ortanca [tekrar
ortancalarının en küçüğü–en büyüğü], ms. Baskı: o kayıtta ölçülen CPU baskısının ortancası, %. Her düzeyde 3 tekrar,
düzey başına 69–84 çıkarım.

| İş parçacığı | Edge: gecikme | %95 | baskı | Cloud + ham ses: gecikme | %95 | baskı | Cloud + Mel: gecikme | %95 | baskı |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 32 [32–32] | 34 | 1 | 56 [54–61] | 80 | 2 | 50 [48–50] | 60 | 1 |
| 1 | 32 [32–32] | 42 | 2 | 59 [54–62] | 69 | 2 | 50 [48–53] | 78 | 2 |
| 2 | 53 [50–53] | 59 | 2 | 52 [49–54] | 64 | 4 | 72 [70–73] | 89 | 3 |
| 4 | 60 [59–60] | 74 | 6 | 55 [53–60] | 69 | 7 | 81 [78–86] | 101 | 4 |
| 6 | 78 [75–79] | 96 | 14 | 57 [55–59] | 69 | 11 | 100 [92–114] | 154 | 14 |
| 8 | 97 [95–104] | 133 | 43 | 67 [64–82] | 106 | 38 | 125 [122–130] | 172 | 40 |
| 12 | 134 [134–136] | 208 | 57 | 76 [69–89] | 111 | 46 | 169 [153–184] | 297 | 61 |
| 16 | 132 [121–156] | 286 | 62 | 76 [71–86] | 114 | 57 | 198 [175–240] | 370 | 60 |
| 32 | 155 [150–159] | 591 | 83 | 82 [77–90] | 147 | 76 | 237 [201–269] | 599 | 73 |

Edge − diğer yol (ms; pozitifse Edge daha yavaş; %95 güven aralığı basamak bloklu bootstrap, 4000 örnek):

| İş parçacığı | Edge kaydında baskı (%) | Edge − ham ses | %95 GA | Sonuç | Edge − Mel | %95 GA | Sonuç |
|---|---|---|---|---|---|---|---|
| 0 | 1 | −24 | −29 … −22 | Edge hızlı | −18 | −19 … −15,5 | Edge hızlı |
| 1 | 2 | −27 | −30 … −22 | Edge hızlı | −18 | −22 … −16 | Edge hızlı |
| 2 | 2 | 1 | −4 … 4 | ayırt edilemiyor | −18,5 | −23 … −16 | Edge hızlı |
| 4 | 6 | 5 | 0 … 9 | ayırt edilemiyor | −21 | −27 … −17 | Edge hızlı |
| 6 | 14 | 21 | 14,5 … 25 | ham ses hızlı | −22 | −35 … −13 | Edge hızlı |
| 8 | 43 | 30 | 15 … 42 | ham ses hızlı | −28 | −40,5 … −11 | Edge hızlı |
| 12 | 57 | 58 | 45 … 72 | ham ses hızlı | −35 | −61 … −13 | Edge hızlı |
| 16 | 62 | 56 | 40 … 84 | ham ses hızlı | −66 | −115 … −22 | Edge hızlı |
| 32 | 83 | 73 | 45 … 92 | ham ses hızlı | −82 | −142 … −27 | Edge hızlı |

- **Ham ses yolu Edge'i 1 ile 6 iş parçacığı arasında geçiyor.** 1'de Edge 27 ms hızlı; 2 ve 4'te iki yol 5 ms içinde ve
  ayırt edilemiyor; 6 ve üstünde ham ses hızlı, tekrarları da Edge'inkilerden ayrık. Ölçülen baskı cinsinden: kesişme
  bölgesinde baskı %2–6, ham sesin açıkça öne geçtiği ilk düzeyde **%14**. Bu, %80 eşiğinin çok altı.
- **Neden:** Edge'de artan süre Mel çıkarımı (ortanca 24 → 118 ms); model çıkarımı 2–3 ms'de kalıyor. Ham ses yolunda
  telefonda Mel yok; gecikmesi 56 → 82 ms (istek süresi 53 → 72 ms).
- **Cloud + Mel hiçbir düzeyde Edge'den hızlı değil** (18–82 ms yavaş, bütün güven aralıkları sıfırın altında): Mel
  telefonda çıkarıldığı için aynı yavaşlamayı yaşıyor, üstüne ağ süresi ekleniyor. CPU yükü altında kazandıran yalnızca
  ham ses yolu.
- **Kuyruk:** en ağır yükte Mel yolu gerçek zamanın gerisine düşüyor (32 iş parçacığında kuyruk ortancası 1,9 sn, en çok
  3,2 sn; 16'da en çok 1,3 sn). Edge'de 32'de ortanca 0,29 sn, en çok 1,1 sn; ham seste ortanca 8 ms, en çok 0,54 sn.
  Hiçbir kayıtta pencere kaybolmadı.

### %80 eşiği ve baskı ölçüsü

- **Eşik geç kalıyor.** Baskının ortancası %80'i yalnızca en ağır düzeyde geçiyor (Edge kaydında 32 iş parçacığı: %83,
  tekrarlar %78–84). O düzeyde bile pencerelerin %44'ünde baskı %80'in üstünde (basamağın ilk 4 sn'si atılınca %68);
  16 iş parçacığı ve altında hiçbir pencerede geçmiyor. Oysa ham ses yolu 6 iş parçacığından (baskı %14) itibaren
  hızlı: 8–16 arasında, baskı %43–62 okurken, Edge 30–58 ms geride.
- **Baskı ilk yavaşlamayı görmüyor.** 0 → 4 iş parçacığında Edge gecikmesi 32 → 60 ms olurken baskı %1 → %6. Pencere
  bazında: Edge kaydında baskısı %0–10 okunan 314 pencerenin düzey ortancaları 32–76 ms arasında, yani aynı baskı okuması
  iki katı aşan gecikme farklarına karşılık gelebiliyor (`baski_dilimleri.csv`).
- Eşiğe ve kurallara dokunulmadı; bu ölçüm yolları karşılaştırır, Adaptive modun kararını değil (o 7.3'te).

### 19 Aralık kayıtlarıyla tutarlılık (ayrı tekrar)

Edge − Cloud + ham ses (ms), iki günde:

| İş parçacığı | 0 | 1 | 2 | 4 | 6 | 8 | 12 | 16 | 32 |
|---|---|---|---|---|---|---|---|---|---|
| 19 Aralık (geçerli basamaklar; Edge ya da ham seste 2 tekrar olan düzeyler: 0, 1, 2, 4, 12, 32) | −24,5 | −32 | 3 | −7 | 10,5 | 41 | 55 | 84 | 109 |
| 20 Aralık (asıl) | −24 | −27 | 1 | 5 | 21 | 30 | 58 | 56 | 73 |
| Edge kaydında baskı, 19 / 20 Aralık (%) | 2 / 1 | 1 / 2 | 9 / 2 | 7 / 6 | 36 / 14 | 51 / 43 | 63 / 57 | 73 / 62 | 77 / 83 |

- Farkın işareti 4 iş parçacığı dışında her düzeyde aynı. 4'te 19 Aralık'ta Edge 7 ms hızlıydı (GA −11 … −1), 20
  Aralık'ta ham ses 5 ms hızlı (GA 0 … 9): bu düzey iki günde de 10 ms içinde, kesişme bölgesinin içinde.
- 8 ve üstünde ham ses iki günde de açıkça hızlı. 6'da iki günde de hızlı; 19 Aralık'ta tekrarlar örtüşüyordu.
- **Günler arası oynama güven aralıklarından büyük olabiliyor:** ağır yükte Edge 19 Aralık'ta daha yavaştı (16: 173'e
  karşı 132 ms; 32: 198'e karşı 155 ms), Mel 20 Aralık'ta daha yavaş (32: 193'e karşı 237 ms); ham ses en çok 14 ms
  oynadı. Güven aralıkları tek kaydın içindeki yayılımı gösterir, kayıtlar arası yayılımı değil.
- **Baskı okuması da günler arasında oynuyor:** aynı 6 iş parçacığında 19 Aralık'ta %36, 20 Aralık'ta %14. Bu yüzden
  kesişme tek bir baskı değerine bağlanamıyor. İki günü birlikte kapsayan ifade: ham ses yolu Edge'i baskı %14–36
  okurken geçmiş oluyor; baskı %43–51'de (8 iş parçacığı) iki günde de açıkça önde.

### Başka ağlar için hesap (ölçüm değil)

7.1'de yüksüz ham ses yolunun gecikmesi RTT başına 1,08 ms artıyordu. Aynı eğimin yük altında da geçerli olduğu
varsayılırsa (sınanmadı), ham ses yolunun yukarıdaki üstünlüğü yerel ağa göre şu kadar ek RTT'de sıfırlanır:

| İş parçacığı | 6 | 8 | 12 | 16 | 32 |
|---|---|---|---|---|---|
| Fark, 20 Aralık (ms) | 21 | 30 | 58 | 56 | 73 |
| Sıfırlayan ek RTT (ms) | 19 | 28 | 54 | 52 | 68 |
| 19 Aralık farkıyla (ms) | 10 | 38 | 51 | 78 | 101 |

Yani yerel ağdan yaklaşık 70–100 ms daha yavaş bir ağda ham ses yolu, ölçülen en ağır yükte bile Edge'i geçmez. CPU
kuralının bir RTT koşuluyla birlikte düşünülmesi gerekir; bu bir öneri değil, 7.3 ve eşik kararı için not.

### Bilinen sorunlar ve sınırlar

- Yol başına gün başına tek kayıt; tekrarlar kayıt içinde. Günler arası oynama yukarıda.
- Kayıtlar art arda ve ısınarak alındı (Mel 24–30 °C, Edge 29–32 °C, ham ses 31–34 °C). En sıcak kayıt yük altında en
  hızlı, en serin kayıt en yavaş yol; sıcaklığın etkisi ayrıca ölçülmedi.
- Yapay yük: normal öncelikli, %100 dolu meşgul iş parçacıkları. Gerçek uygulamaların yükü (büyük çekirdekleri tutan,
  kesikli, bellek ağırlıklı) farklı davranabilir. Telefon 8 çekirdekli (6 + 2); baskı ölçüsü Mel iş parçacığının yalnızca
  işlemciden yoksun kaldığı süreyi görür, daha yavaş çekirdeğe düşmesini görmez.
- Tek telefon (Redmi 13C), tek ağ (yerel Wi-Fi), sunucu aynı ağda. İkinci telefon 7.4'te.
- Gecikme, pencerenin işlenme süresidir; kuyrukta bekleme ayrı sütunda (yukarıda ayrıca verildi).
- Düzeyler ön denemeden gecikmeye bakılarak seçildi (1, 2, 4 eklendi); doğruluğa bakılmadı. Bu bölümde doğruluk
  hesaplanmadı.

### Bu oturumdaki aksaklıklar

- **Ekran ayarı adb ile açılamadı** (`svc power stayon usb` sonlandırıldı, `settings put` izin hatası verdi); Berkay
  telefonda açtı. `run_measurement.py` başlamadan önce ayarı denetledi ve geçti.
- **Edge kaydının ilk denemesi çalma başlamadan durdu:** telefonda "Cloud yolu" satırına dokunulunca uygulama ayar
  dosyasını yeniden yazdı; betik Edge modunda da cloud yolunu karşılaştırdığı için "beklenen ayarla başlamadı" deyip
  durdu. Betik düzeltildi: Edge modunda yalnızca yük programı karşılaştırılıyor. O oturumun (1797757477524) logu
  telefonda, bilgisayara çekilmedi; hiçbir hesapta yok.
- Betiğin kayıt sonu ekran denetimi üç kayıtta da çalıştı (ekran olayı 0, bozulan satır 0).

### Yeniden üretme

```
python analyze_cpu_threshold.py olcum_loglari/2026-12-20_cpu_esigi/edge_1797757610961 olcum_loglari/2026-12-20_cpu_esigi/cloud_1797758243085 olcum_loglari/2026-12-20_cpu_esigi/cloud_1797756823010 --out analiz_ciktilari/cpu_esigi/2026-12-20
```

Çıktılar: `duzeyler.csv`, `basamaklar.csv`, `karsilastirma.csv`, `baski_dilimleri.csv`, `ozet.md`, `ozet.json`,
`fig_cpu_esigi.png/pdf`. 19 Aralık'ın geçerli basamakları: `analiz_ciktilari/cpu_esigi/2026-12-19_ilk_kayitlar/`.

## 7.3 Adaptive senaryoları (20–21 Aralık 2026)

Madde 6: uyarlanabilir modun kazandığı koşullar. Sekiz kaydın hepsi alındı: 20 Aralık'ta Edge ve kötüleşen ağın üç
kaydı, 21 Aralık'ta sunucu kesintisinin üç kaydı ve CPU yükü altında Adaptive. Son sayılar "Senaryo kararları"
başlığında; "İlk oturum" başlığı altındaki ara sonuç o günkü haliyle duruyor.

**Kısa sonuç:** ölçümden önce yazılan tanımla Adaptive yalnızca CPU yükü senaryosunda kazanıyor. Üç ağ senaryosunda
sonuç yaşının %95'inde Edge'in 42–164 ms gerisinde; doğruluğun ölçüldüğü iki ağ senaryosunda Edge'in 10 puan önünde.
Hiçbir senaryoda, hiçbir ölçütte Cloud'un gerisinde değil; kötüleşen ağda ve kesintide Cloud'un çöktüğü yerde
çalışmayı sürdürüyor.

### Plan (ölçümden önce sabitlendi, Berkay onayladı)

- Düzen 7.1 ile aynı (laptop hoparlörü %70, telefon laptopun sol yanında 2 cm, ekran yukarı), aynı 100 Fold 10 kaydı
  (tohum 1), Cloud yolu ham ses. Ağ olayları bilgisayardan, sunucunun yapay gecikmesiyle; her kayıtta döngü 3 kez.
- **Kötüleşen ağ:** 150 sn'lik döngü `0:30,50:15,100:15,125+40:30,200:15,300:30,0:15` (ms:saniye; `125+40` = 125 ms +
  0–40 ms düzgün dağılımlı oynama, RTT'nin 150 ms eşiğinin iki yanına düşmesi için).
- **Sunucu kesintisi:** `0:45,kesinti:30,0:75`; kesintide sunucu yanıtı 10 sn bekletir (telefonun isteği 5 sn'de,
  ping'i 2 sn'de zaman aşımına uğrar). Yalnızca "yanıt vermeyen sunucu" türü; kapalı port ölçülmüyor.
- **Kollar:** Edge (tek olaysız kayıt; ağa istek göndermediği için üç ağ senaryosunda da kullanılır), Cloud, Adaptive,
  Adaptive `async_probing` kapalı. İyi ağ için ayrı kayıt yok: her kolun profildeki ilk `0` bölümleri kullanılır.
- **Ölçütler:** sonuç yaşı = kuyrukta bekleme + işlenme süresi (ortanca, %95, 1 sn'den geç pencere payı); başarısız
  Cloud isteği; yol payları ve yol değişimi sayısı; olaydan geçişe kadar süre; kayıt başına çoğunluk oyuyla doğruluk.
- **"Kazanır" tanımı:** Adaptive bir senaryoda, sonuç yaşının %95'inde ve doğrulukta Edge'e de Cloud'a da karşı anlamlı
  biçimde geride değilse (farkın %95 güven aralığı sıfırı içeriyor ya da Adaptive lehine). Yaş için döngü bloklu
  bootstrap, doğruluk için kayıt eşli bootstrap (4000 çekim, tohum 1). Tanımlar `analyze_scenarios.py` başında.
- Eşiklere ve kural sırasına dokunulmadı. Histerezis yalnızca önerilecek, uygulanmayacak.

### Hazırlık

- **Uygulama:** ayar dosyasına isteğe bağlı `async_probing` alanı eklendi (yoksa davranış eskisiyle aynı: açık).
  Kapalıyken RTT ölçümü karar anında, çıkarım iş parçacığında yapılır. Kurallar, eşikler, Mel, model ve log sütunları
  değişmedi. Emülatörde uygulama denetimleri 57/57 (önceki 44 + 13 yeni):
  `olcum_loglari/2026-12-20_uygulama_denetimi/uygulama_denetimleri_emulator.txt`. Telefona `adb install -r` ile kuruldu;
  loglar ve ayar dosyası yerinde kaldı.
- **Ölçüm betiği:** `run_measurement.py --net-profile ... --net-cycles 3 [--async-probing on|off]`. Profil ilk kaydın
  çalmaya başladığı anda başlar; bölümler `olaylar.csv`'ye `net_segment` olarak yazılır.
- **Kesinti düzeneği bilgisayardan sınandı:** 10 sn gecikmede 2 sn zaman aşımlı iki ping de zaman aşımına uğradı;
  `/netem` kesinti sırasında 16 ms'de yanıt verdi; gecikme kalkınca ping 14–16 ms'ye döndü.

### Ön deneme (Fold 9, raporlanmaz)

İki kısa Adaptive kaydı (`olcum_loglari/2026-12-20_adaptive_on_deneme/`), tek döngü, kötüleşen ağ ile kesinti aynı
profilde. Amaç düzeneği sınamaktı; sayılar sonuç değildir.

- Profilin 9 bölümü de planlanan anda uygulandı; pencere kaybı yok, ekran açık kaldı.
- Kesintide iki kayıtta da tek bir Cloud isteği 5 sn bekleyip cihaza düştü; sonra Adaptive "RTT ölçülemiyor" nedeniyle
  Edge'de kaldı, kesinti bitince 2,5 sn (açık) ve 4,0 sn (kapalı) sonra Cloud'a döndü.
- Eşik bölgesinde telefonun ölçtüğü RTT 120–212 ms, ortanca 167–171 ms (çoğunlukla eşiğin üstünde); pencerelerin
  %10–15'i Cloud'a gitti. Profil onaylandığı haliyle bırakıldı.
- `async_probing` kapalıyken karar süresi ping kadar uzadı (kötü ağda 433 ms'ye, kesintide 2 sn'ye kadar).

Ön denemeden sonra profilde, ölçütlerde ve tanımlarda değişiklik yapılmadı.

### İlk oturum: kötüleşen ağ (4 kayıt, 13.24–14.01)

`olcum_loglari/2026-12-20_adaptive_senaryolar/`

| Kayıt | Kol | Pencere | Kayıp | Profil | Ekran sorunu | Başarısız istek | Sıcaklık (°C) |
|---|---|---|---|---|---|---|---|
| `edge_1797762276014` | Edge (olaysız) | 1900 | 0 | – | 0 | 0 | 32 → 33 |
| `cloud_1797762835472` | Cloud | 1902 | 0 | 3/3 döngü | 0 | 0 | 32 → 33 |
| `adaptive_1797763388832` | Adaptive | 1928 | 0 | 3/3 döngü | 0 | 0 | 33 → 34 |
| `adaptive_1797763956823` | Adaptive, ASYNC kapalı | 1903 | 0 | 3/3 döngü | 0 | 0 | 33 → 34 |

#### Kötüleşen ağ (profilin tamamı, 7,5 dk)

| Kol | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç pencere (> 1 sn) | Cloud payı | Yol değişimi | Doğruluk (100 kayıt, %95 GA) |
|---|---|---|---|---|---|
| Edge | 35 / 46 / 68 | %0 | %0 | 0 | %40 [31–50] |
| Cloud | 218 / 9324 / 12592 | %28,8 | %100 | 0 | %55 [45–64] |
| Adaptive | 53 / 210 / 615 | %0 | %56 | 22 | %50 [40–60] |
| Adaptive, ASYNC kapalı | 54 / 412 / 739 | %0 | %56 | 30 | %51 [41–61] |

| Adaptive ile | Sonuç yaşı %95 farkı (ms, %95 GA) | Doğruluk farkı (puan, %95 GA) |
|---|---|---|
| Edge | +164 (132 … 201): geride | +10 (3 … 18): önde |
| Cloud | −9114 (−10021 … −8249): önde | −5 (−12 … 2): ayırt edilemiyor |
| Adaptive, ASYNC kapalı | −202 (−238 … −150): önde | −1 (−7 … 6): ayırt edilemiyor |

- **Tanıma göre karar:** Adaptive bu senaryoda kazanmıyor; sonuç yaşının %95'inde Edge'in gerisinde (210 ms'ye karşı
  46 ms). Doğrulukta Edge'in önünde, Cloud'dan ayırt edilemiyor; sonuç yaşında Cloud'un çok önünde.
- **Cloud neden çöküyor:** 300 ms'lik bölümde pencere başına işlem 415 ms sürüyor, pencere adımı 250 ms; kuyruk 30 sn'de
  12,6 sn'ye çıkıyor. O bölümdeki pencerelerin %100'ü, 200 ms'lik bölümdekilerin %41'i, toparlanma bölümündekilerin
  %63'ü 1 sn'den geç. Cloud'un %55 doğruluğu bu geç sonuçları da sayıyor: doğruluk, pencerenin sesine göre hesaplanır,
  sonucun ne zaman çıktığına bakmaz.
- **Adaptive ne yapıyor:** 0–100 ms'lik bölümlerde %100 Cloud; eşik bölgesinde %28 Cloud; 200 ms'de %6; 300 ms'de %0.
  Hiçbir pencere 1 sn'den geç değil. Cloud → Edge geçişi bölüm başından ortanca 1,6–1,8 sn (en çok 3,5 sn), Edge → Cloud
  dönüşü ortanca 0,4 sn (en çok 2,4 sn) sonra.
- **Eşik bölgesinde gidip gelme:** `125+40` bölümünde (toplam 90 sn, RTT ortanca 161 ms, 88–198 ms) 17 yol değişimi =
  dakikada 11. O bölümde sonuç yaşının %95'i 266 ms (Cloud aynı bölümde 429 ms, Edge 46 ms); geç pencere yok.
  ASYNC kapalıyken 24 değişim (dakikada 16).

#### `async_probing` açık ve kapalı (kötüleşen ağ kaydı, bölüm bölüm)

| Bölüm | Karar süresi %95 / en çok (ms), açık | kapalı | Sonuç yaşı %95 (ms), açık | kapalı |
|---|---|---|---|---|
| iyi (0) | 0,1 / 0,2 | 10 / 19 | 74 | 111 |
| 50 | 0,1 / 0,1 | 70 / 88 | 149 | 237 |
| 100 | 0,1 / 0,1 | 117 / 165 | 187 | 334 |
| 125+40 | 0,1 / 0,3 | 172 / 226 | 266 | 567 |
| 200 | 0,1 / 0,1 | 224 / 325 | 416 | 268 |
| 300 | 0,1 / 0,1 | 355 / 497 | 44 | 398 |
| toparlanma (0) | 0,1 / 0,1 | 10 / 39 | 76 | 113 |

Kapalıyken ping karar anında, çıkarım iş parçacığında atılıyor: 2 saniyede bir pencere, RTT kadar bekliyor. Ortanca
değişmiyor (53 ve 54 ms), kuyruk uzuyor: profilin tamamında sonuç yaşının %95'i 210 ms'den 412 ms'ye çıkıyor
(fark 202 ms, GA 150–238). En belirgin fark 300 ms'lik bölümde: açıkken Edge'de 44 ms, kapalıyken yine Edge'de ama
398 ms. `200` bölümünde açık kol daha yüksek (416 ms): üç döngünün ikisinde bölümün ilk 1,4 sn'sinde, önceki RTT
ölçümüyle 9 pencere daha Cloud'a gitti (sonuç yaşı 615 ms'ye kadar); sonrasında Edge'de %95 43–57 ms.

#### İyi ağ (her kolun profildeki ilk `0` bölümleri, 3 × 30 sn; Edge: olaysız kaydın tamamı)

| Kol | Sonuç yaşı ortanca / %95 (ms) | Geç | Cloud payı |
|---|---|---|---|
| Edge | 35 / 46 | %0 | %0 |
| Cloud | 55 / 70 | %0 | %100 |
| Adaptive | 57 / 74 | %0 | %100 |
| Adaptive, ASYNC kapalı | 54 / 111 | %0 | %100 |

Adaptive iyi ağda Cloud ile aynı davranıyor (fark 4 ms, GA −3 … 19) ve sonuç yaşının %95'inde Edge'in 29 ms gerisinde
(GA 24 … 41). Tanıma göre burada da kazanmıyor; doğruluk bu senaryoda ayrı ölçülmedi (30 sn'lik bölümlere 6–7 kayıt
düşüyor), karar yalnızca sonuç yaşına dayanıyor.

### Bilinen sorunlar ve sınırlar (ilk oturum)

- **Cloud kaydında ilk bölüm 5,1 sn geç yazıldı:** ölçüm betiği Cloud modunda ham sesin saklandığını denetlerken 8 sn
  bekliyor, bu da profilin ilk `net_segment` satırını geciktiriyor. Gecikme o ana kadar da 0'dı ve sonraki bölümler
  planlanan anlarında; ağın gerçek durumu plandakiyle aynı. `analyze_scenarios.py` ilk bölümün başını planlanan süresine
  göre geri alıyor ve kayıt tablosuna yazıyor. Kesinti senaryosunun Cloud kaydında da aynısı olacak.
- **Analiz betiğinde ilk çalıştırmadan sonra iki düzeltme:** (1) yukarıdaki ilk bölüm düzeltmesi; (2) yol değişimi
  bölümlere yanlış dağıtılıyordu (aynı bölümün döngüleri uç uca eklenip sayılıyordu); artık değişim, olduğu pencerenin
  bölümüne yazılıyor. Senaryo toplamı (22 ve 30) değişmedi. Ölçütlerin ve "kazanır" tanımının kendisi değişmedi.
- Hücre başına tek kayıt; tekrar, kayıt içindeki 3 döngü. Güven aralıkları günler arası oynamayı kapsamaz.
- Gecikme sunucuda yanıta ekleniyor; paket kaybı ve bant genişliği kısıtı yok.
- Edge kolu ayrı bir kayıttan (aynı sesler, 10 dakika önce); doğruluk farkı kayıt eşli hesaplandı.
- Doğruluk kaba (100 kayıt, ±10 puan) ve 350 Hz altı kayıptan etkileniyor (7.1 teşhisi).
- Eşik bölgesinde RTT ortancası 161 ms; eşiğin tam üstüne ortalanmış bir bölge daha çok gidip gelme gösterebilir.

### Yeniden üretme (ara sonuç)

```
python analyze_scenarios.py olcum_loglari/2026-12-20_adaptive_senaryolar/edge_1797762276014 olcum_loglari/2026-12-20_adaptive_senaryolar/cloud_1797762835472 olcum_loglari/2026-12-20_adaptive_senaryolar/adaptive_1797763388832 olcum_loglari/2026-12-20_adaptive_senaryolar/adaptive_1797763956823 --out analiz_ciktilari/adaptive_senaryolar/2026-12-20_ara
```

Çıktılar: `kayitlar.csv`, `bolumler.csv`, `senaryolar.csv`, `karsilastirma.csv`, `gecisler.csv`, `dogruluk.csv`,
`ozet.md`, `ozet.json`, `fig_kotulesen_ag.png/pdf`.

### İkinci oturum: sunucu kesintisi ve CPU yükü (21 Aralık, 4 kayıt, 18.44–19.22)

`olcum_loglari/2026-12-21_adaptive_senaryolar/`. Düzen aynı; sunucu yeniden başlatıldı (aynı modeller, `--dump-dir`),
Windows sesi %70 ve çıkış aygıtı kayıttan önce doğrulandı, pil %75 (ilk oturumda %67–69).

| Kayıt | Kol | Pencere | Beklenen | Profil / yük | Ekran sorunu | Başarısız istek | Sıcaklık (°C) |
|---|---|---|---|---|---|---|---|
| `cloud_1797867872840` | Cloud, kesinti | 1769 | 1905 | 3/3 döngü | 0 | 18 | 25 → 29 |
| `adaptive_1797868488008` | Adaptive, kesinti | 1899 | 1899 | 3/3 döngü | 0 | 3 | 29 → 31 |
| `adaptive_1797869055924` | Adaptive, ASYNC kapalı, kesinti | 1907 | 1907 | 3/3 döngü | 0 | 1 | 31 → 32 |
| `adaptive_1797869625854` | Adaptive, CPU yükü | 1899 | 1899 | 27/27 basamak | 0 | 0 | 32 → 35 |

Dört kayıtta da tek oturum, çalma tam, ekran açık, ayar dosyası kayıttan sonra özgün halinde.

#### Sunucu kesintisi (profilin tamamı, 7,5 dk; 3 × 30 sn kesinti)

| Kol | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç pencere (> 1 sn) | İşlenmeyen ses (sn) | Başarısız istek | Cloud payı | Doğruluk (100 kayıt, %95 GA) |
|---|---|---|---|---|---|---|
| Edge (olaysız kayıt, 20 Aralık) | 35 / 46 / 68 | %0 | 0 | 0 | %0 | %40 [31–50] |
| Cloud | 58 / 24914 / 29150 | %19,6 | 33,8 | 18 | %99 | %45 [36–55] |
| Adaptive | 56 / 121 / 5064 | %3,5 | 0 | 3 | %79 | %50 [40–60] |
| Adaptive, ASYNC kapalı | 60 / 1608 / 6863 | %8,3 | 0 | 1 | %79 | %52 [42–62] |

| Adaptive ile | Sonuç yaşı %95 farkı (ms, %95 GA) | Doğruluk farkı (puan, %95 GA) |
|---|---|---|
| Edge | +76 (54 … 195): geride | +10 (2 … 19): önde |
| Cloud | −24793 (−25364 … −23254): önde | +5 (−2 … 12): ayırt edilemiyor |
| Adaptive, ASYNC kapalı | −1487 (−1721 … −1125): önde | −2 (−6 … 2): ayırt edilemiyor |

- **Tanıma göre karar:** Adaptive kazanmıyor; sonuç yaşının %95'inde Edge'in gerisinde (121 ms'ye karşı 46 ms).
  Doğrulukta Edge'in önünde, Cloud'dan ayırt edilemiyor; sonuç yaşında Cloud'un çok önünde.
- **Cloud kesintide ne yapıyor:** her istek 5 sn bekleyip cihaza düşüyor (kesinti başına 6 istek, 30 sn bekleme).
  Bekleyen pencereler 64 pencerelik arabelleği dolduruyor, mikrofon okunmuyor: kesinti başına 10–12 sn, toplam 34 sn
  ses hiç pencereye dönüşmüyor (1905 yerine 1769 pencere). İşlenen pencerelerin sonucu 29 sn'ye kadar geç; kesinti
  bittikten sonra 7–11 sn daha geç pencere var. Uygulama kapanmadı, hata göstermedi.
- **Adaptive kesintide ne yapıyor:** kesinti başına tek istek 5 sn bekleyip cihaza düşüyor (son RTT ölçümü 6 sn
  geçerli sayıldığı için ilk istek yine Cloud'a gidiyor); o sırada biriken yaklaşık 17 pencere Edge'de 34 ms'lik
  işlemeyle eritiliyor. Sonra "RTT ölçülemiyor" nedeniyle Edge'de kalıyor (kesintideki pencerelerin %0'ı Cloud),
  kesinti bitince ortanca 3,3 sn (en çok 3,8 sn) sonra Cloud'a dönüyor. Ses kaybı yok. Kesinti sırasındaki
  pencerelerin %15–20'si 1 sn'den geç; hepsi o ilk 5 sn'lik beklemeden.
- **`async_probing` kapalıyken:** ping karar anında atıldığı için kesinti çoğunlukla istek gönderilmeden fark ediliyor
  (3 kesintide 1 başarısız istek), ama kesinti boyunca 2 sn'de bir karar 2 sn bekliyor (ping zaman aşımı; karar
  süresi en çok 2009 ms). Kesinti sırasındaki pencerelerin %36–47'si 1 sn'den geç, sonuç yaşı ortancası 630 ms.
  Profilin tamamında sonuç yaşının %95'i 121 ms yerine 1608 ms.

Şekil: `analiz_ciktilari/adaptive_senaryolar/2026-12-21/fig_kesinti.png`.

#### CPU yükü (7.2'nin yük programı, 7,4 dk; Edge ve Cloud 20 Aralık 7.2 kayıtlarından)

| Kol | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç pencere | Cloud payı | Doğruluk (100 kayıt, %95 GA) |
|---|---|---|---|---|
| Edge (`2026-12-20_cpu_esigi/edge_1797757610961`) | 54 / 329 / 1246 | %0,7 | %0 | %44 [35–54] |
| Cloud + ham ses (`2026-12-20_cpu_esigi/cloud_1797758243085`) | 61 / 128 / 833 | %0 | %100 | %49 [39–59] |
| Adaptive | 58 / 134 / 564 | %0 | %100 | %50 [40–60] |

| Adaptive ile | Sonuç yaşı %95 farkı (ms, %95 GA) | Doğruluk farkı (puan, %95 GA) |
|---|---|---|
| Edge | −195 (−277 … −130): önde | +6 (−3 … 14): ayırt edilemiyor |
| Cloud | +6 (−30 … 47): ayırt edilemiyor | +1 (−7 … 9): ayırt edilemiyor |

Adaptive'in yük düzeyine göre gecikmesi (ortanca, ms; iş parçacığı 0, 1, 2, 4, 6, 8, 12, 16, 32): 52, 54, 53, 52,
58, 61, 66, 70, 81. Baskı ortancası 32 iş parçacığında %78, en çok %91.

- **Tanıma göre karar:** Adaptive kazanıyor; Edge'in önünde, Cloud'dan ayırt edilemiyor.
- **Bunun nedeni CPU kuralı değil:** Adaptive bütün pencereleri Cloud'a yolladı, çünkü ağ iyiyken varsayılan yol zaten
  Cloud. `cpu_high` nedeni yalnızca 81 pencerede (1529'un %5'i) yazıldı ve o pencereler kural olmasa da Cloud'a
  gidecekti. Bu senaryo CPU kuralının yol seçimini değiştirdiği bir durumu sınamıyor; öyle bir durum ancak başka bir
  kural Edge'i seçerken (ör. RTT > 150 ms) ortaya çıkar ve orada RTT kuralı sırada önce geldiği için yine devreye
  girmez.

### Senaryo kararları (son analiz, `analiz_ciktilari/adaptive_senaryolar/2026-12-21/`)

| Senaryo | Sonuç yaşı %95 (ms): Edge / Cloud / Adaptive | Doğruluk: Edge / Cloud / Adaptive | Adaptive – Edge, yaş (ms) | Adaptive – Cloud, yaş (ms) | Karar |
|---|---|---|---|---|---|
| İyi ağ | 46 / 73 / 87 | ölçülmedi | +42 (28 … 59) | +15 (−9 … 33) | kazanmıyor (Edge'in gerisinde) |
| Kötüleşen ağ | 46 / 9324 / 210 | %40 / %55 / %50 | +164 (132 … 202) | −9114 (−10019 … −8259) | kazanmıyor (Edge'in gerisinde) |
| Sunucu kesintisi | 46 / 24914 / 121 | %40 / %45 / %50 | +76 (54 … 195) | −24793 (−25364 … −23254) | kazanmıyor (Edge'in gerisinde) |
| CPU yükü | 329 / 128 / 134 | %44 / %49 / %50 | −195 (−277 … −130) | +6 (−30 … 47) | kazanıyor |

- İyi ağ bu analizde iki oturumun kayıtlarından: her kolun profildeki ilk `0` bölümleri (kötüleşen ağda 3 × 30 sn,
  kesintide 3 × 45 sn). Ara sonuçta yalnızca ilk oturum vardı (fark +29 ms); sonuç aynı yönde.
- Kötüleşen ağın güven aralıkları ara sonuçtakinden 1–10 ms farklı: aynı veri, bootstrap çekimlerinin sırası farklı.
- **Tanımın sonucu:** Edge yüksüz telefonda her zaman en hızlı kol (35 ms), bu yüzden tanım "iki ölçütte de geride
  olmama" istediği sürece Adaptive ağ senaryolarında kazanamaz. Geride kaldığı fark 42–164 ms ve 1 sn sınırının çok
  altında (geç pencere payı %0, kesintide %3,5).
- **Ölçümün desteklediği ifade:** Adaptive hiçbir senaryoda en kötü kol değil ve hiçbir ölçütte Cloud'un gerisinde
  değil. Cloud'un kullanılamaz hale geldiği iki senaryoda (kötüleşen ağ: sonuçların %29'u geç; kesinti: %20'si geç ve
  34 sn ses kayıp) sonuç yaşını Edge düzeyine yakın tutuyor; ağ iyiyken Cloud'un doğruluğunu veriyor (Edge'e göre
  +10 puan). "Her koşulda en iyi" ifadesini ölçüm desteklemiyor.
- **`async_probing`:** açık hali üç ağ senaryosunda da kapalı halinden önde (sonuç yaşı %95: iyi ağda 87'ye karşı
  116 ms, kötüleşen ağda 210'a karşı 412 ms, kesintide 121'e karşı 1608 ms); doğruluk farkı yok. Kapalı halin tek
  üstünlüğü kesintide başarısız istek sayısı (1'e karşı 3).

### Histerezis: öneri (uygulanmadı)

- **Gözlem:** eşik bölgesinde (`125+40`, RTT 88–198 ms) Adaptive dakikada 11 kez yol değiştirdi (ASYNC kapalıyken 16).
- **Ölçülen zarar yok:** o bölümde geç pencere %0, sonuç yaşının %95'i 266 ms. Yol değişiminin doğruluğa etkisi bu
  kayıtlardan ayrılamıyor (iki yol farklı model kullanıyor); enerji etkisi ölçülmedi.
- **Benzetim (aynı kayıtların RTT dizisi, `histerezis_benzetimi.csv`):** "RTT > 150 ms ise Edge, RTT < alt eşik ise
  Cloud, arada önceki yol" kuralıyla yol değişimi sayısı:

  | Alt eşik (ms) | Adaptive | Adaptive, ASYNC kapalı | Edge payı (Adaptive) |
  |---|---|---|---|
  | 150 (bugünkü kural) | 22 | 30 | %44 |
  | 140 | 8 | 14 | %47 |
  | 130 | 6 | 8 | %48 |
  | 120 | 6 | 8 | %48 |

  6, profilin zorunlu kıldığı en az sayı (3 döngü × 2 geçiş). 20 ms'lik bir bant gidip gelmeyi bu profilde bitiriyor.
- **Değerlendirme:** sonuç yaşı açısından histerezis gerekli görünmüyor. İstenirse aday 130–150 ms bandı; ama bu bir
  kural değişikliği, benzetim bandın seçildiği verinin kendisinde yapıldı ve oynama yapay (0–40 ms düzgün dağılım).
  Uygulanacaksa ayrı bir kayıtla doğrulanmalı. Karar Berkay'da; kod ve eşikler değişmedi.

### Bilinen sorunlar ve sınırlar (ikinci oturum ve bütün)

- **İki oturum arasında ses düzeyi farkı:** çalma sırasında pencere RMS'inin ortancası 20 Aralık kayıtlarında
  0,0018–0,0020, 21 Aralık kayıtlarında 0,0015 (yaklaşık 2 dB düşük); sessiz sayılan pencere payı %16–17'den %17–18'e
  çıktı. Windows sesi iki gün de %70 (−5,3 dB) ve çıkış aygıtı aynı; neden bilinmiyor (telefonun ya da laptopun yeri
  bir gün arayla biraz değişmiş olabilir, konum kayıttan önce görülerek doğrulanmadı). Gecikme ölçülerini etkilemez.
  Doğrulukta görünür bir düşüş yok (Adaptive üç senaryoda %50–52), ama günler arası doğruluk karşılaştırmaları
  (kesinti ve CPU senaryolarında Adaptive 21 Aralık, Edge 20 Aralık) bu farkı taşıyor.
- **CPU senaryosunda Edge ve Cloud 20 Aralık'tan, Adaptive 21 Aralık'tan:** 7.2'de günler arası oynama ağır yükte
  40 ms'ye kadar çıkmıştı; Adaptive – Cloud farkı (6 ms) bunun içinde.
- **Edge kolu üç ağ senaryosunda da 20 Aralık'ın tek olaysız kaydı.**
- **İşlenmeyen ses ölçüsü kesinti kaydı görüldükten sonra eklendi** (Cloud kaydında 136 pencere eksikti). Karar
  ölçütü değil; "kazanır" tanımı ve ölçütler değişmedi. Bu ses istatistiklere girmediği ve mikrofon okunmadığı
  sürece `queue_ms` beklemeyi eksik saydığı için Cloud'un kesintideki sonuç yaşı olduğundan iyi görünüyor.
- **Cloud kesinti kaydında ilk bölüm 5,1 sn geç yazıldı** (ilk oturumdaki nedenle); analiz aynı düzeltmeyi yapıyor.
- **Yalnızca "yanıt vermeyen sunucu" kesintisi ölçüldü;** hemen hata veren tür (kapalı port, ağ yok) ölçülmedi.
- **Kesintide Adaptive'in başarısız isteği 5 sn'lik istek zaman aşımından geliyor;** zaman aşımı ve RTT'nin 6 sn'lik
  geçerlilik süresi değiştirilmedi, etkileri ayrıca ölçülmedi.
- Hücre başına tek kayıt; tekrar, kayıt içindeki 3 döngü. Güven aralıkları günler arası oynamayı kapsamaz.
- Doğruluk kaba (100 kayıt, ±10 puan) ve 350 Hz altı kayıptan etkileniyor (7.1 teşhisi).
- Pil: laptop USB'sinde telefon dolmuyor; ikinci oturumdan önce duvar şarjıyla %75'e getirildi (Adaptive'in %25
  kuralı hiçbir kayıtta devreye girmedi: `adaptive_reason` yalnızca `default`, `rtt_high`, `rtt_unavailable`, `cpu_high`).

### Yeniden üretme (son)

```
python analyze_scenarios.py olcum_loglari/2026-12-20_adaptive_senaryolar/edge_1797762276014 olcum_loglari/2026-12-20_adaptive_senaryolar/cloud_1797762835472 olcum_loglari/2026-12-20_adaptive_senaryolar/adaptive_1797763388832 olcum_loglari/2026-12-20_adaptive_senaryolar/adaptive_1797763956823 olcum_loglari/2026-12-21_adaptive_senaryolar/cloud_1797867872840 olcum_loglari/2026-12-21_adaptive_senaryolar/adaptive_1797868488008 olcum_loglari/2026-12-21_adaptive_senaryolar/adaptive_1797869055924 olcum_loglari/2026-12-21_adaptive_senaryolar/adaptive_1797869625854 olcum_loglari/2026-12-20_cpu_esigi/edge_1797757610961 olcum_loglari/2026-12-20_cpu_esigi/cloud_1797758243085 --out analiz_ciktilari/adaptive_senaryolar/2026-12-21
```

Çıktılar: ara sonuçtakilere ek olarak `kesintiler.csv`, `histerezis_benzetimi.csv`, `fig_kesinti.png/pdf`.
`kayitlar.csv` pil düzeyini, çalma sırasındaki RMS'i ve işlenmeyen sesi de içerir.

## 7.4 İkinci cihaz ve mobil veri (21 Aralık 2026)

İkinci cihaz bir tablet: Samsung Galaxy Tab S6 Lite (SM-P610, Android 13, Exynos 9611, 8 çekirdek, yalnız Wi-Fi). İlk
cihaz Redmi 13C (Android 15, Helio G85). Üretici ve işlemci ailesi farklı. Makalede "ikinci cihaz (tablet)" olarak
geçmeli; telefon değil.

**Kısa sonuç:** Gecikme davranışı iki cihazda aynı biçimde: yüksüzken Edge her ağ gecikmesinde Cloud'dan hızlı, Cloud
250 ms'lik pencere adımına aynı gidiş-dönüş süresinde (yaklaşık 217 ms) yetişemez oluyor, yük altında ham ses yolu Edge'i
geçiyor ve %80 baskı eşiği iki cihazda da bu geçişten çok sonra aşılıyor. Fark: tablette Edge yükten daha sert ve daha
erken etkileniyor, Cloud + ham ses ise hiç etkilenmiyor. Alçak frekans kaybı tablette de var; önceden yazılan kurala göre
Redmi'ye özgü değil. Gerçek mobil veride (tünel üzerinden) RTT ortancası 185 ms çıktı: Adaptive hep cihazda çalıştı,
Cloud gerçek zamana yetişemedi (ayrıntı "Mobil veri" başlığında).

### Plan (ölçümden önce sabitlendi, Berkay onayladı)

- Düzen 7.1 ile aynı: laptop hoparlörü, Windows %70, aynı 100 Fold 10 kaydı (tohum 1), cihaz laptopun sol yanında 2 cm.
- İki cihazlı kalibrasyon; karar kuralı 19 Aralık'ta yazıldı (350 Hz altında ortalama fark ±3 dB içindeyse "aynı").
- Tablette Wi-Fi'de dört kayıt: gecikme basamaklı Edge ve Cloud (7.1 komutu), yük programlı Edge ve Cloud + ham ses
  (7.2 komutu). Öncesinde Fold 9 ile ön deneme (raporlanmaz).
- Redmi'de gerçek mobil veriyle Cloud ve Adaptive kaydı (tablette SIM yok).
- Raporlanacaklar: cihaz başına Edge gecikmesi, Cloud gecikmesi–RTT ilişkisi, kesişme, yük altında kesişme düzeyi,
  150 ms ve %80 eşiklerinin kesişmenin hangi yanında kaldığı; saha doğruluğu cihaz başına ayrı. Eşiklere dokunulmaz.
- Sınırlar: hücre başına tek kayıt; Cloud + Mel ve 7.3 senaryoları ikinci cihazda yinelenmez.

**Plandan sapmalar:**
- Tablette Adaptive kaydı planlanmadığı için `/ping` RTT'si ölçülmedi. İki cihazda aynı biçimde ölçülebilen büyüklük
  olarak isteğin kendi gidiş-dönüşü kullanıldı (`network_ms` − sunucunun işleme süresi). Bu, `/ping` RTT'sinden büyüktür
  (Redmi'de düzeye göre 1–48 ms; aşağıdaki tabloda yan yana).
- Kalibrasyonda sıra tablet, sonra Redmi oldu (Redmi o sırada bağlı değildi); iki kayıt arası 48 dakika.
- Redmi'nin gecikme ve yük sayıları bugün yeniden ölçülmedi: 7.1 (17 ve 19 Aralık) ve 7.2 (20 Aralık) kayıtlarıdır.
- Mobil veri kayıtlarında sunucuya doğrudan erişilemedi (CGNAT, mobil hatta IPv6 yok); Berkay'ın onayıyla geçici bir
  tünel kullanıldı. RTT tünelin payını içerir (aşağıda).

### Hazırlık

- Tablete Redmi'dekiyle aynı APK kuruldu (20 Aralık 12.51 derlemesi, sha256 `f3cfad18…`; sonrasında kaynak değişmedi).
  Ayar dosyası iki cihazda aynı (sha256 `277f5d3f…`); her kayıttan sonra özgün haline döndüğü denetlendi.
- `run_measurement.py`'ye `--server-url` eklendi (telefonun sunucu adresini yalnızca o kayıt için değiştirir; mobil veri
  kayıtları için). Hatalı adresi reddettiği sınandı; uçtan uca henüz çalışmadı.
- Yeni betik: `compare_devices.py` (iki cihazı aynı tanımlarla yan yana koyar; yükleme ve düzey tanımı
  `analyze_rtt_threshold.py`'den, yük tabloları `analyze_cpu_threshold.py` çıktısından). Redmi için 7.1 ve 7.2'de
  raporlanan sayıları aynen veriyor (Edge 32 / 39 ms, gecikmesiz Cloud 51 ms, doğruluk %44 / %57).
- Tablette "şarjdayken uyanık kal" zaten açıktı; kayıtlarda ekran olayı yok.

### Kayıtlar ve denetimler (21 Aralık, 20.51–21.42)

| Kayıt | Klasör (`olcum_loglari/`) | Pencere | Kayıp | Sunucu satırı | Cihaza düşen | En uzun kuyruk (ms) | Pil (%) | Sıcaklık (°C) |
|---|---|---|---|---|---|---|---|---|
| Kalibrasyon, tablet | `2026-12-21_telefon_karsilastirma/cloud_1797875506408` | 531 | 0 | 382 | 0 | 48 | 66 | 24,8 |
| Ön deneme (Fold 9) | `2026-12-21_tablet_on_deneme/cloud_1797875752963` | 1035 | 0 | 829 | 0 | 28 | 66 → 66 | 24,6 → 24,9 |
| Edge, gecikme basamakları | `2026-12-21_tablet_rtt_esigi/edge_1797876094530` | 1905 | 0 | – | – | 38 | 66 → 65 | 24,8 → 25,3 |
| Cloud, gecikme basamakları | `2026-12-21_tablet_rtt_esigi/cloud_1797876647824` | 1898 | 0 | 1607 | 0 | 6800 | 65 → 64 | 25,3 → 25,8 |
| Edge, yük programı | `2026-12-21_tablet_cpu_esigi/edge_1797877188337` | 1917 | 0 | – | – | 5502 | 64 → 62 | 25,8 → 26,3 |
| Cloud + ham ses, yük programı | `2026-12-21_tablet_cpu_esigi/cloud_1797877741065` | 1918 | 0 | 1608 | 0 | 634 | 62 → 60 | 26,2 → 27,1 |
| Kalibrasyon, Redmi | `2026-12-21_telefon_karsilastirma/cloud_1797878385715` | 550 | 0 | 355 | 0 | 70 | 44 | 33,0 |

Hepsinde tek oturum, çalma tam, ekran olayı 0, sessize alınan ya da ağsız satır 0, pencere dizininde boşluk 0. Gecikme
basamakları tam (9 düzey × 3 tekrar, sunucu loglarında dokuz değerin hepsi), yük programları tam (27 / 27 basamak geçerli;
geçişler planlanan andan en çok 162 ms sonra). Cloud isteklerinin hepsi sunucu loguyla eşleşti; ham ses saklandı. Yük
programlı Cloud kaydında mikrofon okumasında 570 ms'lik tek bir boşluk var (sınır 400 ms); başka kayıtta yok. Kuyruk hiçbir
kayıtta 16 sn'ye (mikrofonun okunmadığı sınır) yaklaşmadı. Tabletin sıcaklığı 2,5 °C arttı (Redmi 7.2'de 24 → 34 °C).

### Yüksüz gecikme ve ağ gecikmesi

| | Redmi 13C (17 ve 19 Aralık) | Galaxy Tab S6 Lite (21 Aralık) |
|---|---|---|
| Edge gecikmesi, ortanca / %95 (ms) | 32 / 39 (n = 1567) | 41 / 82 (n = 1613) |
| Edge: Mel / model, ortanca (ms) | 24 / 2 | 31 / 3 |
| Cloud + ham ses, gecikme eklenmeden, ortanca / %95 (ms) | 51 / 67 | 57 / 70 |
| İsteğin gidiş-dönüşü, gecikme eklenmeden (ms) | 19 | 23 |
| Edge − Cloud, gecikme eklenmeden (ms) | −19 | −16 |
| Uyum: Cloud gecikmesi = a + b × gidiş-dönüş | 32,7 + 0,999 × (sapma en çok 2,1 ms) | 35,1 + 0,997 × (sapma en çok 2,4 ms) |
| Edge ile Cloud'un kesiştiği gidiş-dönüş (ms) | −1: ölçülen aralığın dışında | 6: ölçülen aralığın dışında |
| Cloud'un 250 ms'ye yetişemediği gidiş-dönüş (ms) | 218 | 217 (uyumdan 215) |
| Cihaza düşen Cloud isteği | 0 / 1582 | 0 / 1607 |

Düzey başına (ortanca, ms):

| Düzey (ms) | Redmi: gidiş-dönüş | `/ping` RTT (7.1) | Cloud | %95 | kuyruk %95 | Tablet: gidiş-dönüş | Cloud | %95 | kuyruk %95 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 19 | 8 | 51 | 67 | 4 | 23 | 57 | 70 | 4 |
| 25 | 51 | 40 | 84 | 100 | 4 | 53 | 88 | 107 | 4 |
| 50 | 71 | 70 | 104 | 121 | 4 | 77 | 112 | 143 | 416 |
| 75 | 96 | 89 | 127 | 149 | 4 | 100 | 135 | 150 | 8 |
| 100 | 127 | 115 | 162 | 217 | 14 | 130 | 167 | 202 | 35 |
| 150 | 204 | 165 | 236 | 264 | 136 | 209 | 242 | 270 | 431 |
| 200 | 260 | 212 | 292 | 382 | 1042 | 262 | 296 | 316 | 1430 |
| 300 | 372 | 351 | 406 | 499 | 3748 | 361 | 396 | 420 | 3825 |
| 400 | 500 | 454 | 532 | 574 | 5664 | 507 | 541 | 651 | 6206 |

- **Kesişme yok, iki cihazda da.** Yüksüzken Edge her düzeyde Cloud'dan hızlı (gecikme eklenmeden 16–19 ms); Cloud'un
  gecikme üstünlüğü hiçbir ağ gecikmesinde yok. 7.1'in sonucu ikinci cihazda yinelendi.
- **Cloud gecikmesi ağ gecikmesiyle bire bir artıyor** (eğim 1,00); sabit kısım tablette 2,4 ms fazla. İki cihazın
  eğrileri her düzeyde 10 ms içinde.
- **150 ms eşiği:** Cloud'un pencere adımına yetişemediği nokta iki cihazda aynı (gidiş-dönüş 217–218 ms). Redmi'de bu
  nokta `/ping` RTT'si cinsinden 177 ms'ydi (7.1); tablette `/ping` ölçülmedi, ama iki cihazın gidiş-dönüş eğrileri
  örtüştüğü için eşik tablette de bu noktanın altında kalıyor olmalı (çıkarım; doğrudan ölçülmedi). 150 ms düzeyinde
  tablette Cloud ortancası 242 ms, kuyruk %95'i 0,43 sn; 200 ms düzeyinde kuyruk %95'i 1,4 sn (Redmi 0,14 ve 1,0 sn).
- **Tablette Edge'in üst kuyruğu daha geniş:** %95'i 82 ms (Redmi 39 ms); ortanca 9 ms fazla, farkın çoğu Mel çıkarımında.
- Tablette 50 ms düzeyinde kuyruk %95'i 416 ms: komşu düzeylerde 4–8 ms, yani o basamaklardan birinde kısa bir
  takılma oldu; ortancayı etkilemiyor, nedeni aranmadı.

### Yük altında

Tanımlar 7.2 ile aynı (her basamağın ilk 4 sn'si atılır; Edge − ham ses farkı için basamak bloklu bootstrap, 4000 örnek).
Ortanca gecikme (ms) ve Edge kaydında ölçülen baskı (%):

| İş parçacığı | Redmi: Edge | Cloud + ham ses | Edge − ham ses [%95 GA] | baskı | Tablet: Edge | Cloud + ham ses | Edge − ham ses [%95 GA] | baskı |
|---|---|---|---|---|---|---|---|---|
| 0 | 32 | 56 | −24 [−29 … −22] | 1 | 41 | 57 | −16 [−18 … −12] | 1 |
| 1 | 32 | 59 | −27 [−30 … −22] | 2 | 37 | 52 | −15 [−17 … −11] | 0 |
| 2 | 53 | 52 | 1 [−4 … 4] | 2 | 39 | 53 | −14 [−17 … −11] | 0 |
| 4 | 60 | 55 | 5 [0 … 9] | 6 | 140 | 54 | 86 [84 … 90] | 1 |
| 6 | 78 | 57 | 21 [14 … 25] | 14 | 111 | 56 | 55 [36 … 80] | 21 |
| 8 | 97 | 67 | 30 [15 … 42] | 43 | 78 | 49 | 30 [20 … 55] | 40 |
| 12 | 134 | 76 | 58 [45 … 72] | 57 | 109 | 48 | 61 [52 … 97] | 53 |
| 16 | 132 | 76 | 56 [40 … 84] | 62 | 136 | 52 | 84 [68 … 120] | 65 |
| 32 | 155 | 82 | 73 [45 … 92] | 83 | 286 | 49 | 237 [185 … 404] | 84 |

- **Ham ses yolu yük altında iki cihazda da Edge'i geçiyor.** Redmi'de açıkça hızlı olduğu ilk düzey 6 iş parçacığı,
  tablette 4. Tablette geçiş keskin: 2 iş parçacığında Edge 14 ms hızlı, 4'te 86 ms yavaş; arada belirsiz düzey yok.
- **%80 eşiği iki cihazda da geç kalıyor.** Baskı ortancası %80'i yalnızca 32 iş parçacığında geçiyor (Redmi %83,
  tablet %84). Ham sesin öne geçtiği ilk düzeyde baskı Redmi'de %14, tablette **%1**.
- **Tablette baskı ölçüsü ilk yavaşlamayı hiç görmüyor.** 4 iş parçacığında Edge 39 → 140 ms (Mel 30 → 110 ms, üç
  tekrarda 139–141 ms) olurken baskı %1 okuyor. Edge kaydında baskısı %0–10 okunan pencerelerin düzey ortancaları
  37–140 ms arasında. Olası neden (sınanmadı): tabletin işlemcisi 4 hızlı + 4 yavaş çekirdekli; dört meşgul iş parçacığı
  hızlı çekirdekleri tutunca Mel yavaş çekirdeklere düşüyor, işlemciden yoksun kalmadığı için baskı artmıyor. 7.2'de
  Redmi için yazılan sınırın ("daha yavaş çekirdeğe düşmeyi görmez") daha açık bir örneği.
- **Tablette Edge gecikmesi yükle tekdüze artmıyor:** 4'te 140, 6'da 111, 8'de 78, 12'de 109 ms. Tekrarlar kendi içinde
  tutarlı (aralıklar 139–141, 104–117, 75–98, 103–137), yani gürültü değil; zamanlayıcının iş parçacıklarını çekirdeklere
  dağıtma biçimiyle ilgili görünüyor, ayrıca incelenmedi.
- **Tablette Cloud + ham ses yükten etkilenmiyor:** bütün düzeylerde 48–57 ms (Redmi'de 52 → 82 ms). En ağır yükte Edge
  ile fark 237 ms (Redmi 73 ms).
- **En ağır yükte tablette Edge gerçek zamanın gerisine düşüyor:** 32 iş parçacığında kuyruk ortancası 2,5 sn, en çok
  5,5 sn (Redmi 0,29 ve 1,1 sn). Pencere kaybolmadı.

### Saha doğruluğu (cihazlar arasında karşılaştırılmaz)

Kayıt kararı 7.1'deki gibi (ham tahminlerde çoğunluk; kararsız kayıt yanlış). 100 kayıt; %95 Wilson aralığı.

| Cihaz | Kayıt grubu | Edge | Cloud + ham ses |
|---|---|---|---|
| Redmi 13C | gecikme (17 ve 19 Aralık) | %44 (35–54) | %57 (47–66) |
| Redmi 13C | yük (20 Aralık) | %44 (35–54) | %49 (39–59) |
| Galaxy Tab S6 Lite | gecikme (21 Aralık) | %40 (31–50) | %53 (43–62) |
| Galaxy Tab S6 Lite | yük (21 Aralık) | %42 (33–52) | %54 (44–63) |
| Aynı kayıtlar, hoparlörsüz (sayısal) | – | %77 (68–84) | %86 (78–91) |

İki cihazda da doğruluk hoparlörsüz sonucun 29–37 puan altında ve Cloud + ham ses Edge'den 5–13 puan yüksek. Cihazlar
arasındaki 3–5 puanlık farklar aralıkların içinde; mikrofon zincirleri ve düzeyleri farklı olduğu için cihaz farkı olarak
yorumlanmamalı.

### İki cihazlı kalibrasyon (alçak frekans kaybı)

Aynı kalibrasyon sinyali, aynı hoparlör ve ses düzeyi; önce tablet (20.51), sonra Redmi (21.39), ikisi de laptopun sol
yanında 2 cm, ekran yukarı. Çıktı: `analiz_ciktilari/telefon_karsilastirma/`.

**Önceden yazılan kurala göre karar: "aynı".** 350 Hz altında ortalama fark (Redmi − tablet) −1,4 dB (4 nokta, 224 Hz ve
üstü; −3,5 … +1,7 dB). Her cihazın kendi 500–4000 Hz ortalamasına göre 350 Hz altı: Redmi −28,8 dB, tablet −27,4 dB.
Yani kayıp Redmi'ye özgü değil: ya düzeneğe (hoparlör, oda, konum) ait ya da iki cihazda ortak.

| Bant (Hz) | 177–250 | 250–354 | 354–500 | 500–707 | 707–1000 | 1000–1414 | 1414–2000 | 2000–2828 | 2828–4000 | 4000–5657 | 5657–8000 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Redmi 13C | −38,5 | −23,0 | −15,8 | −12,6 | 2,3 | 5,9 | 3,2 | 3,9 | 0,9 | 3,0 | 3,4 |
| Galaxy Tab S6 Lite | −36,5 | −22,5 | −12,3 | −9,5 | −0,8 | 7,0 | 2,8 | 4,0 | 0,5 | 6,7 | 15,0 |
| Fark (Redmi − tablet) | −2,0 | −0,5 | −3,5 | −3,1 | +3,1 | −1,1 | +0,4 | −0,1 | +0,4 | −3,7 | −11,6 |

| | Redmi 13C | Galaxy Tab S6 Lite |
|---|---|---|
| 500–4000 Hz kazancı (dB) | −25,7 | −20,4 |
| Gecikme (ms) | 71,9 | 75,1 |
| Düzey doğrusallığı (dB/dB) | 0,81 | 0,81 |
| Ortam gürültüsü (dBFS) | −86,3 | −75,9 |
| Referans gürültü (dBFS) | −41,9; −40,9 | −33,1; −32,5 |
| İşlenmemiş ses kaynağını desteklediğini bildiriyor | hayır | hayır |

- **Kararın güvenilirliği sınırlı:** süpürme yinelemesi 350 Hz altında 3,4 dB oynuyor (kural yazılırken yaklaşık 1 dB
  varsayılmıştı), karşılaştırma yalnızca 4 noktaya dayanıyor ve 224 Hz'in altında iki cihazda da süpürme gürültünün
  altında. −1,4 dB'lik fark "aynı" sınırının (±3 dB) içinde, ama "belirsiz" bölgesine yinelemedeki oynamadan daha yakın.
  −6 dB'lik "Redmi daha zayıf" sınırından ise uzak.
- **Bu karşılaştırma kaybın hoparlörde mi iki mikrofonda mı olduğunu ayıramaz** (hazırlıkta yazılan sınır). Önceki
  bulguyla birlikte: Redmi aynı kaybı TV hoparlörüyle de vermişti; şimdi ikinci cihaz aynı kaybı laptop hoparlörüyle
  veriyor. İki hoparlör ve iki cihaz aynı sonucu verdiğine göre kayıp tek bir hoparlöre ya da tek bir cihaza bağlanamıyor.
  Karar değişmiyor: kayıp ölçüm düzeninin sınırı olarak raporlanır.
- **Düzeye bağlı sıkıştırma iki cihazda aynı** (0,81 dB/dB; −20 ve −16 dBFS basamaklarında kazanç ikisinde de yaklaşık
  4 ve 7 dB düşüyor). İki farklı cihazda aynı eğri, sıkıştırmanın çalma tarafında (laptop hoparlörü ve ses işlemesi)
  olduğunu destekliyor; TV kalibrasyonunda sıkıştırma görülmemişti (0,98 dB/dB).
- **Tablet daha yüksek düzeyde ama daha gürültülü kaydediyor:** kazanç 5 dB fazla, ortam gürültüsü 10 dB fazla.
- **Yüksek frekans farkı:** 5,7–8 kHz bandında tablet 11,6 dB fazla; cihazların mikrofon yanıtı burada ayrışıyor.
- Redmi'nin referans gürültüsü bugün −41 … −42 dBFS; 7.1'de −37 … −40 dBFS'ti. 7.3'te not edilen günden güne düzey
  kayması (yaklaşık 2 dB) sürüyor; nedeni bilinmiyor.

### Mobil veri (Redmi 13C, Turkcell LTE; sunucuya tünel üzerinden)

**Kısa sonuç:** Bu düzende mobil veriden sunucuya RTT ortancası 185 ms ve hiçbir yoklamada 150 ms'nin altına inmedi.
Adaptive bütün pencereleri cihazda işledi (sonuç yaşı Edge ile aynı, %95'i 48 ms); yalnız Cloud modu 250 ms'lik pencere
adımına yetişemedi ve sonuçları 13–20 sn geriden verdi. Başarısız istek ya da yoklama olmadı. RTT'nin kabaca 35 ms'si
tünelin payı (kestirim); gerisi mobil ağ. **Bu sayılar "mobil ağda RTT şudur" diye genellenemez:** tek operatör, tek yer,
tek akşam, ev hattındaki bir sunucuya tünelle erişim.

#### Sunucuya erişim: denenen yollar

- **IPv4 port yönlendirme olanaksız:** modemin WAN adresi 100.118.x (CGNAT; Berkay modem arayüzünden okudu).
- **Doğrudan IPv6 çalışmadı:** bilgisayarın genel IPv6 adresi var ve `ipv6_relay.py` (yeni; 8000 portunu IPv6'da dinleyip
  yerel sunucuya aktarır, `server.py` değişmedi; eki 0,08 ms) Wi-Fi üzerinden sınandı. Ama Turkcell hattının internet
  bağlantısı yalnızca IPv4 veriyor (APN protokolü IPv4/IPv6 olduğu halde); telefonda görülen genel IPv6 adresi sesli
  arama (IMS) ağına ait. Mobil veriden deneme "ağa ulaşılamıyor" hatası verdi. Aktarıcı 4 dakika çalıştı; yalnızca
  bilgisayar ve telefon (Wi-Fi'deyken) bağlandı (`ipv6_baglantilar.csv`).
- **Kullanılan yol: Cloudflare geçici tüneli** (`cloudflared` 2026.12.2, Berkay indirdi; imzası Cloudflare, Inc., geçerli;
  `tunnel --protocol http2 --url http://127.0.0.1:8000`, İstanbul noktası ist03). Berkay onayladı. Tünel 22.03–22.34
  arasında açıktı (ilk 1,5 dakika varsayılan QUIC protokolüyle), kayıtlardan sonra kapatıldı. Telefonun sunucu adresi `run_measurement.py --server-url` ile yalnızca
  kayıt süresince tünel adresine çevrildi; her kayıttan sonra özgün haline döndüğü denetlendi.

#### Tünelin payı (bilgisayardan ölçüm; `tunel_gecikmesi_*.csv`)

| Yol | `/ping` ortanca (ms) | Ham ses isteği ortanca (ms) |
|---|---|---|
| Yerel (127.0.0.1) | 0,2 | 21,5 |
| Tünel, bilgisayardan IPv4 ile, kayıtlardan önce (22.14) | 53,7 | 84,0 |
| Tünel, bilgisayardan IPv4 ile, kayıtlardan sonra (22.33) | 52,2 | 86,0 |
| Tünel, bilgisayardan IPv6 ile (22.14) | 156,5 | 181,3 |

Bilgisayardan Cloudflare'e ping 18–19 ms. Bilgisayardan IPv4 ile tünel üzerinden `/ping` 52–54 ms; fark, yaklaşık
**35 ms**, tünelin Cloudflare'den ev hattına dönüşüdür (kestirim; iki ayak ayrı ölçülemiyor). Telefondan tünel adresine
ICMP ping 74 ms (5 örnek). Telefon yalnızca IPv4 kullandığı için IPv6 satırı kayıtları etkilemez; ev hattının
Cloudflare'e IPv6 yolu yaklaşık 100 ms daha yavaş (ilk denemede tünel protokolüne bağladığım fark buymuş).

#### Kayıtlar ve denetimler (22.07–22.33; Wi-Fi kapalı, ağ türü bütün satırlarda MOBILE)

| Kayıt | Klasör (`olcum_loglari/`) | Pencere | Dizin boşluğu | Sunucu satırı | Başarısız istek | En uzun kuyruk (ms) | Pil (%) | Sıcaklık (°C) | Mobil veri (MB) |
|---|---|---|---|---|---|---|---|---|---|
| Ön deneme, Adaptive (Fold 9) | `2026-12-21_mobil_veri_on_deneme/adaptive_1797880051948` | 1037 | 0 | 0 | 0 | – | 43 → 43 | 31 → 32 | ≈ 0 |
| Cloud + ham ses | `2026-12-21_mobil_veri/cloud_1797880532711` | 1830 | 0 | 1495 | 0 | 19534 | 43 → 42 | 32 → 35 | 48 |
| Adaptive | `2026-12-21_mobil_veri/adaptive_1797881108649` | 1896 | 0 | 0 | 0 | 16 | 42 → 42 | 34 → 35 | ≈ 0 |

Hepsinde tek oturum, çalma tam, ekran olayı 0, sessize alınan ya da ağsız satır 0. Cloud kaydında 1495 isteğin hepsi
sunucu loguyla eşleşti ve ham ses saklandı. Ön denemede RTT ortancası 193 ms'ydi (118 örnek, 155–224 ms arası %95'i;
raporlanmaz) ve bütün pencereler cihazda işlendi; ana kayıtların düzeni buna göre değiştirilmedi.

#### Sonuç

Tanımlar 7.3 ile aynı (`analyze_scenarios.py`; sonuç yaşı = kuyruk + işlenme süresi, geç = 1 sn'den büyük). Edge kolu
ağ kullanmadığı için 20 Aralık'ın olaysız Edge kaydıdır (`2026-12-20_adaptive_senaryolar/edge_1797762276014`). Betik bu
kayıtları "iyi ağ" başlığı altında yazar; buradaki anlamı "ağ olayı eklenmemiş kayıt"tır.

| Kol | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | İşlenmeyen ses (sn) | Cloud payı | Başarısız istek | Doğruluk (kayıt) |
|---|---|---|---|---|---|---|---|---|
| Edge (20 Aralık, Wi-Fi) | 1532 | 33 / 44 | 35 / 46 / 68 | %0 | 0,2 | %0 | 0 | %40 [31–50] |
| Cloud + ham ses (mobil) | 1450 | 291 / 329 | 13474 / 17733 / 19810 | %100 | 8,7 | %100 | 0 | %56 [46–66] (98 kayıt) |
| Adaptive (mobil) | 1497 | 34 / 46 | 36 / 48 / 127 | %0 | 0,2 | %0 | 0 | %46 [37–56] |

| Karşılaştırma | Sonuç yaşı %95 farkı (ms) | %95 GA | Doğruluk farkı (puan) | %95 GA |
|---|---|---|---|---|
| Adaptive − Edge | 2 | 1 … 4 | 6 | −2 … 14 |
| Adaptive − Cloud | −17685 | −18870 … −13804 | −11 | −21 … −1 |

- **RTT (Adaptive kaydı, 217 yoklama):** ortanca 185 ms; %5–%95 arası 165–214 ms; en az 155, en çok 462 ms. Hiçbiri 150
  ms'nin altında değil, başarısız yoklama yok. Dağılım dar: oynaklık küçük, düzey yüksek.
- **Adaptive hep cihazda çalıştı:** 1541 pencerenin hepsinde gerekçe "RTT yüksek"; yol değişimi 0, sunucuya ses gitmedi,
  mobil veri harcanmadı. Sonuç yaşı Edge kaydıyla 2 ms içinde aynı. Kural tasarlandığı gibi davrandı: yavaş ağda
  Cloud'un düştüğü duruma düşmedi.
- **Cloud yetişemedi:** isteğin gidiş-dönüşü ortanca 259 ms (%25–%75: 250–270; %95'i 299 ms), yani 32 kB'lik ses
  yüklemesiyle yoklamadan yaklaşık 70 ms uzun. Bütün isteklerin gecikmesi 250 ms'nin üstünde; kuyruk ilk dakikada 5
  sn'ye, sonra 11–17 sn'ye çıktı ve kayıt boyunca orada kaldı. Kuyruk dolduğu için 8,7 sn'lik ses mikrofondan hiç
  okunmadı (iki kayıt doğruluk hesabına giremedi). İsteklerin hepsi başarılı: sorun kopma değil, sürekli gecikme.
- **7.1 ile tutarlı:** 7.1'de Cloud'un yetişemediği nokta gidiş-dönüş ≈ 218 ms'ydi; burada gidiş-dönüş 259 ms ve Cloud
  yetişemiyor. Yapay gecikmeyle bulunan sınır gerçek ağda da geçerli çıktı.
- **Önceden yazılan "kazanır" tanımıyla:** Adaptive kazanmıyor; Edge karşısında sonuç yaşında 2 ms geride (pratikte
  aynı), Cloud karşısında doğrulukta 11 puan geride. İkinci fark kolların değil modellerin farkı: Adaptive burada Edge
  yolunun aynısı, Cloud ise sunucu modeli. Aynı yolu kullanan Edge ve Adaptive kayıtları arasındaki 6 puan (40 ve 46),
  kayıttan kayda doğruluk oynamasının büyüklüğünü de gösteriyor.
- **150 ms eşiği:** bu ağda eşik Adaptive'i Cloud'dan tümüyle uzak tuttu. Eşik 185 ms'nin üstünde olsaydı Adaptive
  Cloud'a gider ve yetişemezdi; yani eşiğin bu ölçümde koruyucu olduğu söylenebilir. Eşiğe dokunulmadı.

#### Sınırlar (mobil veri)

- **RTT'nin içinde tünel var.** Kestirilen pay 35 ms; tünelsiz, veri merkezindeki bir sunucuda RTT daha düşük ve
  büyük olasılıkla eşiğe yakın (kabaca 150 ms) olurdu. O durumda Adaptive'in yol payları bu ölçümdekinden farklı
  çıkabilir; bu ölçüm onu söyleyemez.
- Telefondan Cloudflare'e ICMP ping 74 ms iken uygulamanın yoklaması 185–193 ms. Aradaki farkın nedeni ayrılmadı
  (HTTPS yoklamasının ek yükü, radyonun yoklamalar arasında uykuya geçmesi, tünel). Sürekli trafik olan Cloud
  kaydında gidiş-dönüş kısalmadı, uzadı; yani fark yalnızca radyo uykusu değil.
- Tek operatör (Turkcell), tek yer (ev, kapalı ortam), tek akşam (21 Aralık 22.07–22.33), kol başına tek kayıt.
  Hareket halinde, zayıf sinyalde ya da başka saatte ölçülmedi; sinyal gücü kaydedilmedi.
- Edge kolu başka günün kaydı (20 Aralık); ağ kullanmadığı için gecikmesi etkilenmez, doğruluğu günün düzeyine bağlı.
- Ses üçüncü bir şirketin (Cloudflare) sunucusundan geçti; tünel adresi kimlik doğrulamasız, yalnızca kayıtlar sırasında
  açık kaldı. Sunucunun erişim günlüğünde beklenen dört yol (`/predict_raw`, `/ping`, `/netem`, `/info`) dışında istek
  yok; bilgisayardan yapılan sınama istekleri `tunel_sinama` oturum adını taşıyor.
- Tablette mobil veri ölçülmedi (SIM yok).

### Bilinen sorunlar ve sınırlar

- Hücre başına tek kayıt, tek gün; 7.2'de görülen günler arası oynama (Edge'de ağır yükte 40 ms'ye kadar) tablet için
  ölçülmedi.
- Cihazlar farklı günlerde ölçüldü (Redmi 17–20 Aralık, tablet 21 Aralık); aynı ağ, aynı sunucu, aynı oda.
- Tablette `/ping` RTT'si yok; ağ ekseni isteğin gidiş-dönüşüdür. Adaptive modun kararları ve 7.3 senaryoları tablette
  ölçülmedi, Cloud + Mel de.
- Tabletin mikrofonunun gövdedeki yeri ayrıca belirlenmedi; tablet telefonun durduğu yere, uzun kenarı laptopa paralel
  kondu. Mikrofon–hoparlör uzaklığı Redmi'dekinden farklı olabilir; kazanç ve doğruluk farkları buna da bağlı olabilir.
- İki cihaz da işlenmemiş ses kaynağını desteklediğini bildirmiyor; uygulama o kaynağı istiyor, cihazın ne uyguladığı
  bilinmiyor.
- Tablet ölçüm boyunca serin kaldı (25–27 °C); Redmi 7.2'de 24–34 °C'ydi. Sıcaklığın etkisi ayrılmadı.
- Tablet bir telefon değil: daha büyük gövde, farklı soğutma. "İkinci telefon" denmemeli.

### Yeniden üretme

```
python analyze_cpu_threshold.py olcum_loglari/2026-12-21_tablet_cpu_esigi/edge_1797877188337 olcum_loglari/2026-12-21_tablet_cpu_esigi/cloud_1797877741065 --out analiz_ciktilari/tablet/cpu_esigi
python compare_devices.py --name "Redmi 13C" --edge olcum_loglari/2026-12-17_rtt_esigi/edge_1797533508787 --cloud olcum_loglari/2026-12-19_rtt_esigi/cloud_1797680905420 --cpu analiz_ciktilari/cpu_esigi/2026-12-20 --name "Galaxy Tab S6 Lite" --edge olcum_loglari/2026-12-21_tablet_rtt_esigi/edge_1797876094530 --cloud olcum_loglari/2026-12-21_tablet_rtt_esigi/cloud_1797876647824 --cpu analiz_ciktilari/tablet/cpu_esigi --ping-levels analiz_ciktilari/rtt_esigi/gecikme_duzeyleri.csv --out analiz_ciktilari/tablet/karsilastirma
python analyze_calibration.py olcum_loglari/2026-12-21_telefon_karsilastirma/cloud_1797878385715 --distance-cm 2
python analyze_calibration.py olcum_loglari/2026-12-21_telefon_karsilastirma/cloud_1797875506408 --distance-cm 2
python compare_calibrations.py olcum_loglari/2026-12-21_telefon_karsilastirma/cloud_1797878385715 olcum_loglari/2026-12-21_telefon_karsilastirma/cloud_1797875506408 --names "Redmi 13C" "Galaxy Tab S6 Lite"
python analyze_scenarios.py olcum_loglari/2026-12-20_adaptive_senaryolar/edge_1797762276014 olcum_loglari/2026-12-21_mobil_veri/cloud_1797880532711 olcum_loglari/2026-12-21_mobil_veri/adaptive_1797881108649 --out analiz_ciktilari/mobil_veri
```

Çıktılar: `analiz_ciktilari/tablet/karsilastirma/` (`ozet.md`, `rtt_duzeyleri.csv`, `kesisim.json`, `cpu_duzeyleri.csv`,
`saha_dogrulugu.csv`, `fig_cihazlar.png/pdf`), `analiz_ciktilari/tablet/cpu_esigi/`, `analiz_ciktilari/telefon_karsilastirma/`, `analiz_ciktilari/mobil_veri/`. Tünel ölçümleri ve
`cloudflared` günlükleri: `olcum_loglari/2026-12-21_mobil_veri/`.

## 7.5 Batarya tüketimi (22–23 Aralık 2026)

**Soru (hakem maddesi 5):** Edge, Cloud ve Adaptive modları telefonun pilini ne kadar tüketiyor, fark kayıttan kayda
oynamadan büyük mü?

**Kısa sonuç:** Edge en az tüketen mod: Cloud'dan ortalama %11,9 (191 mW), Adaptive'den %9,2 (143 mW) az. Önceden konan
kurala göre ikisi de "farklı" (üçer kaydın aralıkları örtüşmüyor), ama aralıkların arasındaki boşluk küçük: 14 ve 24 mW.
Cloud ile Adaptive ayırt edilemiyor; Adaptive bu ağda zaten hemen hep Cloud yolunu kullandı.

### Düzen

- Redmi 13C; mod başına 3 kayıt, 7.1 düzeni (laptop hoparlörü %70, aynı konum, Fold 10'un aynı 100 kaydı × 4 tekrar,
  30,7 dk çalma). Ev Wi-Fi'si, yapay gecikme ve yük yok. Cloud ve Adaptive ham ses yoluyla (CNN14).
- Şarjda değil, ekran açık, parlaklık 35'te sabit (otomatik parlaklık kapalı), Bluetooth ve pil tasarrufu kapalı.
  Loglar kablosuz `adb` ile çekildi. Uygulama kayıt sırasında ekranı açık tutuyor (`MainActivity.kt`, `keepScreenOn`).
- Sıra bloklar arasında döndürüldü: (Edge, Cloud, Adaptive), (Cloud, Adaptive, Edge), (Adaptive, Edge, Cloud).
- **Önceden konan analiz:** çalmanın ilk 30 dakikası; tüketim, telefonun saniyelik akım okumasının zaman üzerinden toplamı;
  güç = akım × gerilim. Karar kuralı: iki modun üçer kaydının güç aralıkları örtüşmüyorsa "farklı", örtüşüyorsa "ayırt
  edilemiyor". Üçer kayıtla anlamlılık sınaması yapılmadı.

### Modlar (ana sonuç, 9 kayıt)

| Mod | Ortalama akım (mA) [en az–en çok] | Ortalama güç (mW) [en az–en çok] | Std. sapma (mW) | 30 dk'da tüketim (mAh) | 30 dk'da enerji (mWh) | Cloud payı |
|---|---|---|---|---|---|---|
| Edge | 367 [351–380] | 1420 [1324–1473] | 83 | 184 | 710 | %0 |
| Cloud | 416 [396–433] | 1611 [1487–1675] | 107 | 208 | 805 | %100 |
| Adaptive | 404 [378–438] | 1563 [1497–1673] | 96 | 202 | 782 | %99,96 |

| Karşılaştırma | Güç farkı | Blok içi farklar (mW; blok 1, 2, 3) | Aralıklar örtüşüyor mu | Karar |
|---|---|---|---|---|
| Edge − Cloud | −191 mW (%−11,9) | −212, −198, −163 | hayır (1473 < 1487) | farklı |
| Edge − Adaptive | −143 mW (%−9,2) | −211, −23, −196 | hayır (1473 < 1497) | farklı |
| Cloud − Adaptive | +48 mW (%+3,1) | +1, +175, −33 | evet | ayırt edilemiyor |

### Kayıtlar

| Blok / sıra | Mod | Başlangıç | Akım (mA) | Güç (mW) | Tüketim (mAh) | Yük sayacı (mAh) | Pil (%) | Sıcaklık baş / en çok (°C) |
|---|---|---|---|---|---|---|---|---|
| 1 / 1 | Edge | 22 Aralık 20.51 | 371 | 1462 | 185 | 150 | 64 → 61 | 28 / 28 |
| 1 / 2 | Cloud | 21.28 | 433 | 1675 | 217 | 197 | 60 → 56 | 26 / 29 |
| 1 / 3 | Adaptive | 22.00 | 438 | 1673 | 219 | 251 | 56 → 51 | 28 / 29 |
| 2 / 1 | Cloud | 23 Aralık 09.41 | 417 | 1672 | 208 | 197 | 75 → 71 | 26 / 27 |
| 2 / 2 | Adaptive | 10.18 | 378 | 1497 | 189 | 198 | 71 → 67 | 26 / 28 |
| 2 / 3 | Edge | 11.34 | 380 | 1473 | 190 | 133 | 64 → 61 | 24 / 27 |
| 3 / 1 | Adaptive | 12.14 | 397 | 1520 | 198 | 199 | 60 → 56 | 25 / 27 |
| 3 / 2 | Edge | 14.16 | 351 | 1324 | 175 | 153 | 51 → 47 | 22 / 26 |
| 3 / 3 | Cloud | 14.54 | 396 | 1487 | 198 | 199 | 46 → 42 | 25 / 27 |
| ek kontrol | Cloud | 15.31 | 412 | 1537 | 206 | 248 | 41 → 36 | 25 / 28 |

Denetim: 10 kaydın hepsinde eksik pencere 0, başarısız istek 0, ekran olayı 0, çalma tam, telefon baştan sona şarjsız,
ayarlar kayıt öncesi ve sonrası aynı.

### Okuma

- **Edge–Cloud farkı tutarlı:** üç blokta da aynı yönde ve 163–212 mW arasında. Mutlak düzey ise kayıttan kayda ve bloktan
  bloğa oynuyor: 3. blokta hem Edge (1324) hem Cloud (1487) önceki bloklarından 140–190 mW düşük. O blok en düşük pil
  düzeyindeydi (%51 ve %46); düzeyin ya da sıcaklığın etkisi ayrılmadı. Bu yüzden blok içi farklar da veriliyor.
- **Adaptive'in tüketimi seçtiği yolun tüketimi:** 18 160 çıkarımdan 8'i dışında hepsi Cloud yolundaydı. Sonuç, Adaptive'in
  kendine özgü bir tüketimi olarak değil, hızlı Wi-Fi'de Cloud'a yakın davrandığı biçiminde okunmalı. Yavaş ağda Edge'e
  geçtiğinde (7.4 mobil veri) tüketiminin Edge'e yaklaşması beklenir; bu ölçülmedi.
- **Adaptive kayıtları arasındaki oynama (1497–1673 mW) açıklanmadı.** Üçü de aynı yolu kullandı.
- Cloud yolu 30 dakikada yaklaşık 195 MB ses gönderdi (ham ses, pencere başına 32 kB); Edge hiç göndermedi.

### Ek kontrol: 2. bloğun Cloud kaydı

2. bloğun Cloud kaydı telefon fişten çıkar çıkmaz başladı ve gücü kayıt içinde düştü (onar dakikalık ortalamalar 1867, 1638,
1509 mW; 1. blokta 1633, 1661, 1730). Bu görüldükten **sonra** ek bir Cloud kaydı alınmasına karar verildi; bu yüzden ana
sonuca katılmadı.

| Hangi Cloud kayıtları | Cloud ortalaması (mW) | Edge − Cloud | Karar |
|---|---|---|---|
| Plandaki üç kayıt (**ana sonuç**) | 1611 | −191 mW (%−11,9) | farklı |
| 2. blok yerine ek kontrol | 1566 | −146 mW (%−9,3) | farklı |
| Dördü birden | 1593 | −173 mW (%−10,8) | farklı |

Karar üç durumda da aynı; farkın büyüklüğü %9–12 arasında değişiyor. Cloud − Adaptive üç durumda da ayırt edilemiyor. Ek
kaydın kendisi pil en düşükken (%41 → 36) alındı; 2. blokla arasındaki fark yalnızca fişten çıkma etkisi sayılamaz.

### Plandan sapmalar

- Başlangıç pil düzeyi ön denemeden sonra, ana kayıtlardan önce %85±5'ten %65±5'e çekildi. 2. blok %75'te başladı.
- 1. blokta Adaptive, Cloud'dan 5 dakika yerine yaklaşık 1 dakika sonra başladı.
- 2. blokta Cloud, fişten çıkarıldıktan sonra beklenmesi gereken 10 dakika beklenmeden başladı (yukarıdaki ek kontrol).
- 2. blok ders arasıyla bölündü: Edge, yaklaşık 45 dakika sonra ve kısa bir USB şarjının ardından alındı (fişten 11.23'te
  çıktı, 10 dakika beklendi).
- 3. blok yeniden şarj edilmeden, 2. bloğun devamında alındı ve sunum arasıyla bölündü (Adaptive ile Edge arasında yaklaşık
  1,5 saat; telefon bu arada şarjsızdı). Bu yüzden Edge %51, Cloud %46 ile başladı.
- Sonraki kayıtlarda erken başlamayı önlemek için ölçüm betiği dinlenme süresi dolunca açıldı.

### Sınırlar

- Ölçü, telefonun kendi pil göstergesinin akım okuması; dış güç ölçer kullanılmadı. Yük sayacı yaklaşık 50 mAh'lik
  basamaklarla değiştiği için yalnızca kaba denetimdir (kayıtlarda akım toplamından 57 mAh'e kadar ayrılıyor).
- **Bütün cihazın tüketimi:** ekran, Android ve Wi-Fi dahil. Uygulama kapalıyken taban tüketim ölçülmedi; yüzdeler
  uygulamanın kendi payının farkı değildir.
- Tek telefon, tek ev Wi-Fi'si, mod başına üç kayıt. Mobil veride (radyo daha çok tüketebilir) ölçülmedi.
- Aralıkların örtüşmemesi üçer kayıtla zayıf bir ölçüttür; boşluklar (14 ve 24 mW) kayıtlar arası oynamadan küçük.
- Cloud'un sunucu tarafındaki enerji harcaması ölçülmedi.

### Yeniden üretme

```
python analyze_battery.py olcum_loglari/2026-12-22_batarya/edge_1797961907682 olcum_loglari/2026-12-22_batarya/cloud_1797964134998 olcum_loglari/2026-12-22_batarya/adaptive_1797966055269 olcum_loglari/2026-12-23_batarya/cloud_1798008110813 olcum_loglari/2026-12-23_batarya/adaptive_1798010316333 olcum_loglari/2026-12-23_batarya/edge_1798014868109 olcum_loglari/2026-12-23_batarya/adaptive_1798017292094 olcum_loglari/2026-12-23_batarya/edge_1798024585991 olcum_loglari/2026-12-23_batarya/cloud_1798026850514 --out analiz_ciktilari/batarya/ana
```

Ek kontrol: aynı komuta `olcum_loglari/2026-12-23_batarya/cloud_1798029112023` eklenir (`--out analiz_ciktilari/batarya/ek_kontrolle`);
`cloud_1798008110813` çıkarılırsa `analiz_ciktilari/batarya/ek_kontrol_blok2_yerine`. Çıktılar: `ozet.md/json`, `kayitlar.csv`,
`modlar.csv`, `farklar.csv`, `dakikalar.csv`, `fig_batarya.png/pdf`. `edge_bekliyor_*` klasörleri iptal edilen beklemelerdir, kayıt
içermez. Ön deneme (Fold 9, 8 dakika; sonuca katılmadı): `olcum_loglari/2026-12-22_batarya_on_deneme/`.
