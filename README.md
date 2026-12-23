# EdgeAssistNoiseClassifier

Environmental sound classification on Android with three operating modes: **Edge** (on the device), **Cloud** (inference server) and **Adaptive** (rule-based choice between the two). This repository contains the application, the server, the training and analysis scripts, and the measurement logs.

**Authors:** Berkay Yavuz, Yusuf Özçevik

## System

- **Edge:** a compact CNN (286,090 parameters, 295 KB TFLite) on 64×30 Mel spectrograms of one-second windows; one window every 0.25 s.
- **Cloud:** raw audio is sent to a FastAPI server that runs CNN14, pre-trained on AudioSet and fine-tuned on UrbanSound8K. A second endpoint accepts Mel spectrograms and runs the on-device model.
- **Adaptive:** the first matching rule decides; otherwise the window goes to the server.

| Signal | Condition | Route |
|---|---|---|
| Round-trip time | > 150 ms | Edge |
| Battery level | < 25% | Edge |
| CPU pressure | > 80% | Cloud |

## Results

UrbanSound8K, official 10-fold cross-validation, window voting (mean ± standard deviation over the folds):

| Model | Accuracy (%) |
|---|---|
| On-device CNN | 72.9 ± 5.8 |
| Server CNN14 | 81.5 ± 4.0 |

Device measurements (Xiaomi Redmi 13C):

| | Edge | Cloud | Adaptive |
|---|---|---|---|
| Result age, good Wi-Fi, median / 95th percentile (ms) | 35 / 46 | 56 / 73 | 58 / 87 |
| Result age, degrading network, median / 95th percentile (ms) | 35 / 46 | 218 / 9,324 | 53 / 210 |
| Mean device power including the display (mW) | 1420 | 1611 | 1563 |

Edge mode is the fastest mode on an idle phone and draws the least power. Adaptive mode gives access to the more accurate server model and avoids the long delays of cloud-only operation when the network degrades. When the clips were replayed through a loudspeaker and recorded by the devices, accuracy fell to 40–57%, so the cross-validation values should not be expected in the field.

All results, including deviations from the measurement plan, are documented in [olcum_loglari/SONUCLAR.md](olcum_loglari/SONUCLAR.md) (in Turkish).

## Repository layout

| Path | Content |
|---|---|
| `app/` | Android application (Kotlin, Jetpack Compose, TFLite) |
| `server.py`, `raw_audio.py`, `cnn14_server.py` | Inference server and server model |
| `train.py`, `train_10fold_v2.py` | Training and cross-validation of the on-device model |
| `run_measurement.py`, `play_known_sounds.py` | Controlled device measurements |
| `analyze_*.py`, `compare_*.py`, `diagnose_field_drop.py` | Analysis scripts |
| `results_10fold_v2/`, `results_10fold_server/`, `results_10fold_server_rms/` | Cross-validation results |
| `olcum_loglari/` | Measurement logs, one folder per recording |
| `analiz_ciktilari/` | Tables and figures computed from the logs |
| `results_10fold/`, `analysis_output/`, `model_evaluation.md` | Results of the first version, superseded and kept for reference |

## Getting started

**Server** (Python 3.9 or later):

```bash
pip install -r requirements.txt
python server.py
curl http://localhost:8000/ping
```

The Mel endpoint works with the included `model.tflite`. The raw-audio endpoint also needs the fine-tuned CNN14 weights (320 MB), which are not in this repository; without them the server reports the endpoint as unavailable. Fine-tuning starts from the PANNs checkpoint `Cnn14_16k_mAP=0.438.pth` (Zenodo record 3987831); see the header of `cnn14_server.py`. Endpoints and settings are described in [README_SERVER.md](README_SERVER.md) (in Turkish). The server has no authentication and is meant for a trusted local network.

**Android application** (JDK 17, Android SDK 34, minimum SDK 26):

```bash
./gradlew :app:assembleDebug
```

Set `server_url` in the configuration file of the application to the address of the server (see README_SERVER.md). An emulator reaches the host at `http://10.0.2.2:8000`.

**Training** (place UrbanSound8K in `./UrbanSound8K/`):

```bash
python train_10fold_v2.py --fixed-epochs 30
```

**Measurements:** see [OLCUM_REHBERI.md](OLCUM_REHBERI.md) (in Turkish).

## What is not included

- UrbanSound8K, which has to be obtained from its authors.
- The raw audio recorded by the devices (about 2 GB) and the Mel features derived from it, because of the dataset licence, privacy and size. Analyses that need them cannot be repeated from this repository alone.
- System logs of the phone and internal planning notes that some documents and scripts mention.

Serial numbers, network addresses and local paths in the logs were replaced by placeholders such as `<phone-serial>`. The `git_commit` fields refer to the local development history, which is not published here.

## Licence

Developed for academic purposes. UrbanSound8K and the PANNs weights are subject to their own licences.
