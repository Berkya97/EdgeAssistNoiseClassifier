# Ölçüm rehberi

Cihaz ölçümlerinin nasıl alındığı ve çözümlendiği. Sonuçlar: [olcum_loglari/SONUCLAR.md](olcum_loglari/SONUCLAR.md).

### Saha doğruluğu (bilinen seslerle)

`play_known_sounds.py`, UrbanSound8K Fold 10 kayıtlarını bilgisayar hoparlöründen sınıf dengeli ve tohumla sabit bir
sırayla çalar; her kaydın sınıfını, başlangıç ve bitiş zamanını program dosyasına yazar. Telefon USB ile bağlı olmalı
(saat farkı ve kaydın başladığı `adb` ile okunur).

```bash
# programı gör, çalma
python play_known_sounds.py --out olcum_loglari/<tarih>_<senaryo> --per-class 10 --seed 1 --list
# ölç: betik bekler, telefonda kayıt başlayınca çalar
python play_known_sounds.py --out olcum_loglari/<tarih>_<senaryo> --per-class 10 --seed 1 --volume 70 --position "masa, hoparlöre 30 cm, ekran yukarı" --wait-recording
# telefon loglarını aynı klasöre çektikten sonra
python analyze_logs.py <inference_log_*.csv> --schedule <program_*.csv> --out analiz_ciktilari/<ad>
```

`--per-class 10` 100 kayıt, yaklaşık 8 dakikadır; `--repeat` aynı sırayı tekrarlar (batarya ölçümleri). `--volume` Windows ses
düzeyidir: betik onu değiştirmez, farklıysa başlamaz. Ses düzeyi ve konum `program_*.json` dosyasına yazılır; baştaki ve sondaki
3 saniyelik referans gürültünün telefondaki düzeyi, ikisinin ölçümler arasında gerçekten aynı kaldığını denetler.
Sonuçlar `field_accuracy.csv` (sınıf ve toplam), `field_clips.csv` (kayıt kayıt) ve `field_sessions.csv` (hizalama, ses düzeyi)
dosyalarındadır; eşleme kuralları `analyze_logs.py` başlığında yazar.


### Harici hoparlörle ölçüm ve kalibrasyon

Saha ölçümleri laptop hoparlörü yerine harici bir hoparlörle (ör. HDMI ile bağlı TV) de alınabilir. 19 Aralık 2026'daki
TV kalibrasyonunda 350 Hz altındaki kayıp laptop hoparlörüyle aynı çıktı ve telefonun sınırı olarak kabul edildi; saha
ölçümleri TV ile yinelenmedi (bkz. `olcum_loglari/SONUCLAR.md`, "TV (HDMI) ile kalibrasyon"). Hoparlörün bilgisi bir dosyada durur (`olcum_kosullari/tv_hdmi.json`:
marka, model, ses ayarları, ses düzeyi sayısı, Windows aygıt adı ve ses düzeyi) ve her ölçümün `run.json` dosyasına
yazılır; marka, model ya da ses düzeyi eksikse ölçüm başlamaz. Çalma betiği çıkış aygıtının ve Windows ses düzeyinin
dosyadakiyle aynı olduğunu denetler.

Hoparlör → oda → telefon zincirini ölçmek için, aynı hoparlör, ses düzeyi ve konumla yaklaşık 2 dakikalık kalibrasyon sinyali çalınır
(`calibration_signal.py`; tümüyle yapay, veri kümesinden kayıt içermez):

```
python server.py --dump-dir ham_ses
python run_measurement.py --scenario tv_kalibrasyon --mode cloud --calibration --dump-dir ham_ses \
    --speaker-file olcum_kosullari/tv_hdmi.json --tv-volume <sayı> --volume 100 --position "<telefonun konumu>"
python analyze_calibration.py olcum_loglari/<tarih>_tv_kalibrasyon/cloud_<oturum> --distance-cm <uzaklık>
```

Analiz, telefonun kaydettiği ham sesten şunları verir: çalma anı ile telefona varış arasındaki gecikme (HDMI + TV + yol),
frekans yanıtı ve harmonik bozulma (süpürme), düzey doğrusallığı (pembe gürültü basamakları; sıkıştırma ya da otomatik
kazanç), tonlarda düzeyin zamanla değişimi, referans gürültü ve ortam düzeyi, kırpılma. `--dump-dir` verilen Cloud
ölçümlerinde de oturumun ham sesi ölçüm klasörüne (`ses/`) taşınır.

### Ölçüm koşullarının kaydı ve yardımcı betikler

- **Düzen (7.1–7.5):** laptop hoparlörü, Windows ses düzeyi %70, telefon laptopun sol yanında, kenarından 2 cm, ekran yukarı.
- **Bilgisayardaki ses işleme:** `run_measurement.py` her ölçümde varsayılan çıkış aygıtındaki ses işlemeyi `run.json`
  dosyasına `playback_processing` alanı olarak yazar (`audio_processing_state.py`: Windows ses geliştirmeleri, etki zinciri,
  uzamsal ses, Dolby ayarları, ayarların parmak izi). Yalnızca okur, hiçbir ayarı değiştirmez; ölçüm sırasında ayar
  değiştiyse uyarır. Tek başına: `python audio_processing_state.py`.
- **Birden çok telefon:** `run_measurement.py --serial <adb seri numarası>`; seri numarası `run.json`'a yazılır.
- **Pil ölçümü (7.5):** `run_measurement.py --battery --repeat 4 --serial <telefon adresi>:5555 ...`; telefon şarjdaysa, pil
  tasarrufu ya da otomatik parlaklık açıksa başlamaz, güç durumunu ve parlaklığı kayıttan önce ve sonra `run.json`'a
  (`phone_power`) yazar. Telefon USB'de olmayacağı için kablosuz adb gerekir (USB takılıyken `adb tcpip 5555`, sonra
  `adb connect <adres>:5555`; kapatmak için `adb usb`). Karşılaştırma: `python analyze_battery.py <kayıt klasörleri>
  --out analiz_ciktilari/batarya/<ad>` (çalmanın ilk 30 dakikası; akımdan tüketim, mod özeti, aralık kuralıyla karar).
- **Başka sunucu adresi (ör. mobil veri):** `run_measurement.py --server-url http://<dış adres>:8000`; telefonun ayar
  dosyasına yalnızca o kayıt için yazılır, kayıt görülünce eski adres geri gelir, `run.json`'a `server_url` olarak yazılır.
  Betik sunucuyla (yapay gecikme, `/info`) yine `127.0.0.1` üzerinden konuşur.
  Sunucu dışarıdan doğrudan erişilemiyorsa (CGNAT) iki yardımcı yol: `python ipv6_relay.py` 8000 portunu IPv6'da
  dinleyip yerel sunucuya aktarır (`server.py` yalnızca IPv4'te dinler; mobil hattın IPv6 vermesi gerekir) ya da geçici
  bir tünel (`cloudflared tunnel --protocol http2 --url http://127.0.0.1:8000`; verdiği `https://…` adresi `--server-url`
  olarak kullanılır). İkisinde de sunucu kimlik doğrulamasız açılır: yalnızca kayıt sırasında açık tutulmalı.
- **Ekran açık kalmalı:** telefonun ekranı kapanınca uygulama arka plana düşer; birkaç saniye içinde mikrofonu sessize
  alınır (logda rms tam 0) ve ağı kesilir. `run_measurement.py`, ekran çalma bitmeden kapanabilecekse başlamaz: telefon
  USB'deyken `adb shell svc power stayon usb` (geri almak için `... stayon false`) ya da telefonda uyku süresini uzat.
  Kayıt bitince ekran olayları ve bozulan satırlar `run.json`'a `phone_screen` olarak yazılır.
- **CPU eşiği (7.2):** `run_measurement.py --load-levels ...` yük programını telefona yazar; `analyze_cpu_threshold.py
  <edge klasörü> <cloud ham ses klasörü> <cloud Mel klasörü>` düzey tablosunu, Edge ile farkı (güven aralığıyla), baskı
  dilimlerini ve şekli üretir. Mikrofonu sessize alınmış, ağı kesik ya da cloud isteği başarısız pencere içeren basamaklar
  kendiliğinden ayıklanır (`--keep-disturbed` ile hesaba katılır).
- **Adaptive senaryoları (7.3):** `run_measurement.py --net-profile "0:30,50:15,125+40:30,300:30,0:15" --net-cycles 3`
  kayıt sırasında sunucunun yapay gecikmesini bölüm bölüm değiştirir (`düzey[+oynama]:saniye`; düzey ms ya da
  `kesinti`). Kesintide sunucu yanıtı `--outage-ms` (varsayılan 10 sn) bekletir; telefonun isteği 5 sn'de, ping'i
  2 sn'de zaman aşımına uğrar. Profil ilk kaydın çalmaya başladığı anda başlar; bölümler `olaylar.csv`'ye
  (`net_segment`) yazılır. `--async-probing off` RTT ölçümünü karar anına alır. `analyze_scenarios.py <kayıt
  klasörleri> --out <klasör>` kol × senaryo tablosunu (sonuç yaşı, başarısız istek, yol değişimi, doğruluk),
  karşılaştırmayı ve zaman çizelgesi şekillerini üretir.
- **Ham ses kaydı:** sunucu `--dump-dir` ile başlatılırsa Cloud ve Adaptive kayıtlarında telefonun gönderdiği ses saklanır
  (yazma log iş parçacığında, yanıttan sonra). Yanıt süresine etkisi `measure_dump_overhead.py` ile ölçülür
  (bkz. `olcum_loglari/SONUCLAR.md`).
- **Saha düşüşü teşhisi:** `diagnose_field_drop.py`; `--set alt350` frekans yanıtını parçalara ayırır (yalnız 350 Hz altı,
  yalnız 350–700 Hz), çıktılar `analiz_ciktilari/saha_dusus_teshisi/alt350/`.

### İki telefonu aynı kalibrasyon sesiyle karşılaştırma

Alçak frekans kaybının telefona mı düzeneğe mi ait olduğunu görmek için iki telefon aynı konuma sırayla konur ve aynı
kalibrasyon sesini kaydeder (aynı hoparlör, aynı ses düzeyi, masada işaretli aynı yer):

```
python server.py --dump-dir ham_ses
python run_measurement.py --scenario telefon_karsilastirma --mode cloud --calibration --dump-dir ham_ses \
    --volume 70 --position "<konum>" --serial <A telefonunun seri numarası>
# telefonu değiştir, aynı yere koy
python run_measurement.py --scenario telefon_karsilastirma --mode cloud --calibration --dump-dir ham_ses \
    --volume 70 --position "<konum>" --serial <B telefonunun seri numarası>
python compare_calibrations.py olcum_loglari/<tarih>_telefon_karsilastirma/cloud_<A> olcum_loglari/<tarih>_telefon_karsilastirma/cloud_<B>
```

`compare_calibrations.py` iki kaydın göreli frekans yanıtlarını (her biri kendi 500–4000 Hz ortalamasına göre) birbirinden
çıkarır; hoparlör ve oda ortak olduğu için düşer, telefonlar arasındaki fark kalır. 350 Hz altındaki ortalama fark ±3 dB
içindeyse "aynı", 6 dB ve üstüyse "farklı" der; yalnızca iki kayıtta da gürültünün üstünde kalan frekanslara bakar.
Çıktılar `analiz_ciktilari/telefon_karsilastirma/`. İkinci telefonda uygulama kurulu ve sunucu adresi ayarlı olmalıdır.

`compare_devices.py` iki cihazın gecikme basamaklı (7.1) ve yük programlı (7.2) kayıtlarını aynı tanımlarla yan yana koyar:
cihaz başına Edge gecikmesi, Cloud gecikmesinin isteğin gidiş-dönüş süresine göre eğrisi, kesişme, yük altında Edge − ham ses
farkı ve saha doğruluğu. Yük tabloları için önce her cihazda `analyze_cpu_threshold.py` çalıştırılır; kullanım betiğin
başlığında, çıktılar `--out` klasöründe (`ozet.md`, `fig_cihazlar.png/pdf`).
