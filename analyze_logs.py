#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
analyze_logs.py — Uygulama loglarının analizi (inference_log_*.csv)
=========================================================================================

Girdi
    Bir ya da daha fazla inference_log_*.csv. İsteğe bağlı olarak:
      --summary         session_summary_v2.csv (oturum sınırları ve çapraz kontrol için)
      --server-metrics  server_metrics.csv (sunucu süreleri, yapay gecikme, saat farkı tahmini)
      --events          olay dosyası (yapay gecikme / sunucu kesintisi / yük değişimi zamanları)
      --schedule        çalma programı (bilinen seslerle saha doğruluğu; bkz. aşağıda)

Çıktı (--out klasörüne)
    sessions.csv          oturum başına özet (pencere sayıları, RTT, CPU baskısı, tüketim...)
    latency_by_path.csv   oturum × yol için sessizlik hariç gecikme istatistikleri ve ayrışım
    decisions.csv         karar / gerekçe / yol dağılımı
    transitions.csv       yol değişimleri (edge <-> cloud ...) ve tetikleyen sinyale göre gecikme
    event_response.csv    (--events) her olaydan sonra sinyalin ve kararın değişme süresi
    server_match.csv      (--server-metrics) telefon–sunucu istek eşleşmesi ve ağ ayrışımı
    field_accuracy.csv    (--schedule) oturum × sınıf için pencere ve kayıt bazında saha doğruluğu
    field_clips.csv       (--schedule) çalınan her kaydın sonucu
    field_sessions.csv    (--schedule) zaman hizalaması, referans ses düzeyi, çalma koşulları
    fig_*.png / fig_*.pdf şekiller (tek sütun genişliği)
    ozet.md               kısa özet metni

Tanımlar (uygulama kodundan)
    timestamp           satırın yazıldığı an (pencere işlendikten sonra), telefon saati, ms
    total_latency_ms    pencerenin uçtan uca işlenme süresi (Mel + karar + çıkarım/ağ + zamansal katman)
    network_ms          cloud isteğinin tamamı: JSON oluşturma + gidiş + sunucu + dönüş (edge'de 0)
    inference_ms        edge'de cihazdaki çıkarım; cloud'da sunucunun bildirdiği çıkarım süresi
                        (cloud'da network_ms'nin içindedir, ayrıca toplanmaz)
    diğer               total - mel - (cloud'da network, edge'de inference)
    path                edge | cloud (Mel, telefondaki modelle aynı) | cloud_raw (ham ses, CNN14) |
                        none (sessizlik, çıkarım yok)
    queue_ms            pencerenin işlenmeden önce beklediği süre; total_latency_ms'e dahil değildir
    cpu_probe_ms        sonuçtan sonra yalnızca CPU baskısını ölçmek için yapılan Mel çıkarımı; satırın
                        timestamp değeri bundan sonradır, gecikmeye dahil değildir

Olay dosyası (--events), CSV:
    timestamp_ms,event,value,note
    1797154880830,netem_delay_ms,200,
    Zamanlar varsayılan olarak bilgisayar saatindedir; telefon saatine çevirmek için
    --clock-offset-ms (telefon - bilgisayar) kullanılır. Verilmezse ve sunucu eşleşmesi varsa
    oradan tahmin edilen fark kullanılır. Dosyada clock sütunu "phone" ise çevrilmez.

Çalma programı (--schedule): play_known_sounds.py'nin yazdığı bir ya da daha fazla program_*.csv
    start_ms,end_ms,label,file,...   (bilgisayar saati; label = _referans satırları doğruluğa katılmaz)
    - Saat farkı aynı adlı .json dosyasından okunur (--clock-offset-ms verilirse o kullanılır).
    - Pencerenin sesi timestamp - cpu_probe_ms - total_latency_ms - queue_ms anında biter, 1000 ms sürer
      (eski loglarda olmayan sütunlar 0 sayılır).
    - Hizalama: ses telefona hoparlör, hava ve kayıt tamponu kadar gecikmeyle ulaşır. Telefonun pencere RMS'i
      ile çalınan sesin zarfı (_zarf.npz) karşılaştırılıp bu gecikme oturum başına bulunur ve eklenir.
      İlinti 0,6'nın altındaysa kullanılmaz, uyarı yazılır.
    - Atama: pencere ile kayıt en az --min-overlap x min(kayıt süresi, 1 sn) kadar örtüşmeli. Uzun kayıtta bu,
      pencerenin kaydın içinde olması; 1 sn'den kısa kayıtta kaydın pencerenin içinde olması demektir.
      0,85 ile her kayda en az bir pencere düşer (pencere adımı en çok 256 ms).
    - Kayıt kararı: atanan pencerelerin ham tahminlerinde çoğunluk; eşitlikte güven toplamı yüksek olan.
      Tüm pencereleri sessizlik kapısında elenen kayıtta karar yoktur. Ana ölçüt (clip_acc) bunu yanlış
      sayar; clip_acc_decided yalnızca karar verilen kayıtlar içindir.

Örnek
    python analyze_logs.py olcum_loglari/inference_log_20261213_122913.csv ^
        --summary olcum_loglari/session_summary_v2.csv --server-metrics server_metrics.csv ^
        --events olcum_loglari/2026-12-13_olaylar.csv --out analiz_ciktilari/2026-12-13_dogrulama
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings as warnings_mod
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

# ---------------------------------------------------------------------------
# Sabitler
# ---------------------------------------------------------------------------
NUM_COLS = [
    "timestamp", "total_latency_ms", "mel_extraction_ms", "inference_ms", "network_ms", "rtt_ms",
    "bytes_sent", "bytes_received", "battery_percent", "confidence", "entropy", "is_silence",
    "is_unknown", "decision_us", "rtt_age_ms", "cpu_pressure_pct", "proc_cpu_pct", "charge_uah",
    "current_ua", "battery_mv", "battery_temp_c", "cloud_fallback",
    # 16 Aralık 2026'da eklenen sütunlar; eski loglarda yoktur (NaN kalır)
    "session_id", "window_index", "queue_ms", "cpu_probe_ms", "rms",
]
STR_COLS = ["mode", "adaptive_decision", "network_type", "prediction", "raw_prediction", "path",
            "adaptive_reason"]
NO_INFERENCE = "none"

# Yol renkleri: varlığa bağlı, sabit sıra (edge, cloud, sonra gelen yollar). Renk körlüğü
# ayrımı dataviz doğrulayıcısıyla denetlendi (ilk üç renk tüm çiftlerde geçiyor).
PATH_COLORS = {"edge": "#257de0", "cloud": "#f47230"}
EXTRA_PATH_COLORS = ["#00b894", "#6a4ce2", "#008a17"]
SILENT_COLOR = "#c2c2c2"
# Ayrışım bileşenleri sıralı aşamalar olduğu için tek tonlu sıralı rampa (koyu -> açık).
STAGE_COLORS = ["#0e3d7e", "#1b64be", "#519ced", "#9dc8f7"]
INK = "#191919"
INK2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"

SINGLE_COL_IN = 3.31  # 84 mm, dergi tek sütun genişliği

TEXT = {
    "tr": {
        "latency_ms": "Uçtan uca gecikme (ms)", "mean_ms": "Ortalama gecikme (ms)",
        "mel": "Mel çıkarımı", "dev_inf": "Cihazda çıkarım", "net": "Ağ + sunucu", "other": "Diğer",
        "rtt_ms": "RTT (ms)", "threshold": "eşik {v:.0f} ms", "time_s": "Oturum başından süre (sn)",
        "current_ma": "Akım (mA)", "silent": "sessiz", "rtt_na": "RTT yok", "median": "medyan",
        "delay": "gecikme {v:.0f} ms", "server_stop": "sunucu kapalı", "server_up": "sunucu açık",
    },
    "en": {
        "latency_ms": "End-to-end latency (ms)", "mean_ms": "Mean latency (ms)",
        "mel": "Mel extraction", "dev_inf": "On-device inference", "net": "Network + server",
        "other": "Other", "rtt_ms": "RTT (ms)", "threshold": "threshold {v:.0f} ms",
        "time_s": "Time since session start (s)", "current_ma": "Current (mA)",
        "silent": "silent", "rtt_na": "RTT unavailable", "median": "median",
        "delay": "delay {v:.0f} ms", "server_stop": "server down", "server_up": "server up",
    },
}


# ---------------------------------------------------------------------------
# Okuma
# ---------------------------------------------------------------------------
def load_log(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    had_path = "path" in df.columns
    for c in NUM_COLS:
        if c not in df.columns:
            df[c] = ""
        df[c] = pd.to_numeric(df[c].replace("", np.nan), errors="coerce")
    for c in STR_COLS:
        if c not in df.columns:
            df[c] = ""
    if not had_path:
        # Eski (18 sütunlu) loglar: yolu mod ve karardan türet.
        p = np.where(df["mode"] == "adaptive", df["adaptive_decision"], df["mode"])
        df["path"] = np.where(df["is_silence"] == 1, NO_INFERENCE, p)
    df["log_file"] = path.name
    df = df.dropna(subset=["timestamp"]).sort_values("timestamp", kind="stable")
    return df.reset_index(drop=True)


def load_summaries(paths: list[Path]) -> pd.DataFrame | None:
    frames = [pd.read_csv(p) for p in paths if p.exists()]
    if not frames:
        return None
    s = pd.concat(frames, ignore_index=True)
    return s.drop_duplicates(subset=["session_id"]).sort_values("start_timestamp").reset_index(drop=True)


def split_sessions(df: pd.DataFrame, gap_s: float, summary: pd.DataFrame | None) -> pd.DataFrame:
    """Oturum sınırları: uzun boşluk, mod değişimi ve (varsa) özet dosyasındaki başlangıçlar."""
    new = (df["timestamp"].diff() > gap_s * 1000.0) | (df["mode"] != df["mode"].shift())
    if df["session_id"].notna().all():
        new |= df["session_id"] != df["session_id"].shift()
    if summary is not None:
        ts = df["timestamp"].values
        for r in summary.itertuples():
            i = int(np.searchsorted(ts, r.start_timestamp, side="left"))
            if i < len(ts) and ts[i] <= r.end_timestamp + 2000:
                new.iloc[i] = True
    df = df.copy()
    df["_sess"] = new.cumsum()
    return df


# ---------------------------------------------------------------------------
# İstatistik yardımcıları
# ---------------------------------------------------------------------------
def dist(x: pd.Series, prefix: str) -> dict:
    x = pd.to_numeric(x, errors="coerce").dropna()
    if x.empty:
        return {f"{prefix}_{k}": np.nan for k in ("mean", "median", "p95", "std", "min", "max")}
    return {
        f"{prefix}_mean": x.mean(), f"{prefix}_median": x.median(),
        f"{prefix}_p95": float(np.percentile(x, 95)),
        f"{prefix}_std": x.std(ddof=1) if len(x) > 1 else np.nan,
        f"{prefix}_min": x.min(), f"{prefix}_max": x.max(),
    }


def other_ms(d: pd.DataFrame) -> pd.Series:
    """total - mel - (ağ varsa ağ, yoksa cihazdaki çıkarım)."""
    work = np.where(d["network_ms"].fillna(0) > 0, d["network_ms"].fillna(0), d["inference_ms"].fillna(0))
    return d["total_latency_ms"] - d["mel_extraction_ms"].fillna(0) - work


def current_convention(df: pd.DataFrame, unit: str, sign: str) -> dict:
    """Akımın birimini ve işaretini belirler (cihaza göre değişir).

    Dönen: scale (ham değer -> mA çarpanı), discharge (-1: negatif = tüketim, +1: pozitif =
    tüketim) ve bunların nasıl belirlendiği.
    """
    cur = df["current_ua"].dropna()
    if cur.empty:
        return {"scale": np.nan, "discharge": -1, "unit": "yok", "sign_source": "veri yok"}
    if unit == "auto":
        unit = "mA" if cur.abs().median() < 5000 else "uA"
    scale = 1.0 if unit == "mA" else 1e-3
    if sign == "auto":
        # Kanıt: log boyunca batarya yüzdesi ya da şarj sayacı belirgin düştüyse baskın işaret tüketimdir.
        pct = df["battery_percent"].dropna()
        chg = df["charge_uah"].dropna()
        dropped = (len(pct) > 1 and pct.iloc[0] - pct.iloc[-1] >= 1) or \
                  (len(chg) > 1 and chg.iloc[0] - chg.iloc[-1] > 10_000)
        rose = (len(pct) > 1 and pct.iloc[-1] - pct.iloc[0] >= 1)
        mean = cur.mean()
        if dropped and mean != 0:
            discharge, src = (-1 if mean < 0 else 1), "loglardan (batarya düşerken baskın işaret)"
        elif rose and mean != 0:
            discharge, src = (1 if mean < 0 else -1), "loglardan (batarya dolarken baskın işaret)"
        else:
            discharge, src = -1, "varsayım (Android kuralı: negatif = tüketim)"
    else:
        discharge, src = (-1 if sign == "negative" else 1), "elle verildi"
    return {"scale": scale, "discharge": discharge, "unit": unit, "sign_source": src}


def integrate_current(d: pd.DataFrame, conv: dict) -> dict:
    """Akımı satır zamanları üzerinden toplar (her satırdaki değer bir sonraki satıra kadar geçerli)."""
    out = {"current_rows": 0, "consumption_mah": np.nan, "mean_current_ma": np.nan,
           "current_raw_integral_uah": np.nan, "energy_mwh": np.nan, "mean_power_mw": np.nan,
           "current_sample_changes": 0, "current_positive_share": np.nan}
    c = d[["timestamp", "current_ua", "battery_mv"]].copy()
    c["current_ua"] = c["current_ua"].ffill()
    c["battery_mv"] = c["battery_mv"].ffill()
    c = c.dropna(subset=["current_ua"])
    if len(c) < 2 or not np.isfinite(conv["scale"]):
        return out
    t = c["timestamp"].values.astype(float)
    i_ma = c["current_ua"].values * conv["scale"]
    dt_h = np.diff(t) / 3.6e6
    span_h = (t[-1] - t[0]) / 3.6e6
    signed_mah = float(np.sum(i_ma[:-1] * dt_h))            # ham işaretle
    consumption = signed_mah * conv["discharge"]            # pozitif = tüketim
    out.update({
        "current_rows": len(c),
        "current_sample_changes": int((np.diff(c["current_ua"].values) != 0).sum()) + 1,
        "consumption_mah": consumption,
        "mean_current_ma": consumption / span_h if span_h > 0 else np.nan,
        "current_raw_integral_uah": signed_mah * 1000.0,
        "current_positive_share": float((c["current_ua"].values > 0).mean()),
    })
    v = c["battery_mv"].values / 1000.0
    if np.isfinite(v).all():
        e_mwh = float(np.sum(i_ma[:-1] * v[:-1] * dt_h)) * conv["discharge"]
        out["energy_mwh"] = e_mwh
        out["mean_power_mw"] = e_mwh / span_h if span_h > 0 else np.nan
    return out


def rtt_samples(d: pd.DataFrame) -> pd.DataFrame:
    """Satırlardaki (rtt_ms, rtt_age_ms) çiftlerinden tekil ping örneklerini çıkarır."""
    r = d[["timestamp", "rtt_ms", "rtt_age_ms"]].dropna(subset=["rtt_age_ms"]).copy()
    if r.empty:
        return pd.DataFrame(columns=["sample_ms", "rtt_ms"])
    r["sample_ms"] = r["timestamp"] - r["rtt_age_ms"]
    new = r["sample_ms"].diff().abs() > 500
    new.iloc[0] = True
    r["_id"] = new.cumsum()
    return r.groupby("_id").agg(sample_ms=("sample_ms", "median"), rtt_ms=("rtt_ms", "first")).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Tablolar
# ---------------------------------------------------------------------------
def session_row(sid: str, d: pd.DataFrame, conv: dict, summ_row, skip_first: int, tz: str) -> dict:
    inferred = d[d["path"] != NO_INFERENCE]
    decided = d[d["adaptive_decision"] != ""]
    rs = rtt_samples(d)
    row = {
        "session": sid, "log_file": d["log_file"].iloc[0], "mode": d["mode"].iloc[0],
        "start_local": pd.to_datetime(d["timestamp"].iloc[0], unit="ms", utc=True)
                         .tz_convert(tz).strftime("%Y-%m-%d %H:%M:%S"),
        "start_ms": int(d["timestamp"].iloc[0]), "end_ms": int(d["timestamp"].iloc[-1]),
        "duration_s": (d["timestamp"].iloc[-1] - d["timestamp"].iloc[0]) / 1000.0,
        "n_windows": len(d), "n_silent": int((d["is_silence"] == 1).sum()),
        "n_inferred": len(inferred),
        "silence_ratio": float((d["is_silence"] == 1).mean()),
        "n_unknown": int((inferred["is_unknown"] == 1).sum()),
        "unknown_ratio": float((inferred["is_unknown"] == 1).mean()) if len(inferred) else np.nan,
        "n_cloud_fallback": int((d["cloud_fallback"] == 1).sum()),
        "bytes_sent_total": int(d["bytes_sent"].fillna(0).sum()),
        "bytes_received_total": int(d["bytes_received"].fillna(0).sum()),
        "n_decided": len(decided),
    }
    for p, n in inferred["path"].value_counts().items():
        row[f"n_path_{p}"] = int(n)
    row.update(dist(decided["decision_us"], "decision_us"))
    row.update({"rtt_samples": len(rs), "rtt_failed_samples": int(rs["rtt_ms"].isna().sum())})
    row.update(dist(rs["rtt_ms"], "rtt_ms"))
    row.update(dist(d["cpu_pressure_pct"], "cpu_pressure_pct"))
    row["proc_cpu_pct_median"] = d["proc_cpu_pct"].median()
    pct, chg = d["battery_percent"].dropna(), d["charge_uah"].dropna()
    row.update({
        "battery_pct_start": pct.iloc[0] if len(pct) else np.nan,
        "battery_pct_end": pct.iloc[-1] if len(pct) else np.nan,
        "charge_counter_delta_mah": (chg.iloc[0] - chg.iloc[-1]) / 1000.0 if len(chg) else np.nan,
        "battery_temp_c_start": d["battery_temp_c"].dropna().iloc[0] if d["battery_temp_c"].notna().any() else np.nan,
        "battery_temp_c_end": d["battery_temp_c"].dropna().iloc[-1] if d["battery_temp_c"].notna().any() else np.nan,
    })
    row.update(integrate_current(d, conv))
    row["current_unit"] = conv["unit"]
    row["discharge_sign"] = "negatif" if conv["discharge"] < 0 else "pozitif"
    # Özet dosyasıyla çapraz kontrol
    if summ_row is not None:
        row["summary_inference_count"] = int(summ_row.inference_count)
        row["rows_match_summary"] = int(summ_row.inference_count) == len(d)
        if "current_integral_uah" in summ_row.index and pd.notna(summ_row.get("current_integral_uah")):
            app_mah = float(summ_row["current_integral_uah"]) * conv["scale"] * conv["discharge"]
            row["summary_consumption_mah"] = app_mah
            if np.isfinite(row["consumption_mah"]) and app_mah != 0:
                # Uygulama oturumun tamamını toplar; log ilk pencereden son pencereye kadardır.
                dur = float(summ_row["duration_sec"])
                scaled = row["mean_current_ma"] * dur / 3600.0
                row["summary_vs_log_pct"] = 100.0 * (scaled - app_mah) / abs(app_mah)
    row["skipped_first_windows"] = skip_first
    return row


def latency_rows(sid: str, d: pd.DataFrame, skip_first: int, mode: str | None = None) -> list[dict]:
    d = d.iloc[skip_first:] if skip_first else d
    out = []
    for p, g in d[d["path"] != NO_INFERENCE].groupby("path", sort=False):
        row = {"session": sid, "mode": mode or g["mode"].iloc[0], "path": p, "n": len(g)}
        row.update(dist(g["total_latency_ms"], "total_ms"))
        for col, name in (("mel_extraction_ms", "mel_ms"), ("inference_ms", "inference_ms"),
                          ("network_ms", "network_ms")):
            row[f"{name}_mean"] = g[col].mean()
            row[f"{name}_median"] = g[col].median()
        o = other_ms(g)
        row["other_ms_mean"], row["other_ms_median"] = o.mean(), o.median()
        row["inference_source"] = "sunucu" if (g["network_ms"].fillna(0) > 0).mean() > 0.5 else "cihaz"
        req = g[g["bytes_sent"].fillna(0) > 0]
        row.update({
            "requests": len(req),
            "bytes_sent_mean": req["bytes_sent"].mean() if len(req) else 0.0,
            "bytes_received_mean": req["bytes_received"].mean() if len(req) else 0.0,
            "bytes_sent_total": int(g["bytes_sent"].fillna(0).sum()),
            "bytes_received_total": int(g["bytes_received"].fillna(0).sum()),
        })
        out.append(row)
    return out


def decision_rows(sid: str, d: pd.DataFrame) -> list[dict]:
    inf = d[d["path"] != NO_INFERENCE]
    out = []
    keys = ["adaptive_decision", "adaptive_reason", "path", "cloud_fallback"]
    for k, g in inf.groupby(keys, sort=False, dropna=False):
        out.append({
            "session": sid, "mode": d["mode"].iloc[0], "adaptive_decision": k[0], "adaptive_reason": k[1],
            "path": k[2], "cloud_fallback": int(k[3]) if pd.notna(k[3]) else 0, "n": len(g),
            "share": len(g) / len(inf), "decision_us_median": g["decision_us"].median(),
            "total_ms_median": g["total_latency_ms"].median(), "rtt_ms_median": g["rtt_ms"].median(),
        })
    return out


def rtt_regime(rtt: pd.Series, thr: float) -> np.ndarray:
    return np.where(rtt.isna(), "yok", np.where(rtt > thr, "yuksek", "normal"))


def transition_rows(sid: str, d: pd.DataFrame, thr: float) -> list[dict]:
    """Çıkarım yapılan pencereler arasında yol değişimleri ve tetikleyen RTT örneğine göre gecikme."""
    d = d.reset_index(drop=True)
    inf_idx = d.index[d["path"] != NO_INFERENCE].tolist()
    regime = rtt_regime(d["rtt_ms"], thr)
    t0 = d["timestamp"].iloc[0]
    out = []
    for a, b in zip(inf_idx[:-1], inf_idx[1:]):
        if d.at[a, "path"] == d.at[b, "path"]:
            continue
        # Değişimden geriye, RTT'nin yeni durumunda kaldığı ilk satırı bul (sessiz satırlar dahil).
        k = b
        while k - 1 >= 0 and regime[k - 1] == regime[b]:
            k -= 1
        sample_ms = d.at[k, "timestamp"] - (d.at[k, "rtt_age_ms"] if pd.notna(d.at[k, "rtt_age_ms"]) else 0)
        run_end = b
        while run_end + 1 < len(d) and d.at[run_end + 1, "path"] in (d.at[b, "path"], NO_INFERENCE):
            run_end += 1
        run = d.iloc[b:run_end + 1]
        run = run[run["path"] == d.at[b, "path"]]
        out.append({
            "session": sid, "time_ms": int(d.at[b, "timestamp"]),
            "t_rel_s": (d.at[b, "timestamp"] - t0) / 1000.0,
            "from_path": d.at[a, "path"], "to_path": d.at[b, "path"],
            "reason_after": d.at[b, "adaptive_reason"], "rtt_ms_after": d.at[b, "rtt_ms"],
            "rtt_regime_before": regime[a], "rtt_regime_after": regime[b],
            "cpu_pressure_after": d.at[b, "cpu_pressure_pct"],
            "gap_since_prev_inferred_ms": d.at[b, "timestamp"] - d.at[a, "timestamp"],
            "silent_windows_between": int(b - a - 1),
            # Yeni RTT durumunu gösteren ilk örneğin alınmasından (RTT yoksa: RTT'siz ilk satırdan)
            # karara kadar geçen süre. RTT durumu değişmediyse değişimi RTT tetiklememiştir.
            "ms_since_rtt_sample": d.at[b, "timestamp"] - sample_ms if regime[a] != regime[b] else np.nan,
            "run_windows": len(run),
            "run_duration_s": (run["timestamp"].iloc[-1] - run["timestamp"].iloc[0]) / 1000.0,
        })
    return out


def is_marker(event: str) -> bool:
    """Yalnızca işaret olan olaylar (senaryo başı/sonu, not); tepki süresi aranmaz, şekle çizilmez."""
    return str(event).startswith(("scenario_", "marker", "note"))


def event_rows(sid: str, d: pd.DataFrame, events: pd.DataFrame, thr: float, cpu_thr: float,
               horizon_s: float) -> list[dict]:
    """Her olaydan sonra sinyalin (RTT, CPU baskısı) ve yolun değişmesine kadar geçen süre.

    Tepki, bir sonraki olaya kadar (en çok horizon_s) aranır; sonrası o olaya yazılır.
    """
    d = d.reset_index(drop=True)
    ts = d["timestamp"].values
    regime = rtt_regime(d["rtt_ms"], thr)
    cpu_hi = (d["cpu_pressure_pct"].fillna(0) > cpu_thr).values
    ev = events[~events["event"].map(is_marker)]
    ev = ev[(ev["phone_ms"] >= ts[0] - 2000) & (ev["phone_ms"] <= ts[-1])].reset_index(drop=True)
    out = []
    for n, e in ev.iterrows():
        te = e["phone_ms"]
        t_next = ev["phone_ms"].iloc[n + 1] if n + 1 < len(ev) else ts[-1]
        t_end = min(te + horizon_s * 1000.0, t_next, ts[-1])
        n_before = int((d["timestamp"] <= te).sum())
        after = d[(d["timestamp"] > te) & (d["timestamp"] <= t_end)]
        inf_before = d.iloc[:n_before]
        inf_before = inf_before[(inf_before["path"] != NO_INFERENCE) & (inf_before["timestamp"] >= te - 30_000)]
        path_before = inf_before["path"].iloc[-1] if len(inf_before) else ""
        regime_before = regime[n_before - 1] if n_before else ""
        row = {
            "session": sid, "event": e["event"], "value": e["value"], "note": e.get("note", ""),
            "event_phone_ms": int(te), "t_rel_s": (te - ts[0]) / 1000.0,
            "search_window_s": (t_end - te) / 1000.0,
            "path_before": path_before, "rtt_regime_before": regime_before,
            "ms_to_rtt_regime_change": np.nan, "rtt_regime_after": "",
            "ms_to_cpu_regime_change": np.nan,
            "ms_to_path_change": np.nan, "path_after": "", "reason_after": "",
            "windows_on_old_path": 0, "old_path_total_ms_median": np.nan, "old_path_network_ms_median": np.nan,
            "inferred_windows_in_search": int((after["path"] != NO_INFERENCE).sum()),
            "note_auto": "",
        }
        # Sinyaller (sessiz pencerelerde de loglanır)
        reg_after = regime[n_before:n_before + len(after)]
        chg = np.nonzero(reg_after != regime_before)[0] if regime_before != "" else np.array([], dtype=int)
        if len(chg):
            row["ms_to_rtt_regime_change"] = after["timestamp"].iloc[chg[0]] - te
            row["rtt_regime_after"] = reg_after[chg[0]]
        if n_before:
            cchg = np.nonzero(cpu_hi[n_before:n_before + len(after)] != cpu_hi[n_before - 1])[0]
            if len(cchg):
                row["ms_to_cpu_regime_change"] = after["timestamp"].iloc[cchg[0]] - te
        # Yol değişimi (yalnızca çıkarım yapılan pencereler)
        inf_after = after[after["path"] != NO_INFERENCE]
        if not len(inf_after):
            row["note_auto"] = "olaydan sonra çıkarım yapılan pencere yok (sessizlik); karar gözlenemedi"
        elif not path_before:
            row["note_auto"] = "olaydan önceki 30 sn'de çıkarım yok; önceki yol bilinmiyor"
        else:
            diff = inf_after[inf_after["path"] != path_before]
            if len(diff):
                first = diff.iloc[0]
                old = inf_after[inf_after["timestamp"] < first["timestamp"]]
                row.update({
                    "ms_to_path_change": first["timestamp"] - te, "path_after": first["path"],
                    "reason_after": first["adaptive_reason"], "windows_on_old_path": len(old),
                    "old_path_total_ms_median": old["total_latency_ms"].median() if len(old) else np.nan,
                    "old_path_network_ms_median": old["network_ms"].median() if len(old) else np.nan,
                })
                between = after[after["timestamp"] < first["timestamp"]]
                if len(between) and (between["path"] == NO_INFERENCE).mean() > 0.5:
                    row["note_auto"] = "arada sessizlik var; süre kararın değil, ilk sesli pencerenin zamanıdır"
            else:
                row["note_auto"] = "yol değişmedi"
        out.append(row)
    return out


# ---------------------------------------------------------------------------
# Sunucu eşleşmesi
# ---------------------------------------------------------------------------
def load_server(path: Path) -> pd.DataFrame:
    s = pd.read_csv(path)
    s["ts_ms"] = s["timestamp"].astype(float) * 1000.0
    for c in ("inference_ms", "total_handler_ms", "request_bytes"):
        s[c] = pd.to_numeric(s[c], errors="coerce")
    s["sim_delay_ms"] = pd.to_numeric(s["sim_delay_ms"], errors="coerce") if "sim_delay_ms" in s.columns else 0.0
    return s.sort_values("ts_ms").reset_index(drop=True)


def match_server(sid: str, d: pd.DataFrame, srv: pd.DataFrame, lookahead: int = 8):
    """Telefonun cloud isteklerini sunucu satırlarıyla sırayla ve istek boyutuna göre eşler."""
    cl = d[(d["bytes_sent"].fillna(0) > 0) & (d["cloud_fallback"] != 1)].reset_index(drop=True)
    if cl.empty:
        return None, None
    cand = srv[(srv["ts_ms"] >= cl["timestamp"].min() - 120_000) &
               (srv["ts_ms"] <= cl["timestamp"].max() + 120_000)].reset_index(drop=True)
    if cl["session_id"].notna().all() and {"session", "window_id"} <= set(cand.columns):
        # Yeni loglar: oturum ve pencere numarasıyla kesin eşleşme (ham ses isteklerinin boyutu hep aynıdır)
        where = {(a, b): k for k, (a, b) in enumerate(zip(pd.to_numeric(cand["session"], errors="coerce"),
                                                          pd.to_numeric(cand["window_id"], errors="coerce")))}
        pairs = [(i, where[key]) for i, key in enumerate(zip(cl["session_id"], cl["window_index"])) if key in where]
    else:
        pb, sb = cl["bytes_sent"].values.astype(np.int64), cand["request_bytes"].values.astype(np.int64)
        # Çapa: telefonun ilk birkaç istek boyutunun sunucuda art arda göründüğü ilk yer
        m = min(3, len(pb))
        j = next((k for k in range(0, len(sb) - m + 1) if np.array_equal(sb[k:k + m], pb[:m])), None)
        if j is None:
            return {"session": sid, "phone_cloud_rows": len(cl), "server_rows_in_window": len(cand), "matched": 0}, None
        pairs = []
        for i, b in enumerate(pb):
            k = j
            while k < len(sb) and k < j + lookahead and sb[k] != b:
                k += 1
            if k < len(sb) and k < j + lookahead:
                pairs.append((i, k))
                j = k + 1
    if not pairs:
        return {"session": sid, "phone_cloud_rows": len(cl), "server_rows_in_window": len(cand), "matched": 0}, None
    pi, si = map(list, zip(*pairs))
    m_df = cl.iloc[pi].reset_index(drop=True)
    s_df = cand.iloc[si].reset_index(drop=True)
    transport = m_df["network_ms"] - s_df["total_handler_ms"] - s_df["sim_delay_ms"].fillna(0)
    # Saat farkı (telefon - sunucu): yanıtın dönüş süresi, taşıma süresinin yarısı varsayılarak
    offset = m_df["timestamp"] - m_df["cpu_probe_ms"].fillna(0) - s_df["ts_ms"] - transport / 2.0
    info = {
        "session": sid, "phone_cloud_rows": len(cl), "server_rows_in_window": len(cand), "matched": len(pairs),
        "server_inference_ms_median": s_df["inference_ms"].median(),
        "server_inference_ms_mean": s_df["inference_ms"].mean(),
        "server_handler_ms_median": s_df["total_handler_ms"].median(),
        "sim_delay_ms_median": s_df["sim_delay_ms"].median(),
        "sim_delay_share": float((s_df["sim_delay_ms"].fillna(0) > 0).mean()),
        "phone_network_ms_median": m_df["network_ms"].median(),
        "network_minus_server_ms_median": transport.median(),
        "network_minus_server_ms_p95": float(np.percentile(transport, 95)),
        "clock_offset_est_ms": offset.median(),
        "clock_offset_iqr_ms": float(np.percentile(offset, 75) - np.percentile(offset, 25)),
    }
    return info, float(offset.median())


# ---------------------------------------------------------------------------
# Saha doğruluğu (çalma programı)
# ---------------------------------------------------------------------------
REFERENCE = "_referans"
MIN_ALIGN_CORR = 0.6


def load_program(path: Path) -> dict:
    """play_known_sounds.py çıktısı: program tablosu ve varsa koşullar (.json) ile ses zarfı (_zarf.npz)."""
    meta_path, env_path = path.with_suffix(".json"), path.with_name(path.stem + "_zarf.npz")
    env = np.load(env_path) if env_path.exists() else None
    return {
        "name": path.stem, "sched": pd.read_csv(path).sort_values("start_ms").reset_index(drop=True),
        "meta": json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {},
        "env": None if env is None else {k: env[k] for k in env.files},
    }


def window_end_ms(d: pd.DataFrame) -> np.ndarray:
    """Pencerenin son örneğinin telefonda okunduğu an (telefon saati)."""
    return (d["timestamp"] - d["cpu_probe_ms"].fillna(0) - d["total_latency_ms"].fillna(0)
            - d["queue_ms"].fillna(0)).values.astype(float)


def align(w_end_pc: np.ndarray, rms: np.ndarray, env: dict, lags=np.arange(-500.0, 1500.1, 5.0)):
    """Telefondaki pencere RMS'i ile çalınan sesin zarfı arasındaki gecikme (ms) ve ilinti (dB düzeyinde).

    Ortam gürültüsü dB düzeyini alttan sınırlar; zarfa eklenen birkaç gürültü tabanından en iyi uyan seçilir."""
    step, t0 = float(env["step_ms"]), float(env["start_ms"])
    cum = np.concatenate([[0.0], np.cumsum(env["rms"].astype(float) ** 2)])
    grid = t0 + step * np.arange(len(cum))
    use = np.isfinite(rms) & (w_end_pc - 1000 > grid[0] - lags[0]) & (w_end_pc < grid[-1] + lags[0])
    if use.sum() < 20:
        return np.nan, np.nan
    y = 20 * np.log10(np.maximum(rms[use], 1e-6))
    if y.std() == 0:
        return np.nan, np.nan
    best = []
    for lag in lags:
        e = w_end_pc[use] - lag
        power = (np.interp(e, grid, cum) - np.interp(e - 1000.0, grid, cum)) * step / 1000.0
        fits = [np.log10(np.maximum(power, 0.0) + 10 ** (floor / 10)) for floor in (-60, -50, -40, -30, -20)]
        best.append(max((np.corrcoef(x, y)[0, 1] for x in fits if x.std() > 0), default=np.nan))
    best = np.array(best)
    if not np.isfinite(best).any():
        return np.nan, np.nan
    k = int(np.nanargmax(best))
    return float(lags[k]), float(best[k])


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return np.nan, np.nan
    c, h = (k + z * z / 2) / (n + z * z), z * np.sqrt(k * (n - k) / n + z * z / 4) / (n + z * z)
    return c - h, c + h


def clip_vote(g: pd.DataFrame) -> str:
    """Ham tahminlerde çoğunluk; eşitlikte güven toplamı, o da eşitse alfabetik sıra."""
    t = g.groupby("raw_prediction")["confidence"].agg(["size", "sum"]).reset_index()
    return t.sort_values(["size", "sum", "raw_prediction"], ascending=[False, False, True])["raw_prediction"].iloc[0]


def field_accuracy(sid: str, d: pd.DataFrame, prog: dict, offset: float, min_overlap: float):
    """Pencereleri çalma programındaki kayıtlara eşler. Dönen: (sınıf satırları, kayıt satırları, oturum satırı)
    ya da oturum programla örtüşmüyorsa None."""
    sched, w_end = prog["sched"], window_end_ms(d) - offset                   # bilgisayar saatinde
    if w_end.max() < sched["start_ms"].min() or w_end.min() > sched["end_ms"].max():
        return None
    lag, corr = align(w_end, d["rms"].values.astype(float), prog["env"]) if prog["env"] is not None else (np.nan, np.nan)
    used = lag if np.isfinite(corr) and corr >= MIN_ALIGN_CORR else 0.0
    w_end = w_end - used
    w_start = w_end - 1000.0
    starts, ends = sched["start_ms"].values, sched["end_ms"].values
    i = np.clip(np.searchsorted(ends, w_start, side="right"), 0, len(sched) - 1)        # pencereden sonra biten ilk kayıt
    overlap = np.minimum(w_end, ends[i]) - np.maximum(w_start, starts[i])
    ok = overlap >= min_overlap * np.minimum(ends[i] - starts[i], 1000.0)
    m = d[ok].copy()
    m["clip"] = i[ok]
    db = 20 * np.log10(np.maximum(d["rms"].values.astype(float), 1e-9))
    refs = np.flatnonzero(sched["label"].values == REFERENCE)
    ref_db = [float(np.median(db[(w_start >= starts[k]) & (w_end <= ends[k])]))
              if ((w_start >= starts[k]) & (w_end <= ends[k])).any() else np.nan for k in refs]
    quiet = overlap <= 0

    clips = []
    for k, c in sched.iterrows():
        if c["label"] == REFERENCE:
            continue
        g = m[m["clip"] == k]
        inf = g[g["path"] != NO_INFERENCE]
        vote = clip_vote(inf) if len(inf) else ""
        clips.append({"session": sid, "mode": d["mode"].iloc[0], "program": prog["name"], "clip": k,
                      "label": c["label"], "file": c.get("file", ""), "fsID": c.get("fsID", ""),
                      "repeat": c.get("repeat", ""), "duration_s": (c["end_ms"] - c["start_ms"]) / 1000.0,
                      "recorded": bool(w_start.min() <= c["start_ms"] and w_end.max() >= c["end_ms"]),
                      "windows": len(g), "windows_silent": len(g) - len(inf), "vote": vote,
                      "correct": int(vote == c["label"]), "windows_correct": int((inf["raw_prediction"] == c["label"]).sum()),
                      "windows_correct_final": int((inf["prediction"] == c["label"]).sum()),
                      "windows_unknown": int((inf["is_unknown"] == 1).sum()),
                      "rms_db_median": 20 * np.log10(max(g["rms"].median(), 1e-9)) if g["rms"].notna().any() else np.nan})
    C = pd.DataFrame(clips)
    R = C[C["recorded"]]                                 # kayıt başlamadan ya da bittikten sonra çalınanlar sayılmaz
    rows = []
    for label, g in list(R.groupby("label")) + [("ALL", R)]:
        n_inf = int((g["windows"] - g["windows_silent"]).sum())
        decided = g[g["vote"] != ""]
        lo, hi = wilson(int(g["correct"].sum()), len(g))
        rows.append({
            "session": sid, "mode": d["mode"].iloc[0], "program": prog["name"], "label": label,
            "clips": len(g), "clip_acc": g["correct"].mean(), "clip_acc_ci_low": lo, "clip_acc_ci_high": hi,
            "clips_without_decision": len(g) - len(decided),
            "clip_acc_decided": decided["correct"].mean() if len(decided) else np.nan,
            "windows_in_clips": int(g["windows"].sum()), "windows_silent": int(g["windows_silent"].sum()),
            "windows_inferred": n_inf,
            "window_acc_raw": g["windows_correct"].sum() / n_inf if n_inf else np.nan,
            "window_acc_final": g["windows_correct_final"].sum() / n_inf if n_inf else np.nan,
            "window_unknown_share": g["windows_unknown"].sum() / n_inf if n_inf else np.nan,
        })
    meta = prog["meta"]
    info = {
        "session": sid, "mode": d["mode"].iloc[0], "program": prog["name"],
        "paths": "+".join(sorted(set(d["path"]) - {NO_INFERENCE})),
        "clock_offset_ms": offset, "align_lag_ms": lag, "align_corr": corr, "align_used_ms": used,
        "clips_in_program": len(C), "clips_recorded": len(R), "clips_without_window": int((R["windows"] == 0).sum()),
        "ref_start_db": ref_db[0] if ref_db else np.nan, "ref_end_db": ref_db[-1] if ref_db else np.nan,
        "quiet_db_median": float(np.median(db[quiet])) if quiet.any() and np.isfinite(db[quiet]).any() else np.nan,
        "queue_ms_p95": float(np.percentile(d["queue_ms"].dropna(), 95)) if d["queue_ms"].notna().any() else np.nan,
        "volume_percent": (meta.get("volume") or {}).get("percent"), "position": meta.get("position"),
        "underflows": (meta.get("playback") or {}).get("underflows"),
    }
    return rows, clips, info


# ---------------------------------------------------------------------------
# Şekiller
# ---------------------------------------------------------------------------
def setup_style():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 7,
        "ytick.labelsize": 7, "legend.fontsize": 7, "axes.edgecolor": AXIS, "axes.linewidth": 0.6,
        "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "grid.linestyle": "-",
        "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 600, "figure.dpi": 150,
        "legend.frameon": False,
    })


def path_color(p: str, order: list[str]) -> str:
    if p in PATH_COLORS:
        return PATH_COLORS[p]
    extra = [x for x in order if x not in PATH_COLORS]
    return EXTRA_PATH_COLORS[extra.index(p) % len(EXTRA_PATH_COLORS)]


def save(fig, out: Path, name: str) -> list[str]:
    files = []
    for ext in ("png", "pdf"):
        f = out / f"{name}.{ext}"
        fig.savefig(f, bbox_inches="tight", pad_inches=0.03)
        files.append(f.name)
    plt.close(fig)
    return files


def fig_latency_by_path(inf: pd.DataFrame, order: list[str], T: dict, out: Path) -> list[str]:
    fig, ax = plt.subplots(figsize=(SINGLE_COL_IN, 0.55 + 0.5 * len(order)))
    data = [inf.loc[inf["path"] == p, "total_latency_ms"].dropna().values for p in order]
    bp = ax.boxplot(data, vert=False, whis=(5, 95), showfliers=False, widths=0.5, patch_artist=True,
                    medianprops={"color": "white", "linewidth": 1.4},
                    whiskerprops={"color": INK2, "linewidth": 0.8}, capprops={"color": INK2, "linewidth": 0.8})
    for patch, p in zip(bp["boxes"], order):
        patch.set(facecolor=path_color(p, order), edgecolor="none")
    xmax = max(float(np.percentile(x, 95)) for x in data)
    for i, (p, x) in enumerate(zip(order, data), start=1):
        ax.text(float(np.percentile(x, 95)) + xmax * 0.03, i, f"{T['median']} {np.median(x):.0f} ms",
                va="center", ha="left", fontsize=7, color=INK)
    ax.set_yticks(range(1, len(order) + 1))
    ax.set_yticklabels([f"{p}\n(n={len(x)})" for p, x in zip(order, data)], color=INK)
    ax.set_xlim(0, xmax * 1.45)
    ax.set_xlabel(T["latency_ms"])
    ax.grid(axis="y", visible=False)
    ax.invert_yaxis()
    return save(fig, out, "fig_latency_by_path")


def fig_latency_breakdown(inf: pd.DataFrame, order: list[str], T: dict, out: Path) -> list[str]:
    comps = []
    for p in order:
        g = inf[inf["path"] == p]
        net = g["network_ms"].fillna(0)
        dev = np.where(net > 0, 0.0, g["inference_ms"].fillna(0))
        comps.append([g["mel_extraction_ms"].mean(), float(np.mean(dev)), net.mean(), other_ms(g).mean()])
    comps = np.clip(np.array(comps), 0, None)
    fig, ax = plt.subplots(figsize=(SINGLE_COL_IN, 0.85 + 0.42 * len(order)))
    names = [T["mel"], T["dev_inf"], T["net"], T["other"]]
    left = np.zeros(len(order))
    total = comps.sum(axis=1)
    for j, name in enumerate(names):
        ax.barh(range(len(order)), comps[:, j], left=left, height=0.5, color=STAGE_COLORS[j],
                edgecolor="white", linewidth=1.0, label=name)
        for i, v in enumerate(comps[:, j]):
            if v >= total.max() * 0.09:  # yalnızca sığan etiketler
                ax.text(left[i] + v / 2, i, f"{v:.0f}", ha="center", va="center", fontsize=7,
                        color="white" if j < 2 else INK)
        left += comps[:, j]
    for i, v in enumerate(total):
        ax.text(v + total.max() * 0.02, i, f"{v:.0f} ms", va="center", ha="left", fontsize=7, color=INK)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels(order, color=INK)
    ax.set_xlim(0, total.max() * 1.18)
    ax.set_xlabel(T["mean_ms"])
    ax.grid(axis="y", visible=False)
    ax.invert_yaxis()
    ax.legend(ncol=2, loc="lower left", bbox_to_anchor=(0, 1.0), handlelength=1.0, handleheight=0.8,
              columnspacing=1.0, borderaxespad=0.2)
    return save(fig, out, "fig_latency_breakdown")


def fig_timeline(sid: str, d: pd.DataFrame, order: list[str], conv: dict, events, thr: float,
                 T: dict, out: Path) -> list[str]:
    t0 = d["timestamp"].iloc[0]
    x = (d["timestamp"] - t0) / 1000.0
    has_rtt = d["rtt_age_ms"].notna().any()
    has_cur = d["current_ua"].notna().any() and np.isfinite(conv["scale"])
    panels = (["rtt"] if has_rtt else []) + ["lat"] + (["cur"] if has_cur else [])
    ratios = {"rtt": 1.0, "lat": 1.3, "cur": 0.9}
    fig, axes = plt.subplots(len(panels), 1, sharex=True, figsize=(SINGLE_COL_IN, 0.6 + 1.1 * len(panels)),
                             gridspec_kw={"height_ratios": [ratios[p] for p in panels], "hspace": 0.3})
    axes = np.atleast_1d(axes)
    ax_by = dict(zip(panels, axes))

    if "rtt" in ax_by:
        ax = ax_by["rtt"]
        rtt = d["rtt_ms"]
        ax.step(x, rtt, where="post", color=INK, linewidth=0.9)
        # RTT'nin ölçülemediği aralıklar
        na = rtt.isna().values
        edges = np.flatnonzero(np.diff(np.concatenate([[0], na.astype(int), [0]])))
        for a, b in zip(edges[::2], edges[1::2]):
            ax.axvspan(x.iloc[a], x.iloc[min(b, len(x) - 1)], color=GRID, linewidth=0)
        if len(edges):
            ax.text(x.iloc[(edges[0] + min(edges[1], len(x) - 1)) // 2], 0.82, T["rtt_na"], fontsize=6.5,
                    color=INK2, ha="center", transform=ax.get_xaxis_transform())
        ax.axhline(thr, color=INK2, linewidth=1.0, linestyle=(0, (4, 3)))
        ymax = max(thr * 1.6, np.nanmax(rtt.values) * 1.15 if rtt.notna().any() else thr * 1.6)
        ax.set_ylim(0, ymax)
        ax.text(x.iloc[-1], thr + ymax * 0.03, T["threshold"].format(v=thr), fontsize=6.5, color=INK2,
                ha="right", va="bottom")
        ax.set_ylabel(T["rtt_ms"])

    ax = ax_by["lat"]
    inf = d[d["path"] != NO_INFERENCE]
    ymax = float(np.percentile(inf["total_latency_ms"], 99.5)) * 1.2 if len(inf) else 100.0
    handles = []
    for p in order:
        g = inf[inf["path"] == p]
        if g.empty:
            continue
        ax.scatter((g["timestamp"] - t0) / 1000.0, g["total_latency_ms"].clip(upper=ymax * 0.985), s=3.5,
                   color=path_color(p, order), linewidths=0, rasterized=True)
        handles.append(Line2D([], [], marker="o", linestyle="", markersize=3.5, color=path_color(p, order), label=p))
    sil = d[d["path"] == NO_INFERENCE]
    if len(sil):
        ax.scatter((sil["timestamp"] - t0) / 1000.0, np.full(len(sil), ymax * 0.02), s=3, marker="|",
                   color=SILENT_COLOR, linewidths=0.6, rasterized=True)
        handles.append(Line2D([], [], marker="|", linestyle="", markersize=4, color=SILENT_COLOR, label=T["silent"]))
    ax.set_ylim(0, ymax)
    ax.set_ylabel(T["latency_ms"].replace(" (ms)", "\n(ms)"))
    # Gösterge çizim alanının dışında (üstünde): veriyle ve olay çizgileriyle çakışmaz.
    ax.legend(handles=handles, ncol=len(handles), loc="lower left", bbox_to_anchor=(0, 1.0),
              handletextpad=0.1, columnspacing=0.8, borderaxespad=0.15)

    if "cur" in ax_by:
        ax = ax_by["cur"]
        cur = d["current_ua"].ffill() * conv["scale"] * conv["discharge"]
        ax.step(x, cur, where="post", color=INK, linewidth=0.8)
        ax.axhline(0, color=AXIS, linewidth=0.6)
        ax.set_ylabel(T["current_ma"])

    x_end = float(x.iloc[-1])
    if events is not None and len(events):
        ev = events[(events["phone_ms"] >= t0) & (events["phone_ms"] <= d["timestamp"].iloc[-1])]
        ev = ev[~ev["event"].map(is_marker)]
        # Etiketler çakışmasın: her etiket, sığdığı en alt satıra yerleşir.
        fs = 6.0
        char_w = 0.56 * fs / 72.0 / (SINGLE_COL_IN * 0.78) * x_end   # bir karakterin veri birimindeki eni
        row_right: list[float] = []
        for e in ev.itertuples():
            xe = (e.phone_ms - t0) / 1000.0
            for a in axes:
                a.axvline(xe, color=INK2, linewidth=0.6)
            lab = e.label if isinstance(e.label, str) else ""
            if not lab:
                continue
            half = len(lab) * char_w / 2.0
            xc = min(max(xe, half), x_end - half)                    # kenarlardan taşmasın
            r = next((i for i, right in enumerate(row_right) if xc - half > right + char_w), len(row_right))
            if r == len(row_right):
                row_right.append(-np.inf)
            row_right[r] = xc + half
            axes[0].annotate(lab, xy=(xc, 1.0), xycoords=axes[0].get_xaxis_transform(),
                             xytext=(0, 2 + r * (fs + 1.5)), textcoords="offset points",
                             fontsize=fs, color=INK2, ha="center", va="bottom")
    axes[-1].set_xlabel(T["time_s"])
    axes[-1].set_xlim(0, x_end)
    fig.align_ylabels(axes)
    return save(fig, out, f"fig_timeline_{sid}")


def event_label(event: str, value, T: dict) -> str:
    v = "" if pd.isna(value) else str(value)
    if event == "netem_delay_ms":
        try:
            return T["delay"].format(v=float(v))
        except ValueError:
            return v
    if event in ("server_stop", "server_up"):
        return T[event]
    return "" if is_marker(event) else (f"{event} {v}".strip())


# ---------------------------------------------------------------------------
# Özet metni
# ---------------------------------------------------------------------------
def fmt(v, nd=1, suffix=""):
    return "–" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:.{nd}f}{suffix}"


def write_summary(out: Path, args, sessions: pd.DataFrame, lat: pd.DataFrame, dec: pd.DataFrame,
                  trans: pd.DataFrame, evr: pd.DataFrame, srv: pd.DataFrame, acc: pd.DataFrame,
                  convs: dict, offset_info: str, figs: list[str], warnings: list[str], decision_us_all: dict):
    L = ["# Log analizi özeti", ""]
    L.append(f"Girdi: {', '.join(Path(p).name for p in args.logs)}; {len(sessions)} oturum, "
             f"{int(sessions['n_windows'].sum())} pencere "
             f"({int(sessions['n_inferred'].sum())} çıkarım, {int(sessions['n_silent'].sum())} sessiz).")
    if args.skip_first:
        L.append(f"Her oturumun ilk {args.skip_first} penceresi gecikme istatistiklerine alınmadı.")
    allr = lat[lat["session"] == "ALL"]
    if allr["mode"].nunique() <= 2:          # tek mod: "*" satırları aynı şeyi tekrarlar
        allr = allr[allr["mode"] != "*"]
    L += ["", "## Yol bazında gecikme (sessizlik hariç, tüm oturumlar)", "",
          "| Mod | Yol | n | Ortalama | Medyan | %95 | Std | Mel | Çıkarım | Ağ | Diğer | İstek başına gönderilen / alınan |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in allr.itertuples():
        L.append(f"| {'tümü' if r.mode == '*' else r.mode} | {r.path} | {r.n} | {fmt(r.total_ms_mean)} | "
                 f"{fmt(r.total_ms_median, 0)} | {fmt(r.total_ms_p95, 0)} | "
                 f"{fmt(r.total_ms_std)} | {fmt(r.mel_ms_mean)} | {fmt(r.inference_ms_mean, 2)} ({r.inference_source}) | "
                 f"{fmt(r.network_ms_mean)} | {fmt(r.other_ms_mean)} | "
                 f"{fmt(r.bytes_sent_mean, 0)} / {fmt(r.bytes_received_mean, 0)} bayt |")
    L += ["", "Süreler ms; Mel, çıkarım, ağ ve diğer sütunları ortalamadır. Ağ: cloud isteğinin tamamı (JSON oluşturma, "
              "gidiş, sunucu, dönüş). Cloud yolunda çıkarım süresi sunucunun bildirdiği değerdir ve ağ süresinin "
              "içindedir. Diğer: toplam − Mel − (cloud'da ağ, edge'de çıkarım)."]
    if np.isfinite(decision_us_all.get("median", np.nan)):
        L.append(f"Karar süresi (tüm kararlar, n={decision_us_all['n']}): medyan {decision_us_all['median']:.0f} µs, "
                 f"%95 {decision_us_all['p95']:.0f} µs, en yüksek {decision_us_all['max']:.0f} µs.")
    L += ["", "## Oturumlar", "",
          "| Oturum | Başlangıç | Mod | Süre (sn) | Pencere | Sessiz | Yol: n, medyan ms | Karar süresi medyan (µs) | "
          "RTT medyan / %95 (ms) | CPU baskısı medyan / %95 | Tüketim (mAh) | Ort. akım (mA) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in sessions.itertuples():
        paths = "; ".join(f"{r.path}: {r.n}, {fmt(r.total_ms_median, 0)}"
                          for r in lat[lat["session"] == s.session].itertuples()) or "–"
        L.append(f"| {s.session} | {s.start_local[11:]} | {s.mode} | {fmt(s.duration_s)} | {s.n_windows} | "
                 f"{s.n_silent} (%{100 * s.silence_ratio:.0f}) | {paths} | {fmt(s.decision_us_median, 0)} | "
                 f"{fmt(s.rtt_ms_median, 0)} / {fmt(s.rtt_ms_p95, 0)} | {fmt(s.cpu_pressure_pct_median)} / "
                 f"{fmt(s.cpu_pressure_pct_p95)} | {fmt(s.consumption_mah, 2)} | {fmt(s.mean_current_ma, 0)} |")
    L += ["", "Tüketim, `current_ua` sütununun zamana göre toplamından hesaplanır (pozitif = tüketim)."]
    for f, c in convs.items():
        L.append(f"- {f}: akım birimi {c['unit']}, tüketim işareti {'negatif' if c['discharge'] < 0 else 'pozitif'} "
                 f"— {c['sign_source']}.")
    if len(dec):
        L += ["", "## Karar ve gerekçe dağılımı", "",
              "| Oturum | Karar | Gerekçe | Yol | Düşüş (fallback) | n | Pay | Karar süresi medyan (µs) |",
              "|---|---|---|---|---|---|---|---|"]
        for r in dec.itertuples():
            L.append(f"| {r.session} | {r.adaptive_decision or '–'} | {r.adaptive_reason or '–'} | {r.path} | "
                     f"{r.cloud_fallback} | {r.n} | %{100 * r.share:.1f} | {fmt(r.decision_us_median, 0)} |")
    if len(trans):
        L += ["", "## Yol değişimleri", "",
              "Loglardan çıkarılır; olay dosyası gerekmez. Son sütun: RTT'nin yeni durumunu gösteren ilk ping "
              "örneğinden (RTT yoksa RTT'siz ilk satırdan) yeni yoldaki ilk pencerenin loglanmasına kadar geçen süre. "
              "Arada sessiz pencere varsa bu süre kararın değil, sesin geri gelmesinin süresidir.", "",
              "| Oturum | Zaman (sn) | Değişim | Gerekçe | RTT (ms) | RTT değişiminden yeni yola (ms) | Arada sessiz pencere |",
              "|---|---|---|---|---|---|---|"]
        for r in trans.itertuples():
            L.append(f"| {r.session} | {fmt(r.t_rel_s)} | {r.from_path} → {r.to_path} | {r.reason_after or '–'} | "
                     f"{fmt(r.rtt_ms_after, 0)} | {fmt(r.ms_since_rtt_sample, 0)} | {r.silent_windows_between} |")
    if evr is not None and len(evr):
        show_cpu = evr["ms_to_cpu_regime_change"].notna().any()
        L += ["", "## Olaylardan sonra tepki süresi", "", offset_info,
              "Süreler olayın uygulandığı andan ilgili satırın loglanmasına kadardır; tepki bir sonraki olaya kadar aranır.", "",
              "| Oturum | Olay | Zaman (sn) | RTT durumu değişimi (ms) | " + ("CPU eşiği geçişi (ms) | " if show_cpu else "") +
              "Yol değişimi (ms) | Değişim | Eski yolda kalan pencere (medyan ms) | Not |",
              "|---|---|---|---|---|---|---|---|" + ("---|" if show_cpu else "")]
        for r in evr.itertuples():
            chg = f"{r.path_before} → {r.path_after} ({r.reason_after})" if r.path_after else "–"
            old = f"{r.windows_on_old_path} ({fmt(r.old_path_total_ms_median, 0)})" if r.windows_on_old_path else "0"
            reg = f"{fmt(r.ms_to_rtt_regime_change, 0)} ({r.rtt_regime_before} → {r.rtt_regime_after})" \
                if r.rtt_regime_after else "–"
            val = "" if pd.isna(r.value) else f" {r.value:g}" if isinstance(r.value, float) else f" {r.value}"
            L.append(f"| {r.session} | {r.event}{val} | {fmt(r.t_rel_s)} | {reg} | "
                     + (f"{fmt(r.ms_to_cpu_regime_change, 0)} | " if show_cpu else "") +
                     f"{fmt(r.ms_to_path_change, 0)} | {chg} | {old} | {r.note_auto} |")
    if srv is not None and len(srv):
        L += ["", "## Sunucu eşleşmesi", "",
              "| Oturum | Telefon cloud isteği | Eşleşen | Sunucu çıkarım medyan (ms) | Sunucu işleyici medyan (ms) | "
              "Yapay gecikme medyan (ms) | Ağ − sunucu medyan (ms) | Saat farkı tahmini (ms) |",
              "|---|---|---|---|---|---|---|---|"]
        for r in srv.itertuples():
            if r.matched:
                L.append(f"| {r.session} | {r.phone_cloud_rows} | {r.matched} | {fmt(r.server_inference_ms_median, 2)} | "
                         f"{fmt(r.server_handler_ms_median, 2)} | {fmt(r.sim_delay_ms_median)} | "
                         f"{fmt(r.network_minus_server_ms_median)} | {fmt(r.clock_offset_est_ms, 0)} |")
            else:
                L.append(f"| {r.session} | {r.phone_cloud_rows} | 0 | – | – | – | – | – |")
    if acc is not None and len(acc):
        L += ["", "## Saha doğruluğu (çalma programı)", "",
              "Kayıt doğruluğu: çoğunluk oyu; kararsız (tüm pencereleri sessiz) kayıt yanlış sayılır. Aralık: %95, Wilson "
              "(kayıtlar bağımsız sayılır; aynı kaynaktan kayıtlar varsa gerçek aralık daha geniştir).", "",
              "| Oturum | Mod | Sınıf | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | "
              "Pencere doğruluğu (ham) | Pencere doğruluğu (zamansal katman) | Unknown payı |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        pct = lambda v: fmt(100 * v)  # noqa: E731
        for r in acc.itertuples():
            L.append(f"| {r.session} | {r.mode} | {r.label} | {r.clips} | {pct(r.clip_acc)} | "
                     f"{pct(r.clip_acc_ci_low)}–{pct(r.clip_acc_ci_high)} | {r.clips_without_decision} | {r.windows_inferred} | "
                     f"{pct(r.window_acc_raw)} | {pct(r.window_acc_final)} | {pct(r.window_unknown_share)} |")
    if warnings:
        L += ["", "## Uyarılar", ""] + [f"- {w}" for w in warnings]
    L += ["", "## Dosyalar", "", "Tablolar: " + ", ".join(sorted(p.name for p in out.glob("*.csv"))) + ".", "",
          "Şekiller (PNG ve PDF, 84 mm genişlik): " + ", ".join(sorted({f.rsplit('.', 1)[0] for f in figs})) + ".",
          "- fig_latency_by_path: kutu çeyrekleri (%25–%75), beyaz çizgi medyanı, bıyıklar %5–%95'i gösterir; "
          "uç değerler çizilmez.",
          "- fig_latency_breakdown: bileşenlerin ortalaması; çubuk ucundaki sayı ortalama toplam gecikmedir.",
          "- fig_timeline_<oturum>: üstte RTT (kesikli çizgi: eşik), ortada pencere başına gecikme (yola göre "
          "renkli; alttaki gri çizgiler sessiz pencereler), altta akım (pozitif = tüketim). Dikey çizgiler olay "
          "dosyasındaki olaylardır. Gecikme ekseni %99,5'lik dilimin 1,2 katında kesilir; üstündeki noktalar "
          "üst kenara çizilir."]
    (out / "ozet.md").write_text("\n".join(L) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="inference_log_*.csv dosyalarını analiz eder.")
    ap.add_argument("logs", nargs="+", help="bir ya da daha fazla inference_log_*.csv")
    ap.add_argument("--summary", nargs="*", default=[], help="session_summary_v2.csv dosyaları")
    ap.add_argument("--server-metrics", help="server_metrics.csv")
    ap.add_argument("--events", help="olay dosyası (timestamp_ms,event,value,note)")
    ap.add_argument("--schedule", nargs="+", help="çalma programı: program_*.csv (play_known_sounds.py)")
    ap.add_argument("--out", help="çıktı klasörü (varsayılan: analiz_ciktilari/<ilk log adı>)")
    ap.add_argument("--clock-offset-ms", type=float, default=None,
                    help="telefon saati - bilgisayar saati (ms); olay ve çalma zamanlarına eklenir")
    ap.add_argument("--gap-s", type=float, default=15.0, help="oturum ayırmak için satırlar arası en az boşluk")
    ap.add_argument("--rtt-threshold-ms", type=float, default=150.0, help="yalnızca raporlama için RTT eşiği")
    ap.add_argument("--cpu-threshold-pct", type=float, default=80.0, help="yalnızca raporlama için CPU baskısı eşiği")
    ap.add_argument("--event-horizon-s", type=float, default=60.0, help="olaydan sonra tepki aranan en uzun süre")
    ap.add_argument("--tz", default="Europe/Istanbul", help="yerel saat gösterimi için saat dilimi")
    ap.add_argument("--skip-first", type=int, default=0, help="her oturumun ilk N penceresini gecikme istatistiğine alma")
    ap.add_argument("--current-unit", choices=["auto", "uA", "mA"], default="auto")
    ap.add_argument("--discharge-sign", choices=["auto", "negative", "positive"], default="auto",
                    help="current_ua'da tüketimin işareti")
    ap.add_argument("--min-overlap", type=float, default=0.85, help="pencerenin kayda atanması için en az örtüşme payı")
    ap.add_argument("--lang", choices=["tr", "en"], default="tr", help="şekil etiketlerinin dili")
    ap.add_argument("--no-timelines", action="store_true", help="oturum zaman çizelgesi şekillerini üretme")
    args = ap.parse_args(argv)
    # Tümü boş olan sütunların medyanı (ör. RTT'siz satırlar) NaN döner; numpy'nin uyarısı gürültüdür.
    warnings_mod.filterwarnings("ignore", message="Mean of empty slice", category=RuntimeWarning)

    log_paths = [Path(p) for p in args.logs]
    out = Path(args.out) if args.out else Path("analiz_ciktilari") / log_paths[0].stem
    out.mkdir(parents=True, exist_ok=True)
    T = TEXT[args.lang]
    warnings: list[str] = []

    summary = load_summaries([Path(p) for p in args.summary]) if args.summary else None
    srv = load_server(Path(args.server_metrics)) if args.server_metrics else None

    # Oturumlar
    sessions: list[tuple[str, pd.DataFrame, dict, object]] = []
    convs: dict[str, dict] = {}
    for lp in log_paths:
        df = load_log(lp)
        if df.empty:
            warnings.append(f"{lp.name}: veri satırı yok.")
            continue
        conv = current_convention(df, args.current_unit, args.discharge_sign)
        convs[lp.name] = conv
        df = split_sessions(df, args.gap_s, summary)
        for _, d in df.groupby("_sess", sort=True):
            sessions.append(("", d.drop(columns="_sess").reset_index(drop=True), conv, None))
    if not sessions:
        print("Analiz edilecek satır yok.", file=sys.stderr)
        return 1
    sessions.sort(key=lambda s: s[1]["timestamp"].iloc[0])
    named = []
    for i, (_, d, conv, _) in enumerate(sessions, start=1):
        srow = None
        if summary is not None:
            first = d["timestamp"].iloc[0]
            c = summary[(summary["start_timestamp"] <= first) & (summary["end_timestamp"] + 2000 >= first)]
            if len(c):
                srow = c.iloc[(first - c["start_timestamp"]).abs().argmin()]
        named.append((f"S{i:02d}", d, conv, srow))

    # Sunucu eşleşmesi ve saat farkı
    srv_rows, offsets = [], []
    if srv is not None:
        for sid, d, _, _ in named:
            info, off = match_server(sid, d, srv)
            if info:
                srv_rows.append(info)
            if off is not None:
                offsets.append(off)
    if args.clock_offset_ms is not None:
        offset, offset_info = args.clock_offset_ms, f"Saat farkı (telefon − bilgisayar): {args.clock_offset_ms:.0f} ms, elle verildi."
    elif offsets:
        offset = float(np.median(offsets))
        offset_info = (f"Saat farkı (telefon − bilgisayar): {offset:.0f} ms, sunucu eşleşmesinden tahmin edildi "
                       f"(gidiş ve dönüş süreleri eşit varsayılarak; birkaç ms yanılabilir).")
    else:
        offset, offset_info = 0.0, "Saat farkı bilinmiyor; 0 ms varsayıldı."

    events = None
    if args.events:
        events = pd.read_csv(args.events, dtype={"event": str}, keep_default_na=True)
        on_phone = events["clock"].astype(str).str.lower().eq("phone") if "clock" in events.columns else False
        events["phone_ms"] = events["timestamp_ms"].astype(float) + np.where(on_phone, 0.0, offset)
        events["label"] = [event_label(e, v, T) for e, v in zip(events["event"], events["value"])]
        events = events.sort_values("phone_ms").reset_index(drop=True)
    programs = [load_program(Path(p)) for p in args.schedule or []]

    # Tablolar
    s_rows, l_rows, d_rows, t_rows, e_rows, a_rows, c_rows, f_rows = [], [], [], [], [], [], [], []
    for sid, d, conv, srow in named:
        r = session_row(sid, d, conv, srow, args.skip_first, args.tz)
        s_rows.append(r)
        l_rows += latency_rows(sid, d, args.skip_first)
        d_rows += decision_rows(sid, d)
        t_rows += transition_rows(sid, d, args.rtt_threshold_ms)
        if events is not None:
            e_rows += event_rows(sid, d, events, args.rtt_threshold_ms, args.cpu_threshold_pct,
                                 args.event_horizon_s)
        for prog in programs:
            measured = prog["meta"].get("clock_offset_ms")
            known = args.clock_offset_ms is None and measured is not None
            res = field_accuracy(sid, d, prog, measured if known else offset, args.min_overlap)
            if res is None:
                continue
            a_rows += res[0]
            c_rows += res[1]
            info = res[2]
            f_rows.append(info)
            tag = f"{sid} / {prog['name']}"
            if not np.isfinite(info["align_corr"]) or info["align_corr"] < MIN_ALIGN_CORR:
                warnings.append(f"{tag}: ses zarfıyla hizalama yapılamadı (ilinti {fmt(info['align_corr'], 2)}); "
                                f"pencere-kayıt eşlemesi yalnızca saat farkına dayanıyor.")
            elif not 0 <= info["align_lag_ms"] <= 500:
                warnings.append(f"{tag}: hizalama gecikmesi {info['align_lag_ms']:.0f} ms; beklenen 0–500 ms, saat farkını kontrol edin.")
            if info["clips_recorded"] < info["clips_in_program"]:
                warnings.append(f"{tag}: {info['clips_in_program'] - info['clips_recorded']} kayıt telefonun kaydı dışında "
                                f"çalındı, hesaba katılmadı.")
            if info["clips_without_window"]:
                warnings.append(f"{tag}: {info['clips_without_window']} kayda hiç pencere düşmedi (yanlış sayıldı).")
            if abs(info["ref_start_db"] - info["ref_end_db"]) > 2:
                warnings.append(f"{tag}: referans ses düzeyi baş ve son arasında "
                                f"{info['ref_end_db'] - info['ref_start_db']:+.1f} dB değişti.")
            if info["queue_ms_p95"] > 250:
                warnings.append(f"{tag}: kuyruk süresi uzun (%95 {info['queue_ms_p95']:.0f} ms); ses kaybı olabilir, eşleme güvenilmez.")
            if info["underflows"]:
                warnings.append(f"{tag}: çalma sırasında ses akışı {info['underflows']} kez boş kaldı.")
        if srow is not None and not r.get("rows_match_summary", True):
            warnings.append(f"{sid}: özet {r['summary_inference_count']} pencere sayıyor, logda {r['n_windows']} satır var.")
        if summary is not None and srow is None:
            warnings.append(f"{sid}: özet dosyasında karşılığı bulunamadı.")
        if np.isfinite(r["current_positive_share"]) and 0.02 < r["current_positive_share"] < 0.98:
            warnings.append(f"{sid}: akımın işareti oturum içinde değişiyor (satırların %{100 * r['current_positive_share']:.0f}'i "
                            f"pozitif); telefon şarja bağlı olabilir, tüketim sayısı temsilî değildir.")
        if np.isfinite(r["consumption_mah"]) and r["consumption_mah"] < 0:
            warnings.append(f"{sid}: akıma göre net tüketim negatif (batarya doluyor); işaret kuralını kontrol edin.")
    pooled = pd.concat([d.iloc[args.skip_first:] for _, d, _, _ in named], ignore_index=True)
    # Havuzlanmış satırlar: önce mod bazında (edge / cloud / adaptive ayrı), sonra tüm modlar ("*").
    for mode, g in pooled.groupby("mode", sort=True):
        l_rows += latency_rows("ALL", g, 0, mode=mode)
    l_rows += latency_rows("ALL", pooled, 0, mode="*")

    S = pd.DataFrame(s_rows)
    path_cols = sorted(c for c in S.columns if c.startswith("n_path_"))
    S[path_cols] = S[path_cols].fillna(0).astype(int)
    front = ["session", "log_file", "mode", "start_local", "start_ms", "end_ms", "duration_s", "n_windows",
             "n_silent", "n_inferred"] + path_cols
    S = S[front + [c for c in S.columns if c not in front]]
    LAT, DEC, TR = pd.DataFrame(l_rows), pd.DataFrame(d_rows), pd.DataFrame(t_rows)
    if LAT.empty:                                        # tüm pencereler sessiz
        LAT = pd.DataFrame(columns=["session", "mode", "path"])
    EV = pd.DataFrame(e_rows) if events is not None else None
    SRV = pd.DataFrame(srv_rows) if srv is not None else None
    ACC, CLIPS, FS = (pd.DataFrame(x) if programs else None for x in (a_rows, c_rows, f_rows))
    if programs and not f_rows:
        warnings.append("Çalma programı hiçbir oturumla örtüşmüyor; saha doğruluğu hesaplanmadı.")
    levels = [v for f in f_rows for v in (f["ref_start_db"],) if np.isfinite(v)]
    if len(levels) > 1 and max(levels) - min(levels) > 2:
        warnings.append(f"Referans ses düzeyi oturumlar arasında {max(levels) - min(levels):.1f} dB oynuyor; "
                        f"hoparlör düzeyi ya da telefonun konumu değişmiş olabilir.")
    for name, tbl in (("sessions", S), ("latency_by_path", LAT), ("decisions", DEC), ("transitions", TR),
                      ("event_response", EV), ("server_match", SRV), ("field_accuracy", ACC),
                      ("field_clips", CLIPS), ("field_sessions", FS)):
        if tbl is not None and (len(tbl) or name in ("sessions", "latency_by_path")):
            num = tbl.select_dtypes(include="float").columns
            tbl = tbl.copy()
            tbl[num] = tbl[num].round(3)
            tbl.to_csv(out / f"{name}.csv", index=False, encoding="utf-8")

    # Şekiller
    setup_style()
    inf = pooled[pooled["path"] != NO_INFERENCE]
    order = [p for p in ("edge", "cloud") if p in set(inf["path"])] + \
            sorted(p for p in set(inf["path"]) if p not in ("edge", "cloud"))
    figs: list[str] = []
    if len(inf):
        figs += fig_latency_by_path(inf, order, T, out)
        figs += fig_latency_breakdown(inf, order, T, out)
    if not args.no_timelines:
        for sid, d, conv, _ in named:
            if len(d) >= 8:
                figs += fig_timeline(sid, d, order, conv, events, args.rtt_threshold_ms, T, out)

    du = pooled.loc[pooled["adaptive_decision"] != "", "decision_us"].dropna()
    du_all = {"n": len(du), "median": du.median(), "p95": float(np.percentile(du, 95)), "max": du.max()} \
        if len(du) else {}
    write_summary(out, args, S, LAT, DEC, TR, EV, SRV, ACC, convs, offset_info, figs, warnings, du_all)
    print(f"{len(named)} oturum, {len(pooled)} pencere -> {out}")
    for w in warnings:
        print("UYARI:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
