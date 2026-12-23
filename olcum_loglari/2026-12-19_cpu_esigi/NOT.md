# 19 Aralık 2026 CPU eşiği kayıtları: okumadan önce

Bu üç kayıt sırasında telefonun ekranı kapandı (uyku süresi 60 sn). Ekran kapanınca uygulama arka plana düşüyor;
yaklaşık 5 sn içinde mikrofonu sessize alınıyor (rms tam 0) ve ağı kesiliyor (network_type NONE).

| Klasör | Yol | Ekran kapalı (sn) | Bozulan basamak |
|---|---|---|---|
| `edge_1797706251536` | Edge | 197–236 | 27'de 4 |
| `cloud_1797708072640` | Cloud + ham ses | 291–308, 524–543 | 27'de 2 |
| `cloud_1797709402182` | Cloud + Mel | 60–67, 77–282 | 27'de 14 |

- Ekran olayları: `telefon_gunlugu_ekran_olaylari.txt` (telefon günlüğünden süzülmüş satırlar), `ekran_olaylari.json`.
- Bu kayıtların `run.json` dosyalarında `phone_screen` alanı yok (denetim sonradan eklendi).
- `analyze_cpu_threshold.py` bozulan basamakları kendiliğinden ayıklar (rms 0 / ağ yok / başarısız cloud isteği).
- Cloud + Mel kaydı tek başına kullanılmamalı: çoğu düzeyde tek tekrar kaldı.

Ayrıntı ve ön sonuç: `olcum_loglari/SONUCLAR.md`, "7.2 ilk kayıtlar".
