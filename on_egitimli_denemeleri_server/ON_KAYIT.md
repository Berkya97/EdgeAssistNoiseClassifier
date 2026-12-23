# Ön kayıt: sunucu modeli, seçenek B (ön eğitimli modeller)

Yazıldı: 15 Aralık 2026, adaylar indirilmeden ve hiçbir aday sonucu görülmeden önce.
Bu dosya sonuçlar görüldükten sonra değiştirilmez; sapma olursa en alta tarihle eklenir.

## Protokol

- Tek ayrım, **yalnızca doğrulama verisi**: Fold 10 ayrımının eğitim katları (Fold 1–9).
  Hiçbir test katı yüklenmez; betikler `--val-only` olmadan çalışmaz.
- Eğitim: 44 585 özgün pencere ve birer çoğaltılmış kopya (89 170 örnek). Doğrulama: 5 242
  pencere, 861 kayıt, 143 kaynak kayıt; telefon tarif denemesindekiyle
  (`tarif_denemeleri_v2/sabit30_kosinus`) birebir aynı küme (fsID ve etiket dizileri denetlenir).
- Pencereler ham ses olarak yeniden üretilir (1 sn, 0,5 sn adım, `train_10fold_v2.clip_windows`);
  çoğaltılmış kopyalar `cache_10fold_v2` ile aynı tohum ve aynı çekilişlerle üretilir
  (`train.augment_audio`). Denetim: yeniden üretilen pencerelerin Mel'i `cache_10fold_v2`
  ile karşılaştırılır.
- Telefon tarifindeki Mel maskelemesi (`spec_augment`) bu modellere uygulanamaz; çoğaltılmış
  kopya yalnızca ses çoğaltmalarını içerir.
- Tohum 52 (42 + 10). Ölçüt: son epoch; pencere bazında doğruluk ve kayıt bazında doğruluk
  (kaydın pencerelerinin softmax ortalaması).
- Referans: telefon modeli, aynı küme, CPU koşusu: pencere %69,21, kayıt %76,66.

## Karar kuralı (Berkay Yavuz, 15 Aralık 2026; hiçbir aday sonucu görülmeden)

1. Doğrulama yalnızca kaba eleme: son epoch'ta kayıt bazında doğruluğu telefon modelinden
   (76,66) **en az 3,0 puan yüksek** olan aday 10 kata geçer. Fark yuvarlanmamış değerlerden
   hesaplanır.
2. Farkın %95 aralığı (kaynak kayıt bazında eşli bootstrap, 10 000 tekrar, tohum 0) raporlanır
   ama geçme şartı değildir.
3. İki aday da geçerse ikisi için de resmi 10 kat koşulur (önce YAMNet, sonra CNN14) ve ikisi
   de raporlanır. Yalnızca biri geçerse onun 10 katı koşulur. Hiçbiri geçmezse 10 kat
   başlatılmaz, durum raporlanır.
4. Sunucuya konacak model 10 kat sonucuna göre seçilir: oylama doğruluğu yüksek olan; aradaki
   farkın (kat bazında eşli) %95 aralığı sıfırı içeriyorsa YAMNet.
5. Doğrulama sonuçları raporlanır ve durulur; 10 kat ayrıca onaydan sonra başlar.
6. Tarifler aşağıdaki gibi sabittir; doğrulama sonucuna bakılarak ayar değiştirilmez.

## Aday 1: YAMNet, gövde donuk

- Ağırlıklar: `yamnet.h5` (AudioSet, 521 sınıf). Ön işleme YAMNet'in kendi parametreleriyle:
  16 kHz, 25 ms pencere, 10 ms adım, 64 Mel bandı (125–7500 Hz), log(Mel + 0,001).
- Girdi: her 1 sn'lik pencerenin **ilk 15 600 örneği** (0,975 sn) → tek 96×64 yama → 1024
  boyutlu gömme (global ortalama havuzlama çıkışı). Gövde eğitilmez; gömmeler bir kez çıkarılır.
- Başlık (telefon modelinin başlığı): Dense 256 (ReLU) → Dropout 0,5 → Dense 10 (softmax);
  264 970 parametre.
- Eğitim: `train_10fold_v2.run_fold` değiştirilmeden kullanılır; girdi Mel yerine gömmedir.
  Yani telefon tarifiyle aynı: eğitim kümesinin genel min–max'ıyla normalizasyon, mixup
  (α = 0,1; gömmeler üzerinde, telefon denemesiyle aynı çekilişler), etiket yumuşatma 0,1,
  Adam, batch 64, sabit 30 epoch, 5 epoch ısınma, kosinüsle sıfıra, tepe 1e-3, deterministik
  işlemler, son epoch'un ağırlıkları. CPU, TensorFlow 2.18.

## Aday 2: PANNs CNN14 (16 kHz), uçtan uca ince ayar

- Ağırlıklar: `Cnn14_16k_mAP=0.438.pth` (AudioSet, 527 sınıf). Ön işleme kontrol noktasının
  kendi katmanlarıyla: STFT 512 / adım 160 (Hann, ortalanmış), 64 Mel bandı (50–8000 Hz),
  10·log10.
- Girdi: 1 sn'lik pencerenin tamamı (16 000 örnek) → 101 kare × 64 Mel. Ham dalga biçimine ayrı
  normalizasyon uygulanmaz.
- Bütün katmanlar eğitilir (BatchNorm eğitim kipinde; dropout ön eğitimli modeldeki gibi 0,2 ve
  0,5). PANNs'in kendi SpecAugment'ı kapalı. 527 sınıflı çıkış katmanı yeni bir 10 sınıflı
  doğrusal katmanla değiştirilir.
- Eğitim: PyTorch 2.5.1, ekran kartı, float32, cuDNN deterministik. Adam (β 0,9 / 0,999,
  ağırlık cezası yok), tepe öğrenme oranı 1e-4, **10 epoch**: ilk 2 epoch doğrusal ısınma, kalan
  8 epoch kosinüsle sıfıra (adım bazında). Batch 64, etiket yumuşatma 0,1, mixup α = 0,1 (dalga
  biçimi üzerinde, telefon denemesiyle aynı eşleşmeler ve aynı λ çekilişleri), son epoch'un
  ağırlıkları.
- Telefon tarifinden ayrıldığı yerler: epoch sayısı (30 yerine 10), tepe öğrenme oranı
  (1e-3 yerine 1e-4), çatı (PyTorch), Mel maskelemesi yok.

## Çıkarım süresi

Bu bilgisayarın işlemcisinde, 1 sn'lik ham pencereden olasılıklara kadar (ön işleme dahil),
batch 1, 1 ve 4 iş parçacığı, 20 ısınma çağrısından sonra 200 pencere üzerinde medyan ve %95.
Karşılaştırma için telefon modelinin TFLite süresi (Mel girdisiyle, sunucunun bugün yaptığı iş).
Pencereler eğitim katlarından alınır.

## Uygulama notları (15 Aralık 2026, 16:32; aday sonuçları görülmeden eklendi)

Tariflerde değişiklik yok. Yukarıdaki metnin açık bırakmadığı uygulama ayrıntıları:

- **YAMNet gövdesi Keras 3 ile yeniden tanımlandı.** Resmi `yamnet.py` `tf_keras` (Keras 2) istiyor ve
  kurulu değil. Katmanlar `yamnet_server.py` içinde aynı sırayla tanımlandı, ağırlıklar `yamnet.h5`
  dosyasından adlarıyla yüklendi: 110 dizi, 3 751 369 değer, dosyada kullanılmayan dizi yok. Ön işleme
  32 eğitim penceresinde resmi `features.py` çıktısıyla bit düzeyinde aynı; 16 000 örnek verildiğinde
  resmi kodun 2 yama ürettiği de doğrulandı (bu yüzden ilk 15 600 örnek).
- **CNN14 kontrol noktası kısıtlı okuyucuyla açıldı.** Dosya eski PyTorch biçiminde ve içinde NumPy
  dizileri var; `weights_only=True` reddetti. Güvenli kip kapatılmadı: dosyada geçen sekiz kurucu
  (OrderedDict, tensör/depolama ve NumPy dizi kurucuları) çalıştırılmadan listelendi ve yalnızca
  onlara izin veren bir okuyucu yazıldı. Yükleme `strict=True`: 84 dizi, eksik ya da fazla yok.
- **CNN14 parametre sayısı:** eğitilen 79 694 282; ayrıca 279 616 değerlik donuk ön işleme katmanı
  (STFT çekirdekleri ve Mel matrisi, PANNs'te de donuk).
- **CNN14'te mixup telefon tarifindeki gibi durağan:** eşleşmeler ve λ değerleri eğitimden önce bir
  kez çekilir, her epoch aynı karışımlar farklı sırayla görülür. Veri sırası, eşleşmeler ve λ
  dizisi telefon tarifinin adımları ayrı kodla izlenerek karşılaştırıldı (aynı).
- **CNN14 takvimi** epoch başına 1 394 adım (son eksik batch dahil) üzerinden hesaplanır.
- **Ham ses önbelleği** (`cache_10fold_wave/`): 10 katın hepsinde yeniden üretilen pencerelerin Mel'i
  `cache_10fold_v2` ile sıfır farkla aynı (özgün, çoğaltılmış kopya ve orta pencere). Aday
  koşularında yalnızca Fold 1–9 okunur.
- **Çıkarım süresi** adayların eğitildiği çatıda ölçülür (YAMNet: TensorFlow, CNN14: PyTorch,
  float32); dışa aktarma ya da quantization yapılmaz.

## Resmi 10 kat: CNN14 (15 Aralık 2026, 20:55; doğrulama sonuçları görüldükten sonra, hiçbir test sonucu görülmeden)

Doğrulama elemesinin sonucu (`karsilastirma.md`): CNN14 kayıt bazında %86,88 (telefon %76,66; +10,22
puan) ile geçti; YAMNet %79,09 (+2,44 puan; 681/861, eşik için 686 gerekiyordu) ile geçemedi.

- **Karar (Berkay Yavuz, 15 Aralık 2026):** Kural değişmedi. YAMNet koşulmaz; CNN14 için resmi 10 kat
  bir kez koşulur. Yalnızca bir aday 10 kata girdiği için yukarıdaki 4. madde (iki aday arasında
  seçim) uygulanmaz; sunucuya konup konmayacağı 10 kat raporundan sonra kararlaştırılır.
- **Tarif** doğrulama denemesindekiyle aynı (Aday 2). Her katta tohum 42 + test katı; eğitim diğer 9
  kat; doğrulama ayrımı o katın telefon koşusundaki kümeyle aynı (her katta denetlenir, farklıysa
  koşu durur). Kat sırası 10, 1, 2, …, 9. On katın hepsi aynı ortamda: PyTorch 2.5.1+cu121,
  RTX 4070 Laptop, float32, cuDNN deterministik.
- **Test değerlendirmesi** telefon koşusuyla aynı üç ölçüt ve aynı kod (`train_10fold_v2.evaluate`):
  tek orta pencere, pencere oylaması (kaydın pencerelerinin softmax ortalaması), pencere bazında.
  Test pencereleri `cache_10fold_wave` içindeki ham ses pencereleridir (telefon modelinin Mel'ini
  gördüğü pencerelerle aynı örnekler).
- **Fold 10 denetimi.** Fold 10 bitince doğrulama sonucu doğrulama denemesiyle karşılaştırılır.
  "Belirgin fark" tanımı: yapısal alanlardan biri farklıysa (epoch sayısı, tohum, eğitim katları,
  örnek sayısı, takvim, doğrulama etiketleri) ya da son epoch'ta pencere veya kayıt bazında
  doğrulama doğruluğu denemeden **2,0 puandan fazla** ayrılıyorsa koşu durur. Bit düzeyinde aynılık
  ayrıca raporlanır ama şart değildir (ekran kartında garanti edilemez; aynı telefon mimarisinin
  CPU ve GPU koşuları arasında yalnızca sayısal oynamadan 1,3 puanlık fark çıkmıştı).
- **Saklananlar:** her kat için test ve doğrulama olasılıkları (`fold{N}_probs.npz`) ve bütün
  katların ağırlıkları (`models/fold{N}/model_state.pth`; kat başına 305 MB, depoya girmez).
  Fold 10 modeli (Fold 1–9 ile eğitilen) sunucu adayıdır.
- **Çözümleme** (`analyze_server_10fold.py`; koşudan önce yazıldı ve commit edildi): kat bazında
  eşli fark (CNN14 − telefon) ve t dağılımıyla %95 aralık (asıl karşılaştırma); 10 katın tamamı
  havuzlanarak sınıf bazında tablo; kazancın kaynak kayıtlara (fsID) dağılımı ve ek bilgi olarak
  kaynak bazlı bootstrap; Fold 10 modeli ile telefondaki model aynı test katında.
- **Betik değişikliği:** `cnn14_server.py` içine test değerlendirmeli 10 kat yolu eklendi; eğitim
  döngüsü değişmedi. Denetim: 2 epoch × 30 adımlık duman denemesi eski ve yeni kodla ayrı süreçlerde
  koşuldu; eğitim kaybı, doğrulama olasılıkları (ilk 512 pencere) ve ağırlık dosyasının özeti bit
  düzeyinde aynı. Bu aynı zamanda bu ekran kartında koşudan koşuya tekrarlanabilirliğin ilk
  göstergesi (60 adım için). Duman kipinde doğrulama artık kümenin tamamında hesaplanır.

## Pencere başına RMS eşitleme (16 Aralık 2026, 18:32; eşitlemeli hiçbir test sonucu görülmeden)

**Neden.** CNN14 mutlak ses düzeyiyle çalışır; telefon modelinin Mel'i pencerenin en yüksek değerine göre
olduğu için düzeyden etkilenmez. 15 Aralık telefon kaydında sesli pencerelerin RMS medyanı 0,0026;
eğitim pencerelerinde yaklaşık 0,05, yani telefon yaklaşık 26 dB kısık.

**Karar (Berkay Yavuz, 16 Aralık 2026).** Sabit kazanç yerine sunucuda her pencerede RMS eşitleme:
ikinci telefonda ve başka düzeneklerde kalibrasyon gerektirmez.

**Daha önce görülenler.** Eşitleme, bu karardan önce yalnızca Fold 10 modelinin *doğrulama* kümesinde
(Fold 1–9'dan ayrılan 5 242 pencere) bir kez denendi (`measure_level_sensitivity.py`): özgün düzeyde
pencere 83,38 → 81,65, kayıt 86,88 → 86,41; −26 dB'de eşitlemesiz 64,71 / 66,55, eşitlemeli 80,79 / 85,83.
O denemede hedef aynı tanımla (eğitim pencerelerinin RMS medyanı), alt sınır ise 1e-5 idi. Hedef için
başka değer denenmedi. Alt sınır aşağıdaki gerekçeyle 0,0003 yapıldı; bu değerle hiçbir doğruluk
hesaplanmadı. Eşitlemeli modelin hiçbir test katındaki sonucu görülmedi.

### Tanım (`raw_audio.py`; sunucu ve değerlendirme aynı kodu kullanır)

1. Gövde 32 000 bayt little-endian PCM16 → float32, 32768'e bölünür.
2. `rms = sqrt(ortalama(x²))`, pencerenin 16 000 örneği üzerinde, float64. Ortalama (DC) çıkarılmaz:
   uygulamadaki sessizlik kapısının RMS tanımıyla aynı.
3. `kazanç = hedef / max(rms, 0,0003)`; `x ← x · kazanç`. Sonuç kırpılmaz (model kayan noktalı girdi alır).
4. Ardından CNN14'ün kendi ön işlemesi (STFT, log-Mel) değişmeden.

- **Hedef RMS:** her katta o katın *eğitim* pencerelerinin RMS medyanı (özgün pencereler; çoğaltılmış
  kopyalar, doğrulama kaynakları ve test katı hariç). Gerekçe: modelin eğitimde gördüğü tipik düzey;
  aykırı yüksek ya da sessiz pencerelerden etkilenmez; test verisi kullanılmaz. Değerler
  (`results_10fold_server_rms/hedef_rms.json`), kat 1–10 sırasıyla: 0,052351; 0,053193; 0,053971;
  0,054791; 0,053136; 0,050128; 0,052572; 0,051576; 0,053795; 0,051255. Sunucuda Fold 10 modeliyle
  **0,051255** kullanılır.
- **Alt sınır 0,0003:** uygulamanın sessizlik kapısı eşiği. Bu değerin altındaki pencereler telefondan
  hiç gönderilmez; sunucuya yine de gelirse kazanç 0,051255 / 0,0003 ≈ 171 (44,7 dB) ile sınırlı kalır,
  böylece sayısal gürültü tam düzeye çıkarılmaz. Sıfır girdi sıfır kalır.

### Değerlendirme (`eval_server_rms.py`; eğitim yok, 10 katın saklanan ağırlıkları)

- **Özgün düzey:** test pencereleri 16 bit'e yuvarlanır (sunucunun alacağı biçim), eşitlenir.
- **Telefon düzeyi:** test pencereleri 10^(−26/20) ile çarpılır, 16 bit'e yuvarlanır, eşitlenir.
- Ölçütler ve kod resmi koşuyla aynı: tek orta pencere, pencere oylaması, pencere bazında.
- **Karşılaştırma:** telefon modeliyle kat bazında eşli fark, t dağılımıyla %95 aralık; 10 kat
  havuzlanarak sınıf bazında tablo. Özgün düzeyde telefon modelinin resmi sonucu kullanılır. −26 dB'de
  telefon modeli de aynı −26 dB'lik 16 bit pencerelerle yeniden çalıştırılır (saklanan Keras
  ağırlıkları): "telefon modeli düzeyden bağımsız" varsayımı da böylece sınanır. −26 dB CNN14 ayrıca
  telefon modelinin özgün düzeydeki sonucuyla da karşılaştırılır.
- **Bilgi için:** −26 dB'de eşitlemesiz CNN14. Seçim için kullanılmaz.
- Alt sınırın altında kalan pencereler hesaba dahildir, sayıları raporlanır. Uygulamada bunlar kapıda
  elenir; kapı iki model için de değerlendirmeye katılmaz.
- **Denetim:** her katta eşitlemesiz özgün pencerelerle saklanan olasılıklar yeniden üretilir; en büyük
  fark 1e-3'ü aşarsa koşu durur.

### Durma kuralı (Berkay Yavuz, 16 Aralık 2026)

Özgün düzeyde eşitlemeli oylama doğruluğunun 10 kat ortalaması, eşitlemesiz resmi sonuca (%81,86) göre
**1,5 puandan fazla** düşerse (yuvarlanmamış değerlerle) durulur ve haber verilir; o durumda eşitlemeyle
yeniden eğitim konuşulur. Düşmezse sonuç ne çıkarsa o raporlanır; hedef, alt sınır ve tanım
değiştirilmez.
