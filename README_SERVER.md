# Cloud Inference Sunucusu

FastAPI tabanlı, Android uygulamasının `CloudApiClient.kt`'si ile birebir uyumlu
inference sunucusu. İki çıkarım uç noktası vardır; hangisinin kullanılacağını uygulama seçer:

| Uç nokta | Girdi | Model | Uygulama log'unda `path` |
|---|---|---|---|
| `POST /predict` | Mel (64 × 30, JSON) | telefondaki `model.tflite` ("aynı model" karşılaştırması) | `cloud` |
| `POST /predict_raw` | 1 sn ham ses (PCM16, ikili) | CNN14, Fold 10 ağırlıkları | `cloud_raw` |

`/predict` için `model.tflite`, `labels.txt` ve `norm_params.json` proje kökünden yüklenir ve telefondaki
ön işleme uygulanır. `/predict_raw` PyTorch ister ve ağırlıkları
`results_10fold_server/models/fold10/model_state.pth` dosyasından yükler (depoda yok, 320 MB); yüklenemezse
sunucu yine açılır, bu uç nokta 503 döndürür ve neden `/info` yanıtında yazar.

## Kurulum ve Çalıştırma

```bash
pip install -r requirements.txt
python server.py
```

| Seçenek | Anlamı |
|---|---|
| `--port 8000`, `--host 0.0.0.0` | Dinlenen adres; `--host 127.0.0.1` yalnız bu bilgisayardan erişime açar |
| `--delay-ms`, `--jitter-ms` | Yapay ağ gecikmesi (aşağıda) |
| `--raw-threads 4` | CNN14 iş parçacığı sayısı |
| `--dump-dir KLASOR` | `/predict_raw` ile gelen sesi kaydeder (varsayılan kapalı). Yazma yanıttan sonra, log iş parçacığında yapılır; yanıt süresine etkisi ölçüldü, fark saptanmadı (`measure_dump_overhead.py`, `olcum_loglari/SONUCLAR.md`) |
| `--inline-inference` | Yalnız ölçüm: çıkarımı eskisi gibi olay döngüsünde çalıştırır |

Sunucu `http://0.0.0.0:8000` adresinde dinler. Başlatma sırasında konsola:

- `BASE_DIR`, model yolu
- Etiketler ve `norm_params` (`x_min`, `x_max`)
- TFLite input/output shape ve dtype

bilgilerini yazdırır.

## Bağlantı

### Uygulama ayar dosyası
Sunucu adresi, cloud yolu, yapay CPU yükü, karar kurallarının sırası ve eşikleri tek dosyadadır; değişiklik
için uygulamayı yeniden derlemek gerekmez:

`/sdcard/Android/data/com.edgeassist.noiseclassifier/files/config/experiment_config.json`

Dosya ilk açılışta varsayılan değerlerle oluşturulur ve her kaydın başında yeniden okunur. Geçersizse
(bilinmeyen alan, eksik ya da sınır dışı değer) uygulama nedenini gösterir ve kayıt başlatmaz. Cloud yolu ve
CPU yükü uygulamanın ekranından da seçilir. Kullanılan ayarlar her kayıtta `metrics/run_<oturum>.json`
dosyasına yazılır.

Kurallar listedeki sırayla denenir, ilk tutan uygulanır, hiçbiri tutmazsa `default_route` kullanılır.
`signal`: `rtt_ms`, `battery_percent`, `cpu_pressure_percent`; `route`: `edge`, `cloud`.

**Kayıt içinde değişen yük (isteğe bağlı).** `load` içine bir `schedule` listesi yazılırsa yük kayıt boyunca sabit
kalmaz; basamaklar kaydın başından itibaren sırayla uygulanır, sonuncusu bitince `threads` / `duty_percent`
düzeyine dönülür:

```json
"load": { "threads": 0, "duty_percent": 100,
          "schedule": [ { "threads": 0, "duty_percent": 100, "seconds": 10 },
                        { "threads": 8, "duty_percent": 100, "seconds": 12 },
                        { "threads": 0, "duty_percent": 100, "seconds": 4.5 } ] }
```

Basamak süresi 0,5–3600 sn, en çok 500 basamak. Geçiş anları kaydın başına göre hesaplanır (kayma birikmez) ve
gerçekleşen anlarıyla birlikte `run_<oturum>.json` dosyasına (`load_steps`) yazılır. Log satırlarındaki
`load_threads` ve `load_duty_pct`, pencere işlenmeye başlarken geçerli olan düzeydir. Program ekrandan değil
yalnızca dosyadan verilir; `run_measurement.py --load-levels` dosyayı kayıttan önce yazar, kayıt başlayınca eski
haline döndürür.

**RTT ölçümünün yeri (isteğe bağlı).** Adaptive modda RTT varsayılan olarak arka planda, 2 saniyede bir ölçülür.
Dosyanın köküne `"async_probing": false` yazılırsa ölçüm karar anında, çıkarım iş parçacığında yapılır (son ölçüm
2 saniyeden eskiyse); karşılaştırma ölçümleri içindir. Alan yoksa ya da `true` ise davranış değişmez ve alan dosyaya
yazılmaz. Değer her kayıtta `run_<oturum>.json` dosyasına (`async_probing`) yazılır ve ayar ekranında görünür.
`run_measurement.py --async-probing on|off` dosyayı kayıttan önce yazar, kayıt başlayınca eski haline döndürür.

### Android emülatörü
`server_url` = `http://10.0.2.2:8000` (10.0.2.2, emülatörün host makineye yönlendirdiği özel adres).

### Gerçek telefon (LAN)
1. Bilgisayarın LAN IP'sini öğren:
   ```cmd
   ipconfig
   ```
   `IPv4 Address` satırına bak (örn. `192.168.1.42`).

2. Uygulamanın ayar dosyasındaki `server_url` alanını bu adrese ayarla (örn. `http://192.168.1.42:8000`).

3. Windows Firewall'da 8000/TCP portunu aç (yönetici komut isteminde):
   ```cmd
   netsh advfirewall firewall add rule name="FastAPI 8000" dir=in action=allow protocol=TCP localport=8000
   ```

4. Telefon ve bilgisayar **aynı Wi-Fi**'da olmalı.

## Endpoint'ler

### `GET /ping`
RTT ölçümü için. ML kodu çalıştırmaz.

```bash
curl http://localhost:8000/ping
# {"status":"ok","timestamp":1712841600.123,"sim_delay_ms":0.0}
```

`sim_delay_ms`, bu yanıta uygulanan yapay gecikmedir (aşağıya bakın); gecikme kapalıyken 0'dır.
Android istemcisi bu alanı okumaz.

### `GET /netem` — yapay ağ gecikmesi (deney amaçlı)
Farklı ağ koşullarını aynı Wi-Fi üzerinde tekrarlanabilir biçimde denemek için `/ping` ve
`/predict`, `/predict_raw` yanıtları ayarlanan süre kadar geciktirilebilir. Telefonun ölçtüğü RTT ve cloud
çıkarım gecikmesi aynı miktarda artar.

| Parametre   | Anlamı                                                          |
|-------------|-----------------------------------------------------------------|
| `delay_ms`  | Her yanıta eklenen sabit gecikme (ms)                           |
| `jitter_ms` | Buna eklenen, [0, jitter] aralığında düzgün dağılımlı rastgele süre (ms) |

Sunucu çalışırken, yeniden başlatmadan değiştirilir (tarayıcıdan da açılabilir):

```bash
curl "http://localhost:8000/netem"                              # mevcut ayarı gösterir
curl "http://localhost:8000/netem?delay_ms=200&jitter_ms=20"    # 200–220 ms gecikme
curl "http://localhost:8000/netem?delay_ms=0&jitter_ms=0"       # kapatır
```

Başlangıç değeri komut satırından ya da ortam değişkeninden verilebilir:

```bash
python server.py --delay-ms 200 --jitter-ms 20
# veya: EDGEASSIST_DELAY_MS=200 EDGEASSIST_JITTER_MS=20 python server.py
```

Sınırları: gecikme uygulama katmanında, yanıt gönderilmeden önce eklenir. Paket kaybı, bant
genişliği sınırı ya da bağlantı kopması emüle edilmez; bunlar için gerçek bir ağ (ör. mobil
veri / hotspot) ya da işletim sistemi düzeyinde bir ağ emülatörü gerekir. `/netem` kimlik
doğrulaması istemez; sunucuyu yalnızca deney ağında çalıştırın.

### `POST /predict`
Mel spectrogram (64 × 30, ham dB) gönderir, sınıflandırma sonucu döner.

İstek (Android `CloudApiClient.PredictRequest` ile birebir):
```json
{
  "mfcc": [
    [-72.1, -65.3, ...],
    [-70.0, -64.8, ...],
    ...
  ]
}
```

Yanıt (iki uç noktada aynı; Android `CloudApiClient.PredictResponse`):
```json
{
  "label": "dog_bark",
  "confidence": 0.873,
  "inference_ms": 12,
  "probabilities": [0.01, 0.0, 0.05, 0.873, ...],
  "preprocess_ms": 0.2,
  "model_ms": 0.4,
  "queue_ms": 0.1,
  "handler_ms": 1.0,
  "sim_delay_ms": 0.0
}
```

`probabilities`: on sınıfın olasılıkları, `labels.txt` sırasıyla. `queue_ms`: sunucuda çıkarım sırasını
bekleme. `handler_ms`: isteğin sunucuda geçirdiği süre, yapay gecikme hariç.

Manuel test (64 × 30 sıfır matrisi):
```bash
python -c "import json; print(json.dumps({'mfcc': [[0.0]*30]*64}))" > body.json
curl -X POST http://localhost:8000/predict \
     -H "Content-Type: application/json" \
     --data-binary @body.json
```

### `POST /predict_raw`
Gövde: 1 sn, 16 kHz, tek kanal, işaretli 16 bit little-endian PCM; tam 32 000 bayt
(`application/octet-stream`). Başka boyutta 400 döner.

İşlem: PCM16 → float → pencere başına RMS eşitleme (hedef 0,051255, alt sınır 0,0003; `raw_audio.py`,
`on_egitimli_denemeleri_server/ON_KAYIT.md`) → CNN14'ün log-Mel'i → CNN14.

Telefon sesin özetini de başlıklarda gönderir (`X-Sample-Rate`, `X-PCM-CRC32`, `X-PCM-Min`, `X-PCM-Max`,
`X-PCM-RMS`). Sunucu kendi çözdüğü sesle karşılaştırır; sonuç yanıtta ve log'da `pcm_check` alanındadır: `ok`
ya da uyuşmayan alanlar. Kaydın tamamı için ton ve süreklilik denetimi: `verify_raw_audio.py`.

### `GET /info`
Yüklü modeller (dosya özeti, iş parçacığı sayısı, hedef RMS) ve yapay gecikme ayarı. Uygulama her kayıtta
`run_<oturum>.json` dosyasına yazar.

## Metric Logging

Her `/predict` ve `/predict_raw` çağrısı `server_metrics.csv`'ye eklenir:

```
timestamp, request_bytes, inference_ms, total_handler_ms, prediction, confidence, sim_delay_ms,
endpoint, model, preprocess_ms, queue_ms, session, window_id, audio_rms, gain, pcm_min, pcm_max, dc_offset, pcm_check
```

- `session`, `window_id`: uygulama log'undaki `session_id` ve `window_index` ile eşleşir.
- `audio_rms` ve sonrası yalnızca ham ses yolunda doludur; `gain`, RMS eşitlemede uygulanan kazançtır.

- `total_handler_ms`: sunucunun isteği işleme süresi; yapay gecikme **dahil değildir**.
- `sim_delay_ms`: o isteğe gerçekte uygulanan (ölçülen) yapay gecikme; kapalıyken 0.
  Windows zamanlayıcısı nedeniyle hedef değerden ~15 ms'ye kadar uzun olabilir.

Dosya yoksa otomatik oluşturulur ve başlık satırı yazılır. Eski başlıklı bir dosya varsa silinmez; `server_metrics_<tarih>_eski.csv` adıyla saklanır
ve yeni dosya açılır.

Çıkarım tek işçili ayrı bir iş parçacığında, CSV yazımı başka bir iş parçacığında çalışır; `/ping` yanıtı
çıkarımı beklemez (ölçüm: `measure_ping_under_load.py`).

## Preprocessing — Edge ile Eşitlik

`/predict`, Android `TFLiteClassifier.classifyWithModel` ile aynı işlemi yapar:

- Beklenen mel shape: `(64, 30)`. Daha küçükse 0 ile padlenir, daha büyükse kırpılır.
- Normalizasyon: `(x − x_min) / (x_max − x_min)` (`norm_params.json`'dan).
- Model girişi: `(1, 64, 30, 1)` float32, HWC sırasıyla aynı bellek düzeni.
- TFLite Interpreter `num_threads=4` (Android tarafıyla aynı).

`train.py` veya `MelSpectrogramExtractor.kt`'deki preprocessing değişirse,
`server.py`'nin de eşzamanlı güncellenmesi gerekir; aksi halde Edge vs Cloud
karşılaştırması haksız olur.
