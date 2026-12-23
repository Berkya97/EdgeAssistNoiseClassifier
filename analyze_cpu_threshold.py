"""7.2 (CPU eşiği): yük programlı kayıtlardan basamak ve düzey tabloları.

    python analyze_cpu_threshold.py olcum_loglari/<tarih>_cpu_esigi/<mod>_<oturum> [...] [--out KLASOR] [--settle 4]

Her kayıt run_measurement.py --load-levels ile alınmış olmalı: run.json içinde load_plan (istenen sıra) ve load_steps
(telefonun bildirdiği geçiş anları) bulunur. Satırlar basamaklara, pencerenin işlenmeye başladığı ana göre
(timestamp - total_latency_ms, telefon saati) atanır; düzey sütunları (load_threads, load_duty_pct) yalnızca sağlama içindir.

CPU baskısı son 4 örneğin (saniyede 1) ortalamasıdır, bu yüzden her basamağın ilk --settle saniyesi atılır. Gecikme
yalnızca çıkarım yapılan pencerelerde (path != none) hesaplanır; sessiz pencereler baskı ve kuyruk için kullanılır.

Gecikme yalnızca kaydın kendi yolundaki pencerelerde hesaplanır (edge / cloud_raw / cloud); cloud isteği başarısız
olup cihaza düşen pencereler ayrıca sayılır.

Bozulan basamaklar düzey istatistiklerine girmez. Bir basamak, süresi içinde işlenen pencerelerden herhangi birinde
mikrofon sessize alınmışsa (rms tam 0), uygulamanın ağı yoksa (network_type NONE) ya da cloud isteği başarısız olmuşsa
bozuk sayılır. Kural yalnızca telefonun logundaki bu üç alana bakar, gecikmeye bakmaz. Bu durum telefonun ekranı
kapanınca oluşur: uygulama arka plana düşer, birkaç saniye içinde mikrofonu sessize alınır ve ağı kesilir. Bozuk
basamaklar basamaklar.csv içinde excluded sütunuyla durur; --keep-disturbed hepsini hesaba katar (duyarlılık için).

Birden çok kayıt verilirse (edge, cloud + ham ses, cloud + Mel) yollar düzey düzey karşılaştırılır:
    karsilastirma.csv     Edge - diğer yol gecikme farkı, %95 güven aralığıyla (basamak bloklu bootstrap: önce
                          basamaklar, sonra basamak içindeki pencereler yeniden örneklenir; pencereler bağımsız sayılmaz)
    baski_dilimleri.csv   pencereler ölçülen CPU baskısına göre dilimlenir (kuralın gördüğü büyüklük)
    fig_cpu_esigi.png/pdf gecikme - yük düzeyi ve gecikme - CPU baskısı

Çıktı (--out, varsayılan analiz_ciktilari/cpu_esigi/<senaryo>/): basamaklar.csv, duzeyler.csv, ozet.json, ozet.md
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
STRIDE_MS = 250.0
CPU_THRESHOLD = 80.0                                         # varsayılan kuraldaki eşik (yalnızca gösterim için)
PATH_OF = {"edge": "edge", "cloud_raw": "cloud_raw", "cloud_mel": "cloud"}      # kayıt etiketi -> logdaki path değeri
KEEP_DISTURBED = False                                        # --keep-disturbed
NAME = {"tr": {"edge": "Edge", "cloud_raw": "Cloud, ham ses", "cloud_mel": "Cloud, Mel"},
        "en": {"edge": "Edge", "cloud_raw": "Cloud, raw audio", "cloud_mel": "Cloud, Mel"}}


def load_run(folder: Path) -> dict:
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    if not run.get("load_plan") or not run.get("load_steps"):
        raise SystemExit(f"{folder}: yük programı yok (run.json içinde load_plan / load_steps)")
    df = pd.read_csv(folder / "telefon" / f"inference_log_{run['session_id']}.csv")
    df = df.sort_values("window_index").reset_index(drop=True)
    df["t_start"] = df["timestamp"] - df["total_latency_ms"]            # işlenmeye başladığı an, telefon saati (ms)
    df["inferred"] = df["path"] != "none"
    df["lost_before"] = (df["window_index"].diff().fillna(1) - 1).clip(lower=0)    # bu satırdan önce atlanan pencere
    order = run["load_plan"]["order_threads_duty"]
    tr = {s["index"]: s for s in run["load_steps"]}
    if sorted(tr) != list(range(2 * len(order) + 2)):
        raise SystemExit(f"{folder}: {len(tr)} geçiş var, {2 * len(order) + 2} bekleniyordu (kayıt program bitmeden durmuş olabilir)")
    steps = []
    for k, (n, d) in enumerate(order):
        a, b = tr[1 + 2 * k], tr[2 + 2 * k]
        if (a["threads"], a["duty_percent"]) != (n, d):
            raise SystemExit(f"{folder}: basamak {k} telefonda {a['threads']}@{a['duty_percent']}, planda {n}@{d}")
        steps.append({"step": k, "threads": n, "duty": d, "t0": a["timestamp"], "t1": b["timestamp"]})
    for s in steps:                                          # bozulan basamak: yalnızca logdaki üç alana bakılır
        w = df[(df["t_start"] >= s["t0"]) & (df["t_start"] < s["t1"])]
        why = {"mikrofon_sessiz": int((w["rms"] == 0).sum()), "ag_yok": int((w["network_type"] == "NONE").sum()),
               "cloud_istegi_basarisiz": int((w["cloud_fallback"] > 0).sum())}
        s["bad"] = {k: v for k, v in why.items() if v}
    late = [s["actual_offset_ms"] - s["planned_offset_ms"] for s in run["load_steps"]]
    label = run["mode"] if run["mode"] == "edge" else f"{run['mode']}_{run['config']['cloud_path']}"
    if label not in PATH_OF:
        raise SystemExit(f"{folder}: '{label}' kaydı bu analizde yok (edge ya da cloud olmalı)")
    df["on_path"] = df["path"] == PATH_OF[label]             # gecikme yalnızca kaydın kendi yolunda
    return {"folder": folder, "run": run, "df": df, "steps": steps, "late_ms": late, "label": label}


def q(x, p):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    return float(np.percentile(x, p)) if len(x) else float("nan")


def good_steps(r: dict) -> list:
    return [s for s in r["steps"] if KEEP_DISTURBED or not s["bad"]]


def summarize(g: pd.DataFrame) -> dict:
    """g: bir basamağın (ya da bir düzeyin birleştirilmiş basamaklarının) oturmuş satırları."""
    inf = g[g["on_path"]]
    return {
        "n": len(g), "n_inferred": len(inf), "n_other_path": int((g["inferred"] & ~g["on_path"]).sum()),
        "pressure_med": q(g["cpu_pressure_pct"], 50), "pressure_p10": q(g["cpu_pressure_pct"], 10), "pressure_p90": q(g["cpu_pressure_pct"], 90),
        "proc_cpu_med": q(g["proc_cpu_pct"], 50),
        "latency_med": q(inf["total_latency_ms"], 50), "latency_p95": q(inf["total_latency_ms"], 95),
        "mel_med": q(inf["mel_extraction_ms"], 50), "inference_med": q(inf["inference_ms"], 50), "network_med": q(inf["network_ms"], 50),
        "queue_med": q(g["queue_ms"], 50), "queue_max": q(g["queue_ms"], 100),
        "temp_c": q(g["battery_temp_c"], 50),
    }


def step_table(r: dict, settle_s: float) -> pd.DataFrame:
    df, rows = r["df"], []
    for s in r["steps"]:
        whole = df[(df["t_start"] >= s["t0"]) & (df["t_start"] < s["t1"])]
        g = whole[whole["t_start"] >= s["t0"] + settle_s * 1000]
        wrong = int(((g["load_threads"] != s["threads"]) | (g["load_duty_pct"] != s["duty"])).sum())
        rows.append({"run": r["label"], **{k: s[k] for k in ("step", "threads", "duty")}, "seconds": (s["t1"] - s["t0"]) / 1000,
                     "t_s": round((s["t0"] - r["run"]["session_id"]) / 1000, 1), "excluded": bool(s["bad"]) and not KEEP_DISTURBED,
                     "disturbed": "/".join(f"{k}:{v}" for k, v in s["bad"].items()),
                     **summarize(g), "lost_windows": int(whole["lost_before"].sum()), "level_mismatch_rows": wrong})
    return pd.DataFrame(rows)


def level_table(r: dict, settle_s: float) -> pd.DataFrame:
    df, rows = r["df"], []
    levels = sorted({(s["threads"], s["duty"]) for s in r["steps"]}, key=lambda v: (v[0] * v[1], v[0]))
    for n, d in levels:
        parts = [df[(df["t_start"] >= s["t0"] + settle_s * 1000) & (df["t_start"] < s["t1"])] for s in good_steps(r) if (s["threads"], s["duty"]) == (n, d)]
        total = sum((s["threads"], s["duty"]) == (n, d) for s in r["steps"])
        per_step = [summarize(p) for p in parts]

        def span(key, f):
            v = [p[key] for p in per_step if not np.isnan(p[key])]
            return float(f(v)) if v else float("nan")

        rows.append({"run": r["label"], "threads": n, "duty": d, "reps": len(parts), "reps_excluded": total - len(parts),
                     **summarize(pd.concat(parts) if parts else df.iloc[0:0]),
                     "latency_med_min": span("latency_med", min), "latency_med_max": span("latency_med", max),
                     "pressure_med_min": span("pressure_med", min), "pressure_med_max": span("pressure_med", max)})
    return pd.DataFrame(rows)


def level_key(v):
    return (v[0] * v[1], v[0])


def step_latencies(r: dict, settle_s: float) -> dict:
    """düzey -> her tekrar için o basamağın (oturmuş, kendi yolundaki) gecikmeleri."""
    df, out = r["df"], {}
    for s in good_steps(r):
        g = df[(df["t_start"] >= s["t0"] + settle_s * 1000) & (df["t_start"] < s["t1"]) & df["on_path"]]
        out.setdefault((s["threads"], s["duty"]), []).append(g["total_latency_ms"].to_numpy(dtype=float))
    return out


def boot_diff(a_steps: list, b_steps: list, n_boot: int, seed: int):
    """median(a) - median(b); basamaklar, sonra basamak içindeki pencereler yeniden örneklenir."""
    a_steps, b_steps = [x for x in a_steps if len(x)], [x for x in b_steps if len(x)]
    if not a_steps or not b_steps:
        return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(seed)

    def one(steps):
        pick = rng.integers(0, len(steps), len(steps))
        return np.median(np.concatenate([rng.choice(steps[j], len(steps[j])) for j in pick]))

    d = np.array([one(a_steps) - one(b_steps) for _ in range(n_boot)])
    return float(np.median(np.concatenate(a_steps)) - np.median(np.concatenate(b_steps))), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def compare(runs: dict, levels: pd.DataFrame, settle_s: float, n_boot: int) -> pd.DataFrame:
    """Edge ile diğer yollar, düzey düzey. Pozitif fark: Edge daha yavaş."""
    lat = {k: step_latencies(r, settle_s) for k, r in runs.items()}
    L = levels.set_index(["run", "threads", "duty"])
    rows = []
    for other in [k for k in ("cloud_raw", "cloud_mel") if k in runs]:
        for i, lv in enumerate(sorted(set(lat["edge"]) & set(lat[other]), key=level_key)):
            d, lo, hi = boot_diff(lat["edge"][lv], lat[other][lv], n_boot, 1000 + i)
            e_reps = [float(np.median(x)) for x in lat["edge"][lv] if len(x)]
            o_reps = [float(np.median(x)) for x in lat[other][lv] if len(x)]
            verdict = "veri_yok" if np.isnan(d) else "edge_hizli" if hi < 0 else "diger_hizli" if lo > 0 else "ayirt_edilemiyor"
            rows.append({"other": other, "threads": lv[0], "duty": lv[1], "edge_reps": len(e_reps), "other_reps": len(o_reps),
                         "edge_latency": L.loc[("edge", *lv), "latency_med"], "other_latency": L.loc[(other, *lv), "latency_med"],
                         "edge_minus_other": d, "ci_lo": lo, "ci_hi": hi, "verdict": verdict,
                         "reps_separate": bool(e_reps and o_reps and (max(e_reps) < min(o_reps) or min(e_reps) > max(o_reps))),
                         "edge_pressure": L.loc[("edge", *lv), "pressure_med"], "other_pressure": L.loc[(other, *lv), "pressure_med"]})
    return pd.DataFrame(rows)


def pressure_bins(runs: dict, settle_s: float) -> pd.DataFrame:
    """Oturmuş pencereler, satırın kendi CPU baskısına göre 10 puanlık dilimlerde."""
    rows = []
    for k, r in runs.items():
        df = r["df"]
        parts = [df[(df["t_start"] >= s["t0"] + settle_s * 1000) & (df["t_start"] < s["t1"])] for s in good_steps(r)]
        if not parts:
            continue
        g = pd.concat(parts)
        g = g[g["on_path"] & g["cpu_pressure_pct"].notna()]
        g = g.assign(bin=np.minimum((g["cpu_pressure_pct"] // 10 * 10).astype(int), 90))
        for b, x in g.groupby("bin"):
            by_level = x.groupby("load_threads")["total_latency_ms"].median()
            rows.append({"run": k, "pressure_from": int(b), "pressure_to": int(b) + 10, "n": len(x), "levels": "/".join(str(int(v)) for v in by_level.index),
                         "latency_med": q(x["total_latency_ms"], 50), "latency_p25": q(x["total_latency_ms"], 25), "latency_p75": q(x["total_latency_ms"], 75),
                         "level_median_min": float(by_level.min()), "level_median_max": float(by_level.max())})
    return pd.DataFrame(rows)


def figure(runs: dict, levels: pd.DataFrame, out: Path, lang: str) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    import analyze_logs as al

    tr = lang == "tr"
    al.setup_style()
    order = [PATH_OF[k] for k in ("edge", "cloud_mel", "cloud_raw") if k in runs]
    keys = [k for k in ("edge", "cloud_mel", "cloud_raw") if k in runs]
    lv = sorted({(t, d) for t, d in zip(levels["threads"], levels["duty"])}, key=level_key)
    pos = {v: i for i, v in enumerate(lv)}
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(al.SINGLE_COL_IN, 4.5), gridspec_kw={"hspace": 0.42})
    top = 0.0
    for k in keys:
        g = levels[levels["run"] == k].copy()
        g["key"] = [level_key(v) for v in zip(g["threads"], g["duty"])]
        g = g.sort_values("key")
        c = al.path_color(PATH_OF[k], order)
        x1 = [pos[v] for v in zip(g["threads"], g["duty"])]
        y = g["latency_med"].to_numpy()
        err = [y - g["latency_med_min"].to_numpy(), g["latency_med_max"].to_numpy() - y]
        a1.errorbar(x1, y, yerr=err, fmt="o-", ms=4, lw=1.4, color=c, mec="white", mew=0.7, elinewidth=0.9, capsize=0,
                    label=NAME[lang][k], zorder=3)
        # Baskı ekseninde noktalar düzey sırasıyla ince bir çizgiyle bağlanır: baskı yükle tekdüze artmayabilir.
        a2.plot(g["pressure_med"].to_numpy(), y, color=c, lw=0.7, alpha=0.45, zorder=2)
        a2.errorbar(g["pressure_med"].to_numpy(), y, yerr=err, fmt="o", ms=4, color=c, mec="white", mew=0.7, elinewidth=0.9, capsize=0, zorder=3)
        top = max(top, float(np.nanmax(g["latency_med_max"])))
    for ax in (a1, a2):
        ax.set_ylim(0, top * 1.08)
        ax.set_ylabel("Pencere başına gecikme (ms)" if tr else "Latency per window (ms)")
    a1.set_xticks(range(len(lv)))
    a1.set_xticklabels([str(t) if d == 100 else f"{t}@{d}" for t, d in lv])
    a1.set_xlabel("Yapay yük (meşgul iş parçacığı)" if tr else "Synthetic load (busy threads)")
    a1.legend(loc="upper left", handlelength=1.6, borderaxespad=0.2)
    a2.set_xlim(0, 100)
    a2.axvline(CPU_THRESHOLD, color=al.INK2, lw=0.8, ls=(0, (1, 2)))
    a2.text(CPU_THRESHOLD - 1.5, top * 1.06, ("eşik %80" if tr else "threshold 80%"), color=al.INK2, ha="right", va="top", fontsize=6.5)
    a2.set_xlabel("Ölçülen CPU baskısı (%), düzey ortancası" if tr else "Measured CPU pressure (%), level median")
    return al.save(fig, out, "fig_cpu_esigi")


def tr_num(v, nd=0):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−")


def write_summary(out: Path, runs: dict, info: list, levels: pd.DataFrame, cmp: pd.DataFrame, bins: pd.DataFrame, settle_s: float, figs: list) -> None:
    T = NAME["tr"]
    keys = [k for k in ("edge", "cloud_raw", "cloud_mel") if k in runs]
    lv = sorted({(t, d) for t, d in zip(levels["threads"], levels["duty"])}, key=level_key)
    L = levels.set_index(["run", "threads", "duty"])
    md = ["# CPU eşiği (7.2): yük altında yolların gecikmesi", "",
          f"Her basamağın ilk {tr_num(settle_s, 1)} sn'si atıldı. Gecikme: ortanca [tekrar ortancalarının en küçüğü–en büyüğü], ms. "
          "Baskı: o kayıtta ölçülen CPU baskısının ortancası, %.", "",
          "Tekrar / n: hesaba giren basamak sayısı ve bu basamaklardaki çıkarım sayısı.", "",
          "| İş parçacığı | " + " | ".join(f"{T[k]}: gecikme | baskı | tekrar / n" for k in keys) + " |", "|---|" + "---|---|---|" * len(keys)]
    for t, d in lv:
        cells = []
        for k in keys:
            x = L.loc[(k, t, d)]
            cells.append(f"{tr_num(x['latency_med'])} [{tr_num(x['latency_med_min'])}–{tr_num(x['latency_med_max'])}] | {tr_num(x['pressure_med'])} | {int(x['reps'])} / {int(x['n_inferred'])}")
        md.append(f"| {t if d == 100 else f'{t}@{d}'} | " + " | ".join(cells) + " |")
    if len(cmp):
        md += ["", "## Edge ile karşılaştırma", "",
               "Fark = Edge − diğer yol (ms); pozitifse Edge daha yavaş. %95 güven aralığı basamak bloklu bootstrap ile.", "",
               "| Diğer yol | İş parçacığı | Fark (ms) | %95 GA | Sonuç | Tekrarlar ayrık mı | Edge kaydında baskı (%) |", "|---|---|---|---|---|---|---|"]
        word = {"edge_hizli": "Edge hızlı", "diger_hizli": "diğer yol hızlı", "ayirt_edilemiyor": "ayırt edilemiyor", "veri_yok": "veri yok"}
        for _, x in cmp.iterrows():
            md.append(f"| {T[x['other']]} | {x['threads'] if x['duty'] == 100 else str(x['threads']) + '@' + str(x['duty'])} | {tr_num(x['edge_minus_other'], 1)} | "
                      f"{tr_num(x['ci_lo'], 1)} … {tr_num(x['ci_hi'], 1)} | {word[x['verdict']]} | {'evet' if x['reps_separate'] else 'hayır'} | {tr_num(x['edge_pressure'])} |")
    if len(bins):
        md += ["", "## Ölçülen baskıya göre (pencere bazında)", "",
               "Pencereler kendi satırlarındaki baskıya göre dilimlendi. 'Düzey ortancaları' o dilime düşen yük düzeylerinin "
               "gecikme ortancalarının aralığıdır: aynı baskı okumasının hangi gecikmelere karşılık gelebildiğini gösterir.", "",
               "| Kayıt | Baskı (%) | n | Gecikme, ortanca (ms) | Düzey ortancaları (ms) | Dilime düşen düzeyler |", "|---|---|---|---|---|---|"]
        for _, x in bins.iterrows():
            md.append(f"| {T[x['run']]} | {x['pressure_from']}–{x['pressure_to']} | {x['n']} | {tr_num(x['latency_med'])} | "
                      f"{tr_num(x['level_median_min'])}–{tr_num(x['level_median_max'])} | {x['levels']} |")
    bad = [(i["run"], b) for i in info for b in i["steps_disturbed"]]
    if bad:
        why = {"mikrofon_sessiz": "mikrofon sessiz", "ag_yok": "ağ yok", "cloud_istegi_basarisiz": "cloud isteği başarısız"}
        md += ["", "## Bozulan basamaklar" + (" (hesaba katıldı: --keep-disturbed)" if KEEP_DISTURBED else " (hesaba girmedi)"), "",
               "Basamak içinde mikrofonu sessize alınmış (rms tam 0), ağı olmayan ya da cloud isteği başarısız olan pencere var. "
               "Sayılar o basamaktaki pencere sayısıdır.", "",
               "| Kayıt | Basamağın başı (sn) | İş parçacığı | Neden |", "|---|---|---|---|"]
        for k, b in bad:
            md.append(f"| {T[k]} | {tr_num(b['t_s'], 1)} | {b['threads']} | " + ", ".join(f"{why[n]} {v}" for n, v in b["why"].items()) + " |")
    md += ["", "## Kayıtlar", "", "| Kayıt | Klasör | Satır | Kayıp pencere | En uzun kuyruk (ms) | Cihaza düşen | Geçiş gecikmesi, en çok (ms) | Sıcaklık (°C) |", "|---|---|---|---|---|---|---|---|"]
    for i in info:
        md.append(f"| {T[i['run']]} | `{i['folder']}` | {i['rows']} | {i['lost_windows']} | {tr_num(i['queue_max_ms'])} | {i['cloud_fallback_rows']} | "
                  f"{i['transition_late_ms_max']} | {tr_num(i['temp_start_c'])} → {tr_num(i['temp_end_c'])} |")
    if figs:
        md += ["", "Şekil: " + ", ".join(f"`{f}`" for f in figs)]
    (out / "ozet.md").write_bytes(("\n".join(md) + "\n").encode("utf-8"))


def overall(r: dict) -> dict:
    df, run = r["df"], r["run"]
    dur = (df["timestamp"].iloc[-1] - df["timestamp"].iloc[0]) / 1000
    return {"run": r["label"], "folder": (r["folder"].relative_to(BASE) if r["folder"].is_relative_to(BASE) else r["folder"]).as_posix(),
            "session_id": run["session_id"], "rows": len(df), "duration_s": round(dur, 1), "expected_windows": int(dur * 1000 / STRIDE_MS) + 1,
            "lost_windows": int(df["lost_before"].sum()), "queue_max_ms": q(df["queue_ms"], 100),
            "transition_late_ms_max": max(r["late_ms"]), "temp_start_c": float(df["battery_temp_c"].iloc[0]), "temp_end_c": float(df["battery_temp_c"].iloc[-1]),
            "temp_max_c": float(df["battery_temp_c"].max()), "cloud_fallback_rows": int(df["cloud_fallback"].sum()),
            "fold": run["program_info"].get("fold"), "levels": run["load_plan"]["levels"], "hold_s": run["load_plan"]["hold_s"],
            "rest_s": run["load_plan"]["rest_s"], "order_mode": run["load_plan"]["order_mode"],
            "steps_total": len(r["steps"]), "steps_used": len(good_steps(r)),
            "steps_disturbed": [{"step": s["step"], "t_s": round((s["t0"] - run["session_id"]) / 1000, 1), "threads": s["threads"], "duty": s["duty"],
                                 "why": s["bad"]} for s in r["steps"] if s["bad"]]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="+", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--settle", type=float, default=4.0, help="her basamağın başından atılan süre, sn")
    ap.add_argument("--boot", type=int, default=4000)
    ap.add_argument("--lang", choices=["tr", "en"], default="tr", help="şekil dili")
    ap.add_argument("--keep-disturbed", action="store_true", help="bozulan basamakları da hesaba kat (duyarlılık için)")
    a = ap.parse_args()
    global KEEP_DISTURBED
    KEEP_DISTURBED = a.keep_disturbed
    sys.stdout.reconfigure(encoding="utf-8")
    pd.set_option("display.width", 250)
    runs = [load_run(f.resolve()) for f in a.folders]
    out = a.out or BASE / "analiz_ciktilari" / "cpu_esigi" / runs[0]["run"]["scenario"]
    out.mkdir(parents=True, exist_ok=True)
    steps = pd.concat([step_table(r, a.settle) for r in runs], ignore_index=True)
    levels = pd.concat([level_table(r, a.settle) for r in runs], ignore_index=True)
    info = [overall(r) for r in runs]
    steps.round(2).to_csv(out / "basamaklar.csv", index=False)
    levels.round(2).to_csv(out / "duzeyler.csv", index=False)
    by_label = {r["label"]: r for r in runs}
    if len(by_label) != len(runs):
        raise SystemExit("Aynı yoldan birden çok kayıt verildi; her yol için bir kayıt bekleniyor")
    cmp = compare(by_label, levels, a.settle, a.boot) if "edge" in by_label and len(by_label) > 1 else pd.DataFrame()
    bins = pressure_bins(by_label, a.settle)
    if len(cmp):
        cmp.round(2).to_csv(out / "karsilastirma.csv", index=False)
    bins.round(2).to_csv(out / "baski_dilimleri.csv", index=False)
    figs = figure(by_label, levels, out, a.lang)
    write_summary(out, by_label, info, levels, cmp, bins, a.settle, figs)
    (out / "ozet.json").write_text(json.dumps({"settle_s": a.settle, "bootstrap": a.boot, "runs": info}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for i in info:
        print(json.dumps({k: v for k, v in i.items() if k != "steps_disturbed"}, ensure_ascii=False))
        for b in i["steps_disturbed"]:
            print(f"   bozulan basamak: {b['t_s']:6.1f} sn, {b['threads']} iş parçacığı, {b['why']}" + ("" if KEEP_DISTURBED else " -> hesaba girmedi"))
    cols = ["run", "threads", "duty", "reps", "n", "n_inferred", "pressure_med", "pressure_med_min", "pressure_med_max", "proc_cpu_med",
            "latency_med", "latency_p95", "mel_med", "inference_med", "queue_med", "queue_max", "temp_c"]
    print(levels[cols].round(1).to_string(index=False))
    bad = steps[(steps["level_mismatch_rows"] > 0) | (steps["lost_windows"] > 0)]
    if len(bad):
        print("\nDüzeyi tutmayan satır ya da kayıp pencere olan basamaklar:")
        print(bad[["run", "step", "threads", "duty", "n", "level_mismatch_rows", "lost_windows", "queue_max"]].round(1).to_string(index=False))
    if len(cmp):
        print("\nEdge - diğer yol (ms):")
        print(cmp[["other", "threads", "edge_latency", "other_latency", "edge_minus_other", "ci_lo", "ci_hi", "verdict", "edge_reps", "other_reps", "reps_separate", "edge_pressure", "other_pressure"]].round(1).to_string(index=False))
    print(f"\nÇıktı: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
