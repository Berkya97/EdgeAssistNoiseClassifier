"""Bir ölçüm kaydını baştan sona yürütür (YAPILACAKLAR bölüm 7). Telefonda yalnızca mod seçilir, kayıt başlatılıp durdurulur.

    python run_measurement.py --scenario rtt_esigi --mode cloud --volume 70 --position "..." \
        --delays 0,25,50,75,100,150,200,300,400 --hold 12 --rest 4.5 --reps 3

Sıra: sunucu denetlenir, yapay gecikme sıfırlanır -> play_known_sounds.py telefonda kaydı bekler -> telefondaki mod
--mode ile aynı değilse çalma durdurulur -> çalma sürerken gecikme basamakları uygulanır -> kayıt durunca loglar çekilir.

Yapay CPU yükü (7.2) telefonda üretilir ve kayıt içinde bir programla değişir:

    python run_measurement.py --scenario cpu_esigi --mode cloud --cloud-path raw --volume 70 --position "..." \
        --load-levels 0,4,8,12,16,24,32,48 --hold 12 --rest 4.5 --reps 3

Program telefondaki ayar dosyasına yazılır (yalnızca cloud_path ve load alanları değişir; kurallar ve sunucu adresi aynen
kalır), uygulama kaydı başlatırken okur, kayıt görülür görülmez dosya eski haline döndürülür. Geçişlerin gerçekleştiği
anlar telefonun run_<oturum>.json dosyasından run.json'a (load_steps) kopyalanır.

Ekran: telefonun ekranı kapanınca uygulama arka plana düşer; birkaç saniye içinde mikrofonu sessize alınır (rms tam 0)
ve ağı kesilir (19 Aralık 2026 kayıtlarında görüldü). Bu yüzden ekran çalma bitmeden kapanabilecekse ölçüm başlamaz:
ya telefon şarjdayken ekranı açık tutan geliştirici ayarı açık olmalı (adb shell svc power stayon usb; geri almak için
... stayon false) ya da uyku süresi çalmadan uzun olmalı. Kayıt sırasında telefon yoklanmaz (ölçümü etkilemesin);
kayıt bitince ekran olayları ve bozulan satırlar (rms 0 / ağ yok) run.json'a (phone_screen) yazılır.

Çıktı: olcum_loglari/<tarih>_<senaryo>/<mod>_<oturum>/
    run.json                  cihaz, mod, gecikme planı, yük, modeller, çalma programı, ASYNC_PROBING
    program_*.csv/.json/.npz  çalma programı (play_known_sounds.py)
    olaylar.csv               gecikmenin değiştiği anlar (bilgisayar saati; analyze_logs.py --events)
    sunucu_log.csv            server_metrics.csv'den bu oturumun satırları (aynen)
    telefon/                  inference_log_<oturum>.csv (telefon logundan bu oturumun satırları, aynen),
                              run_<oturum>.json, session_summary_v2.csv

Gecikme basamakları: her tekrarda düzeylerin sırası rastgeledir (--delay-seed), böylece zamanla olan değişim (ısınma,
ağ) tek bir düzeye yüklenmez. İki basamak arasında gecikme --rest saniye sıfırlanır: cloud istekleri sırayla
işlendiğinden 4 pencere/sn'ye yetişemeyen düzeylerde kuyruk birikir ve bu arada boşalır. Her isteğe gerçekte
uygulanan gecikme sunucu logundadır (sim_delay_ms); analiz hedefi değil onu kullanır.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import numpy as np

import audio_processing_state as aps
import play_known_sounds as pks

BASE = Path(__file__).resolve().parent
SERVER = "http://127.0.0.1:8000"
METRICS = pks.PHONE_METRICS
CONFIG = METRICS.rsplit("/", 1)[0] + "/config/experiment_config.json"
NO_LOAD = {"threads": 0, "duty_percent": 100}


def get(path: str) -> dict:
    with urllib.request.urlopen(SERVER + path, timeout=5) as r:
        return json.load(r)


def adb_text(adb: list[str], cmd: str) -> str:
    return subprocess.run(adb + ["shell", cmd], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def screen_settings(adb: list[str]) -> dict:
    """Ekranın kendiliğinden kapanıp kapanmayacağını belirleyen ayarlar (salt okunur)."""
    v = adb_text(adb, "settings get system screen_off_timeout; settings get global stay_on_while_plugged_in; "
                      "dumpsys battery | grep -c 'powered: true'").split()
    num = [int(x) if x.lstrip("-").isdigit() else None for x in (v + [None, None, None])[:3]]
    return {"screen_off_timeout_ms": num[0], "stay_on_while_plugged_in": num[1], "power_sources": num[2],
            "stays_on": bool(num[1]) and bool(num[2])}


def power_state(adb: list[str]) -> dict:
    """Pil durumu ve tüketimi etkileyen ayarlar (salt okunur). Pil ölçümünde (--battery) kayıttan önce ve sonra okunur."""
    keys = ("system screen_brightness", "system screen_brightness_mode", "system screen_off_timeout", "global wifi_on",
            "global bluetooth_on", "global mobile_data", "global airplane_mode_on", "global low_power")
    t = adb_text(adb, "dumpsys battery; echo ==AYAR==; " + "; ".join(f"settings get {k}" for k in keys))
    bat, _, rest = t.partition("==AYAR==")
    f = {}
    for line in bat.splitlines():
        k, sep, v = line.strip().partition(": ")
        if sep:
            f[k] = v.strip()
    num = lambda k: int(f[k]) if f.get(k, "").lstrip("-").isdigit() else None  # noqa: E731
    vals = [x.strip() for x in rest.strip().splitlines()]
    sources = [k.split()[0] for k in f if k.endswith("powered") and f[k] == "true"]
    return {"at_pc_ms": round(pks.wall_ms()), "powered_by": sources, "unplugged": bool(f) and not sources, "level": num("level"),
            "status": num("status"), "temperature_c": (num("temperature") or 0) / 10 if num("temperature") is not None else None,
            "voltage_mv": num("voltage"), "charge_counter_uah": num("Charge counter"),
            "settings": {k.split()[1]: (int(v) if v.lstrip("-").isdigit() else v) for k, v in zip(keys, vals)}}


def screen_events(adb: list[str], t0_ms: int, t1_ms: int) -> list:
    """Telefonun olay günlüğünden kayıt sırasındaki ekran açılma / kapanma anları (telefon saati, ms)."""
    out = []
    for line in adb_text(adb, "logcat -b events -d -v epoch -s screen_toggled:I").splitlines():
        f = line.split()
        if len(f) >= 2 and f[-2] == "screen_toggled:" and f[-1] in ("0", "1"):
            try:
                t = int(float(f[0]) * 1000)
            except ValueError:
                continue
            if t0_ms - 5000 <= t <= t1_ms + 5000:
                out.append({"timestamp": t, "offset_s": round((t - t0_ms) / 1000, 1), "screen_on": f[-1] == "1"})
    return out


def disturbed_rows(log: Path, session_ms: int) -> dict:
    """Mikrofonu sessize alınmış (rms tam 0) ya da ağı olmayan (network_type NONE) satırlar: uygulama arka plana düşmüş."""
    n = n_rms = n_net = 0
    first = last = None
    with open(log, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            n += 1
            z = row.get("rms") not in (None, "") and float(row["rms"]) == 0.0
            x = row.get("network_type") == "NONE"
            n_rms += z
            n_net += x
            if z or x:
                t = round((float(row["timestamp"]) - session_ms) / 1000, 1)
                first, last = (t if first is None else first), t
    return {"rows": n, "rms_zero_rows": n_rms, "network_none_rows": n_net, "first_s": first, "last_s": last}


def audio_state(adb: list[str], phone_run: dict) -> dict:
    """Telefonun ses kaynağı: uygulamanın istediği, Android'in kayda geçirdiği ve cihazın bildirdiği destek.

    Uygulama UNPROCESSED ister ve yalnızca AudioRecord kurulamazsa MIC'e düşer; cihaz bu kaynağı desteklemiyorsa
    Android aynı adı korur ama kaynak varsayılan mikrofon ayarı gibi davranır. Bu yüzden destek bayrağı ayrıca yazılır.
    """
    sup = adb_text(adb, "cmd overlay lookup android android:bool/config_supportAudioSourceUnprocessed").strip().lower()
    rec = [x.strip() for x in adb_text(adb, "dumpsys audio | grep -E 'rec (update|stop).*com.edgeassist.noiseclassifier' | tail -2").split("\n") if x.strip()]
    pre = [x.strip() for x in adb_text(adb, "sed -n '/<preprocess>/,/<\\/preprocess>/p' /vendor/etc/audio_effects.xml | grep -E '<stream|<apply'").split("\n")
           if x.strip()]
    return {"requested_source": phone_run.get("audio", {}).get("source"), "sample_rate": phone_run.get("audio", {}).get("sample_rate"),
            "device_declares_unprocessed_support": {"true": True, "false": False}.get(sup),
            "framework_record_log": rec, "framework_preprocess_config": pre,
            "app_attached_effects": "yok (uygulama NoiseSuppressor / AutomaticGainControl / AcousticEchoCanceler eklemiyor)"}


def read_phone_config(adb: list[str]) -> bytes:
    data = subprocess.run(adb + ["exec-out", f"cat {CONFIG}"], capture_output=True).stdout
    json.loads(data)                                    # okunamıyorsa burada dursun
    return data


def write_phone_config(adb: list[str], data: bytes) -> None:
    """Var olan dosyanın içine yazar (dosya uygulamanın kalır) ve telefondaki özetle doğrular."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as f:
        f.write(data)
    try:
        tmp = "/data/local/tmp/edgeassist_config.json"
        subprocess.run(adb + ["push", f.name, tmp], check=True, capture_output=True)
        there = adb_text(adb, f"cat {tmp} > {CONFIG}; rm {tmp}; sha256sum {CONFIG}").split()
        if not there or there[0] != hashlib.sha256(data).hexdigest():
            raise SystemExit("Ayar dosyası telefona yazılamadı (özet tutmuyor)")
    finally:
        os.unlink(f.name)


def load_schedule(levels: str, duty: int, hold: float, rest: float, reps: int, seed: int, order: str, lead: float):
    """Düzeyler 'iş parçacığı' ya da 'iş parçacığı@doluluk' (ör. 8@50). Döner: sıra [[n, doluluk], ...] ve ayar dosyası basamakları.

    Basamak sırası: baştaki yüksüz bekleme (index 0), sonra her düzey için yük (index 1 + 2k) ve yüksüz ara (index 2 + 2k).
    """
    parsed = [(int(v.split("@")[0]), int(v.split("@")[1]) if "@" in v else duty) for v in levels.split(",")]
    for n, d in parsed:
        if not (0 <= n <= 64 and 1 <= d <= 100):
            raise SystemExit(f"--load-levels: {n}@{d} sınır dışı (0–64 iş parçacığı, %1–100)")
    rng = np.random.default_rng(seed)
    seq = [parsed[i] for _ in range(reps) for i in (rng.permutation(len(parsed)) if order == "random" else range(len(parsed)))]
    steps = [{**NO_LOAD, "seconds": float(lead)}]
    for n, d in seq:
        steps += [{"threads": n, "duty_percent": d, "seconds": float(hold)}, {**NO_LOAD, "seconds": float(rest)}]
    return [[n, d] for n, d in seq], steps


def set_delay(ms: float, events: list, note: str, jitter: float = 0.0) -> None:
    get(f"/netem?delay_ms={ms}&jitter_ms={jitter}")
    events.append([round(pks.wall_ms()), "netem_delay_ms", f"{ms:g}", note])
    if jitter:
        events.append([round(pks.wall_ms()), "netem_jitter_ms", f"{jitter:g}", note])


OUTAGE = "kesinti"


def net_profile(text: str, outage_ms: float) -> list[dict]:
    """Ağ profili: virgülle ayrılmış 'düzey[+oynama]:saniye' bölümleri; düzey ms ya da 'kesinti'.

    Örnek: 0:30,50:15,125+40:30,kesinti:30,0:45. Gecikme sunucunun yanıtına eklenir (/netem); 'kesinti' bölümünde yanıt
    outage_ms kadar bekletilir: telefonun isteği (5 sn) ve pingi (2 sn) zaman aşımına uğrar, yani sunucu yanıt vermiyor gibidir.
    """
    out = []
    for part in text.split(","):
        level, _, seconds = part.strip().partition(":")
        try:
            sec = float(seconds)
            if level == OUTAGE:
                seg = {"label": OUTAGE, "delay_ms": float(outage_ms), "jitter_ms": 0.0, "seconds": sec, "outage": True}
            else:
                d, _, j = level.partition("+")
                seg = {"label": level, "delay_ms": float(d), "jitter_ms": float(j or 0), "seconds": sec, "outage": False}
        except ValueError:
            raise SystemExit(f"--net-profile: '{part}' okunamadı (düzey[+oynama]:saniye ya da {OUTAGE}:saniye)")
        if not (sec > 0 and 0 <= seg["delay_ms"] <= 60000 and 0 <= seg["jitter_ms"] <= 1000):
            raise SystemExit(f"--net-profile: '{part}' sınır dışı")
        out.append(seg)
    return out


def delay_plan(levels: list[float], reps: int, seed: int) -> list[float]:
    rng = np.random.default_rng(seed)
    return [float(v) for _ in range(reps) for v in rng.permutation(levels)]


def wait_until(t: float, alive) -> bool:
    while time.time() < t:
        if not alive():
            return False
        time.sleep(min(0.05, max(t - time.time(), 0)))
    return True


def extract(src: Path, dst: Path, column: str, session: str) -> int:
    """Başlığı ve verilen oturumun satırlarını metin olarak aynen kopyalar."""
    lines = src.read_text(encoding="utf-8").splitlines()
    k = lines[0].split(",").index(column)
    rows = [s for s in lines[1:] if len(v := s.split(",")) > k and v[k] == session]
    dst.write_text("\n".join([lines[0]] + rows) + "\n", encoding="utf-8")
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--mode", required=True, choices=["edge", "cloud", "adaptive"], help="telefonda seçilmesi gereken mod")
    ap.add_argument("--volume", type=int, required=True)
    ap.add_argument("--position", required=True)
    ap.add_argument("--fold", type=int, default=10, help="çalınacak kat (ön denemeler için 9; ölçümler 10)")
    ap.add_argument("--per-class", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--cloud-path", choices=["raw", "mel"], help="cloud yolu; telefondaki ayar dosyasına yazılır (verilmezse dosyadaki kalır)")
    ap.add_argument("--load-levels", default="", help="yapay yük düzeyleri: iş parçacığı sayıları, isteğe bağlı @doluluk (ör. 0,4,8@50,16)")
    ap.add_argument("--load-duty", type=int, default=100, help="@ verilmeyen düzeylerin doluluğu (%%)")
    ap.add_argument("--load-order", choices=["random", "given"], default="random", help="her tekrarda düzey sırası")
    ap.add_argument("--load-seed", type=int, default=1)
    ap.add_argument("--load-lead", type=float, default=10.0, help="ilk yük basamağından önce yüksüz süre, sn (kayıt başından)")
    ap.add_argument("--ignore-screen-timeout", action="store_true",
                    help="ekran çalma bitmeden kapanabilecek olsa da başla (ekranı elle açık tutacaksan)")
    ap.add_argument("--clear-phone-load", action="store_true", help="telefondaki ayar dosyasında kalmış yapay yükü kaldır ve devam et")
    ap.add_argument("--delays", default="", help="yapay gecikme düzeyleri, ms (virgülle); boşsa gecikme 0")
    ap.add_argument("--hold", type=float, default=12.0, help="her basamağın süresi, sn")
    ap.add_argument("--rest", type=float, default=4.5, help="basamaklar arası sıfır gecikme, sn")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--delay-seed", type=int, default=1)
    ap.add_argument("--net-profile", default="", help="ağ profili: 'düzey[+oynama]:saniye' bölümleri, düzey ms ya da 'kesinti' "
                                                      "(ör. 0:30,50:15,125+40:30,kesinti:30,0:45); ilk kayıtla başlar")
    ap.add_argument("--net-cycles", type=int, default=3, help="profilin kaç kez yineleneceği")
    ap.add_argument("--outage-ms", type=float, default=10000.0, help="'kesinti' bölümünde yanıtın bekletildiği süre, ms")
    ap.add_argument("--async-probing", choices=["on", "off"],
                    help="RTT ölçümünün yeri; telefondaki ayar dosyasına yazılır (on: arka planda, varsayılan; off: karar anında)")
    ap.add_argument("--note", default="")
    ap.add_argument("--root", type=Path, default=BASE / "olcum_loglari")
    ap.add_argument("--dry-run", metavar="OTURUM", help="sessiz deneme: kaydı bekleme, telefondaki bu eski oturumu kullan")
    ap.add_argument("--calibration", action="store_true", help="kayıtlar yerine kalibrasyon sinyalini çal (Cloud modu ve --dump-dir gerekir)")
    ap.add_argument("--speaker-file", type=Path, help="harici hoparlör bilgisi (JSON); run.json'a yazılır")
    ap.add_argument("--tv-volume", type=int, help="TV'nin ses düzeyi sayısı (hoparlör dosyasındakinin yerine geçer)")
    ap.add_argument("--dump-dir", type=Path, help="sunucunun --dump-dir klasörü; oturumun ham sesi ölçüm klasörüne (ses/) taşınır")
    ap.add_argument("--server-url", help="telefonun bu kayıtta kullanacağı sunucu adresi (ör. mobil veri için dış adres); "
                                         "ayar dosyasına yazılır, kayıt görülünce eski adres geri gelir. Betik sunucuyla yine 127.0.0.1 üzerinden konuşur")
    ap.add_argument("--serial", help="adb seri numarası (birden çok telefon bağlıysa; yoksa USB'deki tek cihaz); "
                                     "kablosuz adb için adres:port (ör. 192.168.1.101:5555)")
    ap.add_argument("--battery", action="store_true",
                    help="pil ölçümü: telefon şarjda olmamalı (kablosuz adb gerekir); takılıysa ya da pil tasarrufu açıksa başlamaz")
    a = ap.parse_args()
    if a.dump_dir and a.mode == "cloud" and a.cloud_path == "mel":
        ap.error("--dump-dir: Mel yolunda telefon ham ses göndermez, sunucu ses saklamaz; bu seçeneği verme")
    if a.calibration and (a.mode != "cloud" or a.delays or (a.dump_dir is None and not a.dry_run)):
        ap.error("--calibration: --mode cloud, gecikmesiz ve --dump-dir ile kullanılır (telefonun sesi kaydedilmeli)")
    if a.load_levels and (a.delays or a.calibration):
        ap.error("--load-levels: --delays ya da --calibration ile birlikte kullanılmaz")
    if a.net_profile and (a.delays or a.load_levels or a.calibration or a.mode == "edge"):
        ap.error("--net-profile: --delays, --load-levels, --calibration ya da --mode edge ile birlikte kullanılmaz")
    profile = net_profile(a.net_profile, a.outage_ms) if a.net_profile else []
    net_plan = [(c, i, seg) for c in range(a.net_cycles) for i, seg in enumerate(profile)]
    if a.server_url and not re.match(r"^https?://[^/\s]+$", a.server_url.rstrip("/")):
        ap.error("--server-url: 'http://adres:port' biçiminde olmalı (yol olmadan)")
    if a.speaker_file:
        pks.load_speaker(a.speaker_file, a.tv_volume, strict=not a.dry_run)      # eksik alan varsa çalmadan dur

    adb = [pks.find_adb()] + (["-s", a.serial] if a.serial else ["-d"])
    power_before = power_state(adb)                         # pil durumu ve parlaklık, kayıttan önce (salt okunur)
    if a.battery and not a.dry_run:
        if not power_before["unplugged"]:
            raise SystemExit(f"DURDU: pil ölçümü için telefon şarjda olmamalı (güç kaynağı: {', '.join(power_before['powered_by']) or 'okunamadı'}). "
                             "USB'yi çıkar, kablosuz adb ile bağlan (--serial adres:port).")
        if power_before["settings"].get("low_power") == 1:
            raise SystemExit("DURDU: telefonda pil tasarrufu açık; tüketimi ve uygulamanın davranışını değiştirir.")
        if power_before["settings"].get("screen_brightness_mode") != 0:
            raise SystemExit("DURDU: telefonda otomatik parlaklık açık; pil ölçümünde parlaklık sabit olmalı.")
    processing = aps.state()                                # bilgisayarın çıkışındaki ses işleme (salt okunur), çalmadan önce
    info = get("/info")
    if info["raw_model"] is None:
        raise SystemExit(f"Sunucuda ham ses modeli yüklü değil: {info['raw_model_error']}")
    events: list = []
    set_delay(0, events, "başlangıç")

    plan = delay_plan([float(v) for v in a.delays.split(",")], a.reps, a.delay_seed) if a.delays else []

    # Telefondaki ayar dosyası: yalnızca cloud_path, load, async_probing ve (--server-url verilirse) server_url değişebilir; kurallar aynen kalır.
    cfg_before = read_phone_config(adb)
    want = json.loads(cfg_before)
    if a.server_url:
        want["server_url"] = a.server_url.rstrip("/")
    load_seq, load_steps_cfg = [], []
    if a.cloud_path:
        want["cloud_path"] = a.cloud_path
    # async_probing: dosyada alan yoksa açık. Önceki bir ölçümden kapalı kalmışsa fark edilmeden sürmesin.
    if a.async_probing == "off":
        want["async_probing"] = False
    elif a.async_probing == "on":
        want.pop("async_probing", None)
    elif want.get("async_probing") is False:
        raise SystemExit("Telefondaki ayar dosyasında async_probing kapalı. Bu ölçüm için --async-probing on ya da off ver.")
    want_async = want.get("async_probing", True)
    if a.load_levels:
        load_seq, load_steps_cfg = load_schedule(a.load_levels, a.load_duty, a.hold, a.rest, a.reps, a.load_seed, a.load_order, a.load_lead)
        want["load"] = {**NO_LOAD, "schedule": load_steps_cfg}
    elif want["load"] != NO_LOAD:
        if not a.clear_phone_load:
            raise SystemExit(f"Telefondaki ayar dosyasında yapay yük var ({json.dumps(want['load'])[:120]}). Yüksüz ölçüm için "
                             "--clear-phone-load ver; yük isteniyorsa --load-levels kullan.")
        want["load"] = dict(NO_LOAD)
    cfg_new = (json.dumps(want, ensure_ascii=False, indent=2) + "\n").encode("utf-8") if want != json.loads(cfg_before) else None
    # Geri yüklenecek hal: yapay yük kalıcı olmasın (--clear-phone-load ile kaldırılan yük geri gelmez).
    keep = json.loads(cfg_before)
    if keep["load"] != NO_LOAD and a.clear_phone_load:
        keep["load"] = dict(NO_LOAD)
    cfg_restore = cfg_before if keep == json.loads(cfg_before) else (json.dumps(keep, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    cfg_state = {"written": False, "restored": False}

    def restore_config() -> None:
        if cfg_state["written"] and not cfg_state["restored"]:
            write_phone_config(adb, cfg_restore)
            cfg_state["restored"] = True
    if a.calibration:
        import calibration_signal as cal
        audio, prog_events, _ = cal.build(pks.reference_noise(), pks.REF_LABEL)
    else:
        clips = pks.choose_clips(a.fold, a.per_class, a.seed)
        audio, prog_events, _ = pks.build_program(clips, a.fold, 1.5, -3.0, a.repeat)
    first = next(e["start"] for e in prog_events if e["label"] != pks.REF_LABEL) / pks.SR
    last = max(e["end"] for e in prog_events if e["label"] != pks.REF_LABEL) / pks.SR
    need = len(plan) * (a.hold + a.rest)
    print(f"Çalma {len(audio) / pks.SR / 60:.1f} dk; gecikme planı {len(plan)} basamak, {need / 60:.1f} dk", flush=True)
    screen = screen_settings(adb)
    play_s = len(audio) / pks.SR
    if not a.dry_run and not screen["stays_on"] and (screen["screen_off_timeout_ms"] or 0) / 1000 < play_s + 60:
        msg = (f"telefonun ekranı {(screen['screen_off_timeout_ms'] or 0) / 1000:.0f} sn'de kapanıyor, çalma {play_s:.0f} sn sürüyor. Ekran kapanınca "
               "uygulamanın mikrofonu sessize alınır ve ağı kesilir.")
        if not a.ignore_screen_timeout:
            if a.battery:
                raise SystemExit("DURDU: " + msg + " Pil ölçümünde telefon şarjda değil: telefonda uyku süresini çalmadan uzun "
                                 "yap; ekranı uygulama açık tutuyorsa --ignore-screen-timeout ver.")
            raise SystemExit("DURDU: " + msg + " Telefon USB'deyken ekranı açık tutmak için: adb shell svc power stayon usb "
                             "(geri almak için: adb shell svc power stayon false); ya da telefonda uyku süresini uzat. "
                             "Ekranı elle açık tutacaksan --ignore-screen-timeout ver.")
        print("UYARI: " + msg + " (--ignore-screen-timeout verildi)", flush=True)
    if need > last - first:
        raise SystemExit(f"Gecikme planı ({need:.0f} sn) kayıtların çaldığı süreye ({last - first:.0f} sn) sığmıyor")
    need_net = a.net_cycles * sum(seg["seconds"] for seg in profile)
    if profile:
        print(f"Ağ profili {len(profile)} bölüm x {a.net_cycles} döngü, {need_net / 60:.1f} dk (ilk kayıtla başlar); "
              f"kayıtların çaldığı süre {(last - first) / 60:.1f} dk", flush=True)
        if need_net > last - first:
            raise SystemExit(f"Ağ profili ({need_net:.0f} sn) kayıtların çaldığı süreye ({last - first:.0f} sn) sığmıyor")
    if load_seq:
        need_load = sum(s["seconds"] for s in load_steps_cfg)       # program kayıtla başlar, çalma birkaç saniye sonra
        print(f"Yük programı {len(load_seq)} düzey basamağı, {need_load / 60:.1f} dk (ilk basamak kaydın {a.load_lead:g}. saniyesinde)", flush=True)
        if need_load > last:
            raise SystemExit(f"Yük programı ({need_load:.0f} sn) kayıtların çaldığı süreye ({last:.0f} sn) sığmıyor")
    del audio

    tmp = a.root / f"{datetime.now():%Y-%m-%d}_{a.scenario}" / f"{a.mode}_bekliyor_{datetime.now():%H%M%S}"
    tmp.mkdir(parents=True)
    cmd = [sys.executable, "-W", "ignore", "-u", str(BASE / "play_known_sounds.py"), "--out", str(tmp), "--volume", str(a.volume),
           "--position", a.position, "--per-class", str(a.per_class), "--seed", str(a.seed), "--repeat", str(a.repeat),
           "--fold", str(a.fold), "--note", f"{a.scenario} / {a.mode}"]
    cmd += ["--calibration"] if a.calibration else []
    cmd += ["--speaker-file", str(a.speaker_file)] if a.speaker_file else []
    cmd += ["--tv-volume", str(a.tv_volume)] if a.tv_volume is not None else []
    cmd += ["--serial", a.serial] if a.serial else []
    cmd += ["--silent-test"] if a.dry_run else ["--wait-recording"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    run_file = f"run_{a.dry_run}.json" if a.dry_run else None
    t_seen = time.time()
    try:
        if cfg_new is not None:
            write_phone_config(adb, cfg_new)            # uygulama dosyayı kayıt başlarken okur
            cfg_state["written"] = True
            print("Telefondaki ayar dosyası bu kayıt için yazıldı (kayıt görülünce eski haline dönecek).", flush=True)
        for line in p.stdout:
            print(line.rstrip(), flush=True)
            if line.startswith("Kayıt görüldü: "):
                run_file = line.split(": ", 1)[1].strip()
                t_seen = time.time()
                started = json.loads(adb_text(adb, f"cat {METRICS}/{run_file}"))
                restore_config()                        # ayar okundu; sonraki kayıtlara taşınmasın
                mode = started["mode"]
                if mode != a.mode:
                    p.terminate()
                    print(f"DURDU: telefonda '{mode}' modu seçili, '{a.mode}' bekleniyordu. Kaydı durdurup modu değiştir.")
                    return 2
                keys = ("load",) if a.mode == "edge" else ("cloud_path", "load")      # Edge modunda cloud yolu kullanılmaz
                used = {k: started["config"].get(k) for k in keys}
                if used != {k: want[k] for k in keys}:
                    p.terminate()
                    print(f"DURDU: uygulama beklenen ayarla başlamadı (cloud_path / load: {json.dumps(used)[:200]}). Kaydı durdur.")
                    return 5
                if started.get("async_probing") is not want_async:
                    p.terminate()
                    print(f"DURDU: uygulama async_probing={started.get('async_probing')} ile başladı, {want_async} bekleniyordu. Kaydı durdur.")
                    return 5
            if line.startswith(("Çalıyor", "Sessiz deneme")):
                break
        t = time.time() + first
        alive = lambda: p.poll() is None  # noqa: E731
        if not a.dry_run:
            # Kayıt başlar başlamaz durdurulup yeniden başlatıldıysa (ör. çift dokunma) yeni kayıt bu ölçümün ayarıyla
            # başlamaz ve loglar yanlış oturumdan çekilir: çalmayı kes. İki bakış da ilk basamaktan önce yapılır.
            for after in (3.5, 7.0):
                wait_until(t_seen + after, alive)
                if alive() and "end_timestamp" in json.loads(adb_text(adb, f"cat {METRICS}/{run_file}") or "{}"):
                    p.terminate()
                    print("DURDU: kayıt başladıktan birkaç saniye sonra durdurulmuş (çift dokunma olabilir). Telefonda süren kayıt "
                          "varsa durdur; ölçüm yeniden başlatılmalı.")
                    return 6
        if a.dump_dir and a.mode == "cloud" and not a.dry_run:          # ham ses gerçekten kaydediliyor mu: referans gürültüden sonra bak
            wait_until(time.time() + 8.0, alive)
            if alive() and not (a.dump_dir / f"{run_file[len('run_'):-len('.json')]}.pcm").exists():
                p.terminate()
                print(f"DURDU: {a.dump_dir} içinde bu oturumun sesi yok. Sunucu --dump-dir {a.dump_dir} ile başlatılmalı; "
                      "telefonda kaydı durdur.")
                return 3
        for i, ms in enumerate(plan):
            if not wait_until(t, alive):
                break
            set_delay(ms, events, f"basamak {i + 1}/{len(plan)}")
            if not wait_until(t + a.hold, alive):
                break
            set_delay(0, events, "ara")
            t += a.hold + a.rest
        for c, i, seg in net_plan:                      # ağ profili: bölümler art arda, araya sıfırlama girmeden
            if not wait_until(t, alive):
                break
            note = f"döngü {c + 1}/{a.net_cycles}, bölüm {i + 1}/{len(profile)}"
            events.append([round(pks.wall_ms()), "net_segment", seg["label"], note])
            set_delay(seg["delay_ms"], events, note, seg["jitter_ms"])
            t += seg["seconds"]
        if net_plan and wait_until(t, alive):
            events.append([round(pks.wall_ms()), "net_segment", "son", "profil bitti"])
            set_delay(0, events, "profil bitti")
        for line in p.stdout:
            print(line.rstrip(), flush=True)
        if p.wait() != 0:
            print("DURDU: çalma betiği hatayla bitti.")
            return 1
    finally:
        if p.poll() is None:
            p.terminate()
        set_delay(0, events, "bitiş")
        restore_config()

    session = run_file[len("run_"):-len(".json")]
    print("Son hışırtı çaldı: telefonda kaydı durdur.", flush=True)
    t_end = time.time() + 900
    while True:
        phone_run = json.loads(adb_text(adb, f"cat {METRICS}/{run_file}") or "{}")
        if "end_timestamp" in phone_run:
            break
        if time.time() > t_end:
            print("DURDU: 15 dakikada kayıt durdurulmadı; loglar çekilmedi.")
            return 1
        time.sleep(2)
    time.sleep(2)                                       # son satırlar diske yazılsın

    out = tmp.with_name(f"{a.mode}_{session}")
    tmp.rename(out)
    tel = out / "telefon"
    tel.mkdir()
    full = tel / "_tam_log.csv"
    for src, dst in ((phone_run["inference_log"], full), (run_file, tel / run_file), ("session_summary_v2.csv", tel / "session_summary_v2.csv")):
        subprocess.run(adb + ["pull", f"{METRICS}/{src}", str(dst)], check=True, capture_output=True)
        there = adb_text(adb, f"sha256sum {METRICS}/{src}").split()[0]
        if hashlib.sha256(dst.read_bytes()).hexdigest() != there:
            raise SystemExit(f"{src}: telefondaki dosyayla aynı değil")
    n_phone = extract(full, tel / f"inference_log_{session}.csv", "session_id", session)
    full.unlink()                                       # satırların hepsi telefonda ve oturum dosyalarında duruyor
    n_server = extract(BASE / "server_metrics.csv", out / "sunucu_log.csv", "session", session)
    with open(out / "olaylar.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp_ms", "event", "value", "note"])
        w.writerows(events)
    raw_audio = None
    if a.dump_dir:
        time.sleep(1.0)                                 # sunucunun son yazmaları bitsin
        src = a.dump_dir / f"{session}.pcm"
        if src.exists() and not a.dry_run:
            (out / "ses").mkdir()
            for ext in (".pcm", ".csv"):
                shutil.move(str(a.dump_dir / f"{session}{ext}"), str(out / "ses" / f"{session}{ext}"))
            n_dump = (out / "ses" / f"{session}.pcm").stat().st_size // 32000
            raw_audio = {"dir": "ses", "windows": int(n_dump), "format": "16 kHz, 16 bit, tek kanal; pencereler art arda (32 000 bayt)"}
        elif a.mode != "edge" and not a.dry_run:
            print(f"UYARI: {a.dump_dir} içinde bu oturumun ham sesi yok")
    props = adb_text(adb, "getprop ro.product.marketname; getprop ro.soc.model; getprop ro.build.id; "
                          "dumpsys battery | grep -E 'AC powered|USB powered|level'; settings get system screen_brightness; "
                          "settings get system screen_brightness_mode").split("\n")
    power_after = power_state(adb)
    program = next(out.glob("program_*.json"))
    bad = disturbed_rows(tel / f"inference_log_{session}.csv", int(session))
    screen = {**screen, "events": screen_events(adb, int(session), int(phone_run["end_timestamp"])), "disturbed": bad,
              "disturbed_before_playback_end": bool(bad["first_s"] is not None and bad["first_s"] < last + 10)}
    diff = aps.changed(processing, aps.state())
    processing = {**aps.public(processing), "unchanged_during_measurement": not diff, "changed_during_measurement": diff}
    if diff:
        print(f"UYARI: bilgisayarın ses işleme ayarları ölçüm sırasında değişti: {', '.join(diff[:6])}")
    run = {
        "scenario": a.scenario, "mode": phone_run["mode"], "session_id": int(session), "note": a.note, "dry_run": bool(a.dry_run),
        "device": {**phone_run["device"], "market_name": props[0], "soc": props[1], "build": props[2],
                   "adb_serial": a.serial or adb_text(adb, "getprop ro.serialno").strip()},
        "phone_state_after": [s.strip() for s in props[3:] if s.strip()],
        "battery_run": bool(a.battery),
        "phone_power": {"before": power_before, "after": power_after,
                        "unplugged_before_and_after": power_before["unplugged"] and power_after["unplugged"],
                        "settings_unchanged": power_before["settings"] == power_after["settings"]},
        "phone_screen": screen,
        "audio": audio_state(adb, phone_run),
        "calibration": bool(a.calibration),
        "speaker": json.loads(program.read_text(encoding="utf-8")).get("speaker"),
        "playback_device": json.loads(program.read_text(encoding="utf-8"))["playback"].get("device"),
        "playback_processing": processing,
        "playback_complete": not (json.loads(program.read_text(encoding="utf-8"))["playback"].get("ended_early")
                                  or json.loads(program.read_text(encoding="utf-8"))["playback"].get("interrupted")),
        "raw_audio": raw_audio,
        "async_probing": phone_run["async_probing"], "load": phone_run["config"]["load"],
        "config": phone_run["config"], "rules_id": phone_run["rules_id"], "phone_model_sha256": phone_run["phone_model_sha256"],
        "server": info, "server_url": want.get("server_url"),
        "delay_plan": {"levels_ms": a.delays, "hold_s": a.hold, "rest_s": a.rest, "reps": a.reps, "seed": a.delay_seed, "order_ms": plan},
        "net_profile": {"profile": a.net_profile, "cycles": a.net_cycles, "outage_ms": a.outage_ms, "segments": profile,
                        "cycle_s": sum(seg["seconds"] for seg in profile), "starts": "ilk kaydın çalmaya başladığı an",
                        "outage": "sunucu yanıtı outage_ms bekletir; telefonun isteği ve pingi zaman aşımına uğrar",
                        "complete": sum(1 for e in events if e[1] == "net_segment") == len(net_plan) + 1}
        if profile else None,
        "load_plan": {"levels": a.load_levels, "default_duty_percent": a.load_duty, "hold_s": a.hold, "rest_s": a.rest, "reps": a.reps,
                      "seed": a.load_seed, "order_mode": a.load_order, "lead_s": a.load_lead, "order_threads_duty": load_seq,
                      "step_index": "0: baştaki yüksüz bekleme; 1 + 2k: k. düzey; 2 + 2k: ardından yüksüz ara; son: sabit düzey (yüksüz)"}
        if load_seq else None,
        "load_steps": phone_run.get("load_steps"),
        "load_complete": (len(phone_run.get("load_steps") or []) == 2 * len(load_seq) + 2) if load_seq else None,
        "phone_config": {"written_for_this_run": cfg_state["written"], "restored": cfg_state["restored"],
                         "sha256_before": hashlib.sha256(cfg_before).hexdigest(),
                         "sha256_after": hashlib.sha256(read_phone_config(adb)).hexdigest()},
        "program": program.name.replace(".json", ".csv"), "program_info": {k: v for k, v in json.loads(program.read_text(encoding="utf-8")).items()
                                                                           if k in ("seed", "fold", "per_class", "repeat", "volume", "position", "clock_offset_ms", "audio_sha256")},
        "phone_rows": n_phone, "server_rows": n_server, "command": sys.argv[1:],
        "git_commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=BASE, capture_output=True, text=True).stdout.strip(),
        "git_dirty": bool(subprocess.run(["git", "status", "--porcelain", "-uno"], cwd=BASE, capture_output=True, text=True).stdout.strip()),
    }
    (out / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if a.battery and not run["phone_power"]["unplugged_before_and_after"]:
        print("UYARI: pil ölçümü kaydının sonunda telefon şarjda görünüyor; bu kayıt tüketim hesabına alınmamalı.")
    if a.battery and not run["phone_power"]["settings_unchanged"]:
        print(f"UYARI: kayıt sırasında telefon ayarı değişti: önce {power_before['settings']}, sonra {power_after['settings']}")
    if n_phone != phone_run["windows"]:
        print(f"UYARI: telefon {phone_run['windows']} pencere saydı, logda {n_phone} satır var")
    if run["load_complete"] is False:
        print(f"EKSİK: yük programı tamamlanmadı ({len(phone_run.get('load_steps') or [])} / {2 * len(load_seq) + 2} geçiş); "
              f"loglar {out} içinde ama bu kayıt yinelenmeli.")
        return 4
    if not run["playback_complete"]:
        print(f"EKSİK: çalma tamamlanmadı; loglar {out} içinde ama bu kayıt yinelenmeli.")
        return 4
    if run["net_profile"] and not run["net_profile"]["complete"]:
        print(f"EKSİK: ağ profili tamamlanmadı; loglar {out} içinde ama bu kayıt yinelenmeli.")
        return 4
    if screen["disturbed_before_playback_end"]:
        print(f"EKSİK: çalma sürerken uygulama arka plana düşmüş (ekran kapanmış olabilir): {bad['rms_zero_rows']} satırda mikrofon "
              f"sessiz, {bad['network_none_rows']} satırda ağ yok ({bad['first_s']}–{bad['last_s']}. sn). Loglar {out} içinde; "
              "etkilenen bölüm analizde ayıklanır, gerekiyorsa kayıt yinelenmeli.")
        return 4
    print(f"TAMAM: {out} | telefon {n_phone} satır, sunucu {n_server} satır")
    return 0


if __name__ == "__main__":
    sys.exit(main())
