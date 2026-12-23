# Bu klasör neden kenara alındı

Buradaki sayılar **raporlanan sonuçların parçası değildir.** Resmi 10 katlı koşu
`results_10fold_v2/` klasöründedir.

**Ne:** 14 Aralık 2026 16:37'de başlatılan tek katlık deneme (test = Fold 10, eğitim = Fold 1–9),
`train_10fold_v2.py --folds 10`. Veri ve doğrulama ayrımı resmi koşuyla aynı (tüm pencereler +
birer kopya, kaynak kayıt bazında doğrulama); takvim ise o günkü hâliyle: 100 epoch'luk kosinüs,
doğrulama kaybına göre erken durdurma (sabır 15), en iyi epoch'un ağırlıkları. Koşu 33 epoch'ta
durdu, en iyi epoch 18, süre 38,8 dakika.

**Sonuç (Fold 10):** Keras tek pencere %72,40, oylama %77,18; quantize TFLite %72,04 ve %76,94.

**Neden bırakıldı:** Doğrulama doğruluğu epoch'tan epoch'a %35 ile %62 arasında sıçrıyordu ve
koşu durduğunda öğrenme oranı hâlâ tepe değerin yaklaşık %80'indeydi; hangi epoch'un seçildiği
sonucu belirgin biçimde etkiliyordu. Tarif bu yüzden, yalnızca doğrulama verisine bakılarak
değiştirildi (`tarif_denemeleri_v2/sabit30_kosinus/`): sabit 30 epoch, 5 epoch ısınma, kosinüsle
sıfıra, erken durdurma yok, son epoch'un ağırlıkları. Tarifi Berkay 14 Aralık 2026'da onayladı;
klasör resmi koşudan önce, hiçbir şey silinmeden `results_10fold_v2/` adından bu ada taşındı.

**Açıklık için:** Bu koşunun Fold 10 test sonucu, tarif değiştirilmeden önce görüldü. Tarif
denemesi sırasında hiçbir test katı değerlendirilmedi; diğer dokuz kat resmi koşudan önce hiç
değerlendirilmedi.

**Klasör neden duruyor:** `analyze_recipe_trial.py` karşılaştırmanın referansı olarak buradaki
doğrulama dizilerini ve eğitim geçmişini okur (test dizilerini okumaz).
`deployed_model_fold10.json`, o tarihte telefonda bulunan eski modelin Fold 10
değerlendirmesidir; aynısı `results_10fold_v2/` içinde de vardır. Keras ağırlık dosyası
(`models/fold10/model.weights.h5`) `.gitignore` gereği depoya girmez.
