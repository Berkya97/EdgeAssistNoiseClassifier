"""Pil tüketimi karşılaştırması (YAPILACAKLAR 7.5): mod başına tekrarlı, şarjsız kayıtlar.

    python analyze_battery.py <kayıt klasörü> [<kayıt klasörü> ...] --out analiz_ciktilari/batarya/<ad>

Girdi: run_measurement.py --battery ile alınmış kayıt klasörleri (run.json, telefon/inference_log_*.csv, program_*).
Klasörlerin sırası önemli değildir.

Tanımlar (ölçümden önce sabitlendi)
    Pencere     ilk kaydın çalmaya başladığı andan sonraki --window-min dakika (varsayılan 30); bütün kayıtlarda aynı uzunluk.
                Zaman: log satırının yazıldığı an (timestamp) eksi telefon - bilgisayar saat farkı.
    Akım        logdaki current_ua (telefonun pil ölçeri; yaklaşık 1 sn'de bir yenilenir). Her satırdaki değer bir sonraki
                satıra kadar geçerli sayılır ve zamana göre toplanır (analyze_logs.integrate_current). Birim ve işaret
                her kayıtta ayrı belirlenir ve aynı çıkmalıdır; --current-unit / --discharge-sign ile elle verilebilir.
    Tüketim     pencere içindeki akım toplamı (mAh); ortalama akım = tüketim / süre. Enerji = akım x gerilim toplamı (mWh),
                ortalama güç = enerji / süre. Bütün cihazın tüketimidir (ekran, Wi-Fi, uygulama birlikte).
    Şarj sayacı pencerenin başındaki ve sonundaki charge_uah farkı; bu telefonda yaklaşık %1'lik adımlarla değişir, yalnızca
                kaba sağlamadır.
    Blok, sıra  run.json notundaki "blok N" ve "sıra M"; yoksa kayıtlar zamana göre üçerli bloklara ayrılır.
    Geçerli     pencere tam (log pencerenin sonuna kadar sürüyor), telefon önce ve sonra şarjda değil, pencere içinde
                pozitif (şarj yönünde) akım payı %1'in altında, ekran olayı ve bozuk satır yok, çalma tam.
    Mod özeti   geçerli kayıtların ortalaması, en azı, en çoğu ve standart sapması (n - 1).
    Karar       iki modun kayıt aralıkları (en az - en çok) örtüşmüyorsa "farklı", örtüşüyorsa "ayırt edilemiyor".
                Tekrar sayısı az olduğu için anlamlılık sınaması yapılmaz. Blok içi fark: aynı bloktaki iki kaydın farkı.

Çıktı (--out)
    kayitlar.csv   kayıt başına tüketim ve denetimler      modlar.csv   mod başına özet
    farklar.csv    mod çiftleri: fark, blok içi farklar, karar
    dakikalar.csv  kayıt x dakika ortalama akım ve güç      fig_batarya.png/pdf, ozet.md, ozet.json
"""
from __future__ import annotations

import argparse
import json
import re
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import analyze_logs as al  # noqa: E402

NO = al.NO_INFERENCE
MODES = ["edge", "cloud", "adaptive"]
MODE_TR = {"edge": "Edge", "cloud": "Cloud", "adaptive": "Adaptive"}
CLOUD_PATHS = ("cloud", "cloud_raw")
STRIDE_MS = 250.0


def load(folder: Path, window_ms: float) -> dict:
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    prog = al.load_program(next(folder.glob("program_*.csv")))
    off = float(prog["meta"]["clock_offset_ms"])
    d = al.load_log(next((folder / "telefon").glob("inference_log_*.csv"))).sort_values("timestamp").reset_index(drop=True)
    sched = prog["sched"]
    clips = sched[sched["label"] != al.REFERENCE]
    t0 = float(clips["start_ms"].min())
    d["t_pc"] = d["timestamp"] - off
    w = d[(d["t_pc"] >= t0) & (d["t_pc"] <= t0 + window_ms)].copy()
    note = str(run.get("note", ""))
    blk, pos = re.search(r"blok\s*(\d+)", note), re.search(r"sıra\s*(\d+)", note)
    return {"folder": folder, "run": run, "log": d, "win": w, "t0": t0, "off": off,
            "block": int(blk.group(1)) if blk else None, "pos": int(pos.group(1)) if pos else None,
            "covered_ms": float(d["t_pc"].max() - t0) if len(d) else 0.0}


def common_convention(runs: list[dict], unit: str, sign: str) -> dict:
    """Akımın birimi ve işareti: her kayıtta ayrı belirlenir, kanıtı olan kayıtlar aynı sonucu vermelidir.

    Kayıtlar birleştirilip bakılmaz: sonraki blok daha yüksek pil düzeyiyle başlayınca pil doluyormuş gibi görünür.
    """
    each = [al.current_convention(r["win"], unit, sign) for r in runs]
    known = [c for c in each if not c["sign_source"].startswith("varsayım") and c["unit"] != "yok"] or each
    if len({(c["unit"], c["discharge"]) for c in known}) > 1:
        raise SystemExit("Kayıtlar akımın birimi ya da işareti için farklı sonuç veriyor; --current-unit ve --discharge-sign ile elle ver: "
                         + "; ".join(f"{r['folder'].name}: {c['unit']} {c['discharge']} {c['sign_source']}" for r, c in zip(runs, each)))
    return known[0]


def record_row(r: dict, conv: dict, window_ms: float) -> dict:
    run, w, d = r["run"], r["win"], r["log"]
    it = al.integrate_current(w, conv)
    span_h = (w["timestamp"].iloc[-1] - w["timestamp"].iloc[0]) / 3.6e6 if len(w) > 1 else np.nan
    cur = w["current_ua"].dropna() * conv["scale"] * conv["discharge"]            # pozitif = tüketim (mA)
    inf = w[w["path"] != NO]
    pw = run.get("phone_power") or {}
    before, after = pw.get("before") or {}, pw.get("after") or {}
    scr = run.get("phone_screen") or {}
    bad = (scr.get("disturbed") or {})
    chg = w["charge_uah"].dropna()
    complete = r["covered_ms"] >= window_ms
    charging_share = float((cur < 0).mean()) if len(cur) else np.nan
    expected = int(round((w["t_pc"].max() - w["t_pc"].min()) / STRIDE_MS)) + 1 if len(w) else 0
    checks = {
        "pencere tam": complete,
        "şarjda değil (önce/sonra)": bool(pw.get("unplugged_before_and_after")),
        "şarj yönünde akım < %1": bool(charging_share < 0.01),
        "ekran olayı yok": not scr.get("events") and not (bad.get("rms_zero_rows") or 0) and not (bad.get("network_none_rows") or 0),
        "çalma tam": bool(run.get("playback_complete")),
        "pil ölçümü olarak alındı": bool(run.get("battery_run")),
    }
    failed = [k for k, v in checks.items() if not v]
    return {
        "mode": run["mode"], "block": r["block"], "pos": r["pos"], "session": run["session_id"], "folder": r["folder"].as_posix(),
        "fold": run["program_info"].get("fold"), "repeat": run["program_info"].get("repeat"), "cloud_path": run["config"]["cloud_path"],
        "valid": not failed, "failed_checks": "; ".join(failed),
        "window_s": span_h * 3600, "rows": len(w), "expected_rows": expected,
        "mean_current_ma": it["mean_current_ma"], "consumption_mah": it["consumption_mah"],
        "mean_power_mw": it["mean_power_mw"], "energy_mwh": it["energy_mwh"],
        "current_p5_ma": float(cur.quantile(.05)) if len(cur) else np.nan, "current_p95_ma": float(cur.quantile(.95)) if len(cur) else np.nan,
        "current_samples": it["current_sample_changes"], "charging_share": charging_share,
        "voltage_start_mv": float(w["battery_mv"].iloc[0]) if len(w) else np.nan, "voltage_end_mv": float(w["battery_mv"].iloc[-1]) if len(w) else np.nan,
        "counter_delta_mah": float(chg.iloc[0] - chg.iloc[-1]) / 1000 if len(chg) > 1 else np.nan,
        "level_start": float(w["battery_percent"].iloc[0]) if len(w) else np.nan, "level_end": float(w["battery_percent"].iloc[-1]) if len(w) else np.nan,
        "temp_start_c": float(w["battery_temp_c"].iloc[0]) if len(w) else np.nan, "temp_max_c": float(w["battery_temp_c"].max()) if len(w) else np.nan,
        "temp_end_c": float(w["battery_temp_c"].iloc[-1]) if len(w) else np.nan,
        "inferred": len(inf), "cloud_share": float(np.isin(inf["path"].values, CLOUD_PATHS).mean()) if len(inf) else np.nan,
        "cloud_failed": int(pd.to_numeric(w.get("cloud_fallback"), errors="coerce").fillna(0).sum()) if "cloud_fallback" in w else 0,
        "latency_med_ms": float(inf["total_latency_ms"].median()) if len(inf) else np.nan,
        "rtt_med_ms": float(inf["rtt_ms"].median()) if inf["rtt_ms"].notna().any() else np.nan,
        "mb_sent": float(w["bytes_sent"].fillna(0).sum()) / 1e6, "network_type": ",".join(sorted(set(w["network_type"].dropna().astype(str)))),
        "brightness": (before.get("settings") or {}).get("screen_brightness"), "brightness_after": (after.get("settings") or {}).get("screen_brightness"),
        "settings_unchanged": pw.get("settings_unchanged"), "screen_events": len(scr.get("events") or []),
        "level_before": before.get("level"), "level_after": after.get("level"),
    }


def minute_rows(r: dict, conv: dict) -> list[dict]:
    w = r["win"]
    out = []
    if len(w) < 2:
        return out
    m = ((w["t_pc"] - r["t0"]) // 60000).astype(int)
    for k, g in w.groupby(m):
        if len(g) < 2:
            continue
        it = al.integrate_current(g, conv)
        out.append({"mode": r["run"]["mode"], "block": r["block"], "session": r["run"]["session_id"], "minute": int(k),
                    "mean_current_ma": it["mean_current_ma"], "mean_power_mw": it["mean_power_mw"],
                    "temp_c": float(g["battery_temp_c"].median())})
    return out


def tr(v, nd=0):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "–"
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−")


def figure(rec: pd.DataFrame, mins: pd.DataFrame, out: Path, window_min: float) -> list[str]:
    al.setup_style()
    order = [m for m in MODES if m in set(rec["mode"])]
    col = {"edge": "#2a78d6", "cloud": "#eb6834", "adaptive": "#1baf7a"}
    mark = {1: "o", 2: "s", 3: "^"}
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 3.9), gridspec_kw={"width_ratios": [1, 1.7]})
    for i, m in enumerate(order):
        g = rec[(rec["mode"] == m)]
        for _, x in g.iterrows():
            a.plot(i + (0 if pd.isna(x["block"]) else (x["block"] - 2) * 0.12), x["mean_power_mw"], mark.get(x["block"], "o"), ms=8,
                   color=col[m], mec="white", mew=1.2, alpha=1.0 if x["valid"] else 0.35, zorder=3)
        v = g[g["valid"]]["mean_power_mw"]
        if len(v):
            a.hlines(v.mean(), i - 0.3, i + 0.3, color="#333333", lw=1.5, zorder=2)
            a.annotate(tr(v.mean()), (i + 0.33, v.mean()), va="center", fontsize=9, color="#333333")
    a.set_xticks(range(len(order)), [MODE_TR[m] for m in order])
    a.set_xlim(-0.6, len(order) - 0.3)
    a.set_ylabel("Ortalama güç (mW)")
    a.set_title(f"Kayıt başına ({tr(window_min)} dk); çizgi: ortalama", loc="left", fontsize=10)
    blocks = sorted(b_ for b_ in rec["block"].dropna().unique())
    if blocks:
        a.legend([plt.Line2D([], [], marker=mark.get(k, "o"), ls="", color="#666666", ms=7) for k in blocks],
                 [f"Blok {int(k)}" for k in blocks], frameon=False, fontsize=8, loc="best")
    for m in order:
        for _, g in mins[mins["mode"] == m].groupby("session"):
            b.plot(g["minute"] + 0.5, g["mean_power_mw"], color=col[m], lw=1.4, alpha=0.8)
    b.legend([plt.Line2D([], [], color=col[m], lw=2) for m in order], [MODE_TR[m] for m in order], frameon=False, fontsize=9, ncol=3, loc="best")
    b.set_xlabel("Çalmanın başından beri (dk)")
    b.set_ylabel("Dakikalık ortalama güç (mW)")
    b.set_title("Zaman içinde", loc="left", fontsize=10)
    fig.tight_layout()
    return al.save(fig, out, "fig_batarya")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--window-min", type=float, default=30.0)
    ap.add_argument("--current-unit", choices=["auto", "uA", "mA"], default="auto")
    ap.add_argument("--discharge-sign", choices=["auto", "negative", "positive"], default="auto")
    ap.add_argument("--allow-invalid", action="store_true", help="geçersiz kayıtları da mod özetine al (yalnızca deneme için)")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    wms = a.window_min * 60000
    runs = sorted((load(f, wms) for f in a.runs), key=lambda r: r["run"]["session_id"])
    if any(r["block"] is None for r in runs):               # notta blok yoksa: zamana göre üçerli
        for i, r in enumerate(runs):
            r["block"], r["pos"] = i // 3 + 1, i % 3 + 1
    conv = common_convention(runs, a.current_unit, a.discharge_sign)
    rec = pd.DataFrame([record_row(r, conv, wms) for r in runs])
    mins = pd.DataFrame([x for r in runs for x in minute_rows(r, conv)])
    use = rec if a.allow_invalid else rec[rec["valid"]]

    mode_rows = []
    for m in MODES:
        g = use[use["mode"] == m]
        if g.empty:
            continue
        row = {"mode": m, "n": len(g)}
        for c in ("mean_current_ma", "mean_power_mw", "consumption_mah", "energy_mwh"):
            row.update({f"{c}_mean": g[c].mean(), f"{c}_min": g[c].min(), f"{c}_max": g[c].max(), f"{c}_sd": g[c].std(ddof=1) if len(g) > 1 else np.nan})
        row.update({"cloud_share": g["cloud_share"].mean(), "cloud_failed": int(g["cloud_failed"].sum()), "temp_max_c": g["temp_max_c"].max(),
                    "spread_pct_of_mean": (g["mean_power_mw"].max() - g["mean_power_mw"].min()) / g["mean_power_mw"].mean() * 100})
        mode_rows.append(row)
    modes = pd.DataFrame(mode_rows)

    diff_rows = []
    for x, y in combinations([m for m in MODES if m in set(use["mode"])], 2):
        gx, gy = use[use["mode"] == x], use[use["mode"] == y]
        overlap = not (gx["mean_power_mw"].min() > gy["mean_power_mw"].max() or gy["mean_power_mw"].min() > gx["mean_power_mw"].max())
        paired = []
        for blk in sorted(set(gx["block"]) & set(gy["block"])):
            px, py = gx[gx["block"] == blk]["mean_power_mw"], gy[gy["block"] == blk]["mean_power_mw"]
            if len(px) == 1 and len(py) == 1:
                paired.append(float(px.iloc[0] - py.iloc[0]))
        d_mw = gx["mean_power_mw"].mean() - gy["mean_power_mw"].mean()
        diff_rows.append({"a": x, "b": y, "diff_power_mw": d_mw, "diff_pct_of_b": d_mw / gy["mean_power_mw"].mean() * 100,
                          "diff_current_ma": gx["mean_current_ma"].mean() - gy["mean_current_ma"].mean(),
                          "block_diffs_mw": json.dumps([round(v, 1) for v in paired]),
                          "block_diff_min_mw": min(paired) if paired else np.nan, "block_diff_max_mw": max(paired) if paired else np.nan,
                          "ranges_overlap": overlap, "verdict": "ayırt edilemiyor" if overlap else "farklı",
                          "n_a": len(gx), "n_b": len(gy)})
    diffs = pd.DataFrame(diff_rows)

    rec.to_csv(a.out / "kayitlar.csv", index=False)
    modes.to_csv(a.out / "modlar.csv", index=False)
    diffs.to_csv(a.out / "farklar.csv", index=False)
    mins.to_csv(a.out / "dakikalar.csv", index=False)
    figs = figure(rec, mins, a.out, a.window_min) if len(mins) else []

    L = ["# Pil tüketimi (7.5)", "",
         f"Pencere: çalmanın ilk {tr(a.window_min)} dakikası. Akım birimi {conv['unit']}, tüketim işareti "
         f"{'negatif' if conv['discharge'] < 0 else 'pozitif'} ({conv['sign_source']}). Bütün cihazın tüketimi (ekran dahil).", "",
         "## Modlar", "",
         "| Mod | Kayıt | Ortalama akım (mA): ort. [en az–en çok] | Ortalama güç (mW): ort. [en az–en çok] | Std. sapma (mW) | Yayılım (ortalamanın %'si) | "
         f"{tr(a.window_min)} dk'da enerji (mWh) | Cloud payı |", "|---|---|---|---|---|---|---|---|"]
    for _, m in modes.iterrows():
        L.append(f"| {MODE_TR[m['mode']]} | {m['n']} | {tr(m['mean_current_ma_mean'])} [{tr(m['mean_current_ma_min'])}–{tr(m['mean_current_ma_max'])}] | "
                 f"{tr(m['mean_power_mw_mean'])} [{tr(m['mean_power_mw_min'])}–{tr(m['mean_power_mw_max'])}] | {tr(m['mean_power_mw_sd'])} | "
                 f"%{tr(m['spread_pct_of_mean'], 1)} | {tr(m['energy_mwh_mean'])} | %{tr(m['cloud_share'] * 100)} |")
    L += ["", "## Farklar", "", "| Karşılaştırma | Güç farkı (mW) | Yüzde | Akım farkı (mA) | Blok içi farklar (mW) | Aralıklar örtüşüyor mu | Karar |", "|---|---|---|---|---|---|---|"]
    for _, x in diffs.iterrows():
        L.append(f"| {MODE_TR[x['a']]} − {MODE_TR[x['b']]} | {tr(x['diff_power_mw'])} | %{tr(x['diff_pct_of_b'], 1)} | {tr(x['diff_current_ma'])} | "
                 f"{x['block_diffs_mw'].replace('.', ',').replace('-', '−')} | {'evet' if x['ranges_overlap'] else 'hayır'} | {x['verdict']} |")
    L += ["", "## Kayıtlar", "",
          "| Blok | Sıra | Mod | Klasör | Geçerli | Süre (sn) | Akım (mA) | Güç (mW) | Tüketim (mAh) | Sayaç farkı (mAh) | Pil (%) | Sıcaklık baş / en çok (°C) | "
          "Gerilim baş → son (mV) | Cloud payı | Başarısız | Parlaklık | Satır / beklenen |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, x in rec.sort_values(["block", "pos"]).iterrows():
        L.append(f"| {x['block']} | {x['pos']} | {MODE_TR[x['mode']]} | `{x['folder']}` | {'evet' if x['valid'] else 'HAYIR: ' + x['failed_checks']} | "
                 f"{tr(x['window_s'])} | {tr(x['mean_current_ma'])} | {tr(x['mean_power_mw'])} | {tr(x['consumption_mah'], 1)} | {tr(x['counter_delta_mah'])} | "
                 f"{tr(x['level_start'])} → {tr(x['level_end'])} | {tr(x['temp_start_c'])} / {tr(x['temp_max_c'])} | {tr(x['voltage_start_mv'])} → {tr(x['voltage_end_mv'])} | "
                 f"%{tr(x['cloud_share'] * 100)} | {x['cloud_failed']} | {x['brightness']} | {x['rows']} / {x['expected_rows']} |")
    if figs:
        L += ["", "![Pil tüketimi](fig_batarya.png)"]
    (a.out / "ozet.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (a.out / "ozet.json").write_text(json.dumps({"window_min": a.window_min, "convention": conv, "records": len(rec), "valid": int(rec["valid"].sum()),
                                                  "modes": json.loads(modes.to_json(orient="records")), "diffs": json.loads(diffs.to_json(orient="records")),
                                                  "command": [str(x) for x in (argv if argv is not None else __import__("sys").argv[1:])]},
                                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n".join(L))
    print(f"\nÇıktı: {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
