"""RTT eşiği ölçüm grubunun analizi (YAPILACAKLAR 7.1): gecikme–RTT eğrisi, kesişme noktası, saha doğruluğu.

    python analyze_rtt_threshold.py --edge olcum_loglari/<...>/edge_<oturum> --cloud .../cloud_<oturum> \
        --adaptive .../adaptive_<oturum> --out analiz_ciktilari/rtt_esigi

Girdi: run_measurement.py'nin yazdığı üç kayıt klasörü. Her kayıt için analyze_logs.py de çalıştırılır (alt klasörlere).

Çıktı (--out)
    gecikme_duzeyleri.csv  yapay gecikme düzeyi başına: uygulanan gecikme, ölçülen RTT, edge / cloud / adaptive gecikmesi
    kesisim.json           doğrusal uyum, edge ile cloud'un kesiştiği RTT, cloud'un pencere adımına yetişemediği RTT
    adaptive_yollar.csv    adaptive kayıtta düzey başına yol payları ve geçiş süreleri
    saha_dogrulugu.csv     mod × sınıf için pencere ve kayıt doğruluğu; aynı kayıtların sayısal (hoparlörsüz) sonucu
    fig_rtt_esigi.png/pdf  gecikme–RTT eğrisi
    ozet.md

Tanımlar
    Düzey: bir pencerenin yapay gecikme düzeyi. Cloud isteklerinde sunucunun o isteğe gerçekten uyguladığı gecikmeden
        (sunucu_log.csv, sim_delay_ms), cihazda işlenen pencerelerde işlemin başladığı andaki ayardan (olaylar.csv) bulunur.
        Basamak aralarındaki sıfır gecikmeli süreler hiçbir düzeye katılmaz: o sırada önceki basamakta biriken
        pencereler işlenir ve kuyruk süresi 0 düzeyini temsil etmez.
    RTT: uygulamanın kendi ölçtüğü /ping gidiş-dönüş süresi. Yalnızca adaptive modda ölçülür; düzey başına medyanı
        adaptive kayıttan alınır ve cloud kaydındaki aynı düzeye eşlenir (aynı sunucu, aynı ağ, aynı gün).
    Gecikme: total_latency_ms (pencerenin işlenme süresi). Kuyrukta bekleme (queue_ms) buna dahil değildir, ayrı verilir.
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import analyze_logs as al

LEVELS = [0, 25, 50, 75, 100, 150, 200, 300, 400]
EDGES = [-1, 12.5, 37.5, 62.5, 87.5, 125, 175, 250, 350, 1e9]
STRIDE_MS = 250.0
THRESHOLD_MS = 150.0
BASE = Path(__file__).resolve().parent


def load_run(folder: Path) -> dict:
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    prog = json.loads(next(folder.glob("program_*.json")).read_text(encoding="utf-8"))
    d = al.load_log(next((folder / "telefon").glob("inference_log_*.csv")))
    ev = pd.read_csv(folder / "olaylar.csv")
    srv = pd.read_csv(folder / "sunucu_log.csv")
    off = prog["clock_offset_ms"]
    # İşlemin başladığı an, bilgisayar saatinde
    d["t_pc"] = d["timestamp"] - d["cpu_probe_ms"].fillna(0) - d["total_latency_ms"].fillna(0) - off
    k = np.searchsorted(ev["timestamp_ms"].values, d["t_pc"].values, side="right") - 1
    d["set_ms"] = ev["value"].values[np.clip(k, 0, len(ev) - 1)].astype(float)
    d["in_step"] = ev["note"].astype(str).str.startswith("basamak").values[np.clip(k, 0, len(ev) - 1)] & (k >= 0)
    d = d.merge(srv[["window_id", "sim_delay_ms", "total_handler_ms"]].rename(columns={"window_id": "window_index"}),
                on="window_index", how="left")
    is_cloud = d["path"].isin(["cloud", "cloud_raw"])
    lv = pd.cut(d["sim_delay_ms"], EDGES, labels=LEVELS).astype(float)
    lv = lv.where((lv > 0) | (d["in_step"] & (d["set_ms"] == 0)))          # sıfır gecikmeli aralar düzey değildir
    d["level"] = np.where(is_cloud, lv, np.where(d["in_step"], d["set_ms"], np.nan))
    return {"folder": folder, "run": run, "prog": prog, "log": d, "events": ev, "offset": off}


def q(x, p):
    x = pd.Series(x).dropna()
    return float(np.percentile(x, p)) if len(x) else np.nan


def lat_stats(g: pd.DataFrame, prefix: str) -> dict:
    x = g["total_latency_ms"]
    return {f"{prefix}_n": len(g), f"{prefix}_median_ms": q(x, 50), f"{prefix}_p25_ms": q(x, 25), f"{prefix}_p75_ms": q(x, 75),
            f"{prefix}_p95_ms": q(x, 95)}


def rtt_by_level(r: dict) -> pd.DataFrame:
    """Adaptive kayıttaki tekil ping örnekleri; düzey, pingin gönderildiği andaki ayardır."""
    d, ev = r["log"], r["events"]
    s = al.rtt_samples(d)
    s = s[np.isfinite(s["rtt_ms"]) & (s["rtt_ms"] < 60_000)].copy()
    sent = s["sample_ms"] - s["rtt_ms"] - r["offset"]
    k = np.searchsorted(ev["timestamp_ms"].values, sent.values, side="right") - 1
    kc = np.clip(k, 0, len(ev) - 1)
    # Ayar değişmeden önce gönderilip sonra dönen pingler iki düzey arasında kalır; atılır
    nxt = np.append(ev["timestamp_ms"].values[1:], np.inf)[kc]
    ok = (k >= 0) & ev["note"].astype(str).str.startswith("basamak").values[kc] & (s["sample_ms"].values - r["offset"] <= nxt)
    s["level"] = ev["value"].values[kc].astype(float)
    return s[ok]


def interp_cross(x: np.ndarray, y: np.ndarray, target: float) -> float:
    """y'nin target'ı ilk geçtiği x (parça parça doğrusal); geçmiyorsa NaN."""
    for i in range(len(x) - 1):
        if (y[i] - target) * (y[i + 1] - target) <= 0 and y[i] != y[i + 1]:
            return float(x[i] + (target - y[i]) * (x[i + 1] - x[i]) / (y[i + 1] - y[i]))
    return np.nan


def digital_reference(prog_csv: Path) -> pd.DataFrame:
    """Çalınan kayıtların hoparlörsüz sonucu: Fold 10 test olasılıklarından, sahadakiyle aynı karar kuralıyla."""
    files = [f for f in pd.read_csv(prog_csv)["file"].dropna().unique() if f]
    rows = []
    for mode, path, key in (("edge", BASE / "results_10fold_v2/fold10_probs.npz", "test_window_probs_tflite"),
                            ("cloud", BASE / "results_10fold_server_rms/esitlemeli_ozgun/fold10_probs.npz", "test_window_probs")):
        if not path.exists():
            continue
        z = np.load(path, allow_pickle=True)
        names, labels, P, ci = z["test_clip_name"], z["test_clip_label"], z[key], z["test_window_clip_idx"]
        cls = [str(c) for c in z["class_names"]]
        where = {str(n): i for i, n in enumerate(names)}
        for f in files:
            i = where[f]
            p = P[ci == i]
            a, c = p.argmax(1), p.max(1)
            votes = pd.DataFrame({"raw_prediction": [cls[k] for k in a], "confidence": c})
            truth = cls[int(labels[i])] if not isinstance(labels[i], str) else str(labels[i])
            rows.append({"mode": mode, "file": f, "label": truth, "windows": len(p), "windows_correct": int((votes["raw_prediction"] == truth).sum()),
                         "correct": int(al.clip_vote(votes) == truth)})
    return pd.DataFrame(rows)


def acc_rows(C: pd.DataFrame, mode: str, source: str) -> list[dict]:
    out = []
    for label, g in list(C.groupby("label")) + [("ALL", C)]:
        lo, hi = al.wilson(int(g["correct"].sum()), len(g))
        n = int(g["windows_inferred"].sum()) if "windows_inferred" in g else int(g["windows"].sum())
        out.append({"mode": mode, "source": source, "label": label, "clips": len(g), "clip_acc": g["correct"].mean(),
                    "clip_acc_ci_low": lo, "clip_acc_ci_high": hi,
                    "clips_without_decision": int((g["vote"] == "").sum()) if "vote" in g else 0,
                    "windows": n, "window_acc": g["windows_correct"].sum() / n if n else np.nan})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--edge", type=Path, required=True)
    ap.add_argument("--cloud", type=Path, required=True)
    ap.add_argument("--adaptive", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--lang", choices=["tr", "en"], default="tr")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    R = {m: load_run(getattr(a, m)) for m in ("edge", "cloud", "adaptive")}
    for m, r in R.items():
        if r["run"]["mode"] != m:
            raise SystemExit(f"{r['folder']}: mod {r['run']['mode']}, {m} bekleniyordu")
        f = r["folder"]
        al.main([str(next((f / "telefon").glob("inference_log_*.csv"))), "--schedule", str(next(f.glob("program_*.csv"))),
                 "--events", str(f / "olaylar.csv"), "--clock-offset-ms", str(r["offset"]), "--out", str(a.out / m), "--lang", a.lang]
                + (["--server-metrics", str(f / "sunucu_log.csv")] if r["run"]["server_rows"] else []))

    E, C, A = (R[m]["log"] for m in ("edge", "cloud", "adaptive"))
    e_inf, c_inf, a_inf = (d[d["path"] != al.NO_INFERENCE] for d in (E, C, A))
    rtt = rtt_by_level(R["adaptive"])

    # --- Düzey tablosu
    rows = []
    for lv in LEVELS:
        c = c_inf[c_inf["level"] == lv]
        ad = a_inf[a_inf["in_step"] & (a_inf["set_ms"] == lv)]
        r = rtt[rtt["level"] == lv]["rtt_ms"]
        row = {"level_ms": lv, "applied_delay_median_ms": c["sim_delay_ms"].median(),
               "rtt_n": len(r), "rtt_median_ms": q(r, 50), "rtt_p25_ms": q(r, 25), "rtt_p75_ms": q(r, 75),
               **lat_stats(c, "cloud"), "cloud_network_median_ms": c["network_ms"].median(),
               "cloud_network_minus_server_median_ms": (c["network_ms"] - c["total_handler_ms"]).median(),
               "cloud_queue_median_ms": c["queue_ms"].median(), "cloud_queue_p95_ms": q(c["queue_ms"], 95),
               **lat_stats(e_inf[e_inf["level"] == lv], "edge"), **lat_stats(ad, "adaptive"),
               "adaptive_cloud_share": float(ad["path"].isin(["cloud", "cloud_raw"]).mean()) if len(ad) else np.nan,
               "adaptive_queue_p95_ms": q(ad["queue_ms"], 95)}
        rows.append(row)
    T = pd.DataFrame(rows)
    T.round(2).to_csv(a.out / "gecikme_duzeyleri.csv", index=False, encoding="utf-8")

    # --- Kesişme
    edge_med, edge_p95 = q(e_inf["total_latency_ms"], 50), q(e_inf["total_latency_ms"], 95)
    x, y = T["rtt_median_ms"].values, T["cloud_median_ms"].values
    ok = np.isfinite(x) & np.isfinite(y)
    slope, icpt = np.polyfit(x[ok], y[ok], 1)
    resid = y[ok] - (icpt + slope * x[ok])
    # Tek pencere bazında, aynı kayıttan: cloud gecikmesi ile isteğin kendi gidiş-dönüşü (ağ − sunucu)
    own = (c_inf["network_ms"] - c_inf["total_handler_ms"]).values
    s2, i2 = np.polyfit(own, c_inf["total_latency_ms"].values, 1)
    K = {
        "edge_median_ms": edge_med, "edge_p95_ms": edge_p95, "edge_n": len(e_inf),
        "cloud_at_zero_delay_median_ms": float(T.loc[0, "cloud_median_ms"]), "rtt_at_zero_delay_median_ms": float(T.loc[0, "rtt_median_ms"]),
        "fit_cloud_vs_rtt": {"slope": float(slope), "intercept_ms": float(icpt), "max_abs_residual_ms": float(np.abs(resid).max()),
                             "levels": int(ok.sum())},
        "fit_cloud_vs_own_round_trip": {"slope": float(s2), "intercept_ms": float(i2), "windows": len(c_inf)},
        "crossing_rtt_ms": float((edge_med - icpt) / slope),
        "crossing_in_measured_range": bool(np.nanmin(y) <= edge_med),
        "stride_ms": STRIDE_MS, "keepup_rtt_ms_interp": interp_cross(x[ok], y[ok], STRIDE_MS),
        "keepup_rtt_ms_fit": float((STRIDE_MS - icpt) / slope), "threshold_ms": THRESHOLD_MS,
        "cloud_median_at_threshold_fit_ms": float(icpt + slope * THRESHOLD_MS),
    }
    (a.out / "kesisim.json").write_text(json.dumps(K, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # --- Adaptive: düzey başına yol ve karar gerekçesi
    ad = A[A["in_step"] & (A["path"] != al.NO_INFERENCE)]
    P = ad.groupby(["set_ms", "path"]).size().unstack(fill_value=0)
    P["n"] = P.sum(axis=1)
    reasons = ad.groupby(["set_ms", "adaptive_reason"]).size().unstack(fill_value=0).add_prefix("reason_")
    P = P.join(reasons).reset_index().rename(columns={"set_ms": "level_ms"})
    P.to_csv(a.out / "adaptive_yollar.csv", index=False, encoding="utf-8")

    # --- Saha doğruluğu
    acc = []
    for m in R:
        cl = pd.read_csv(a.out / m / "field_clips.csv", keep_default_na=False, na_values=[""], dtype={"vote": str}).fillna({"vote": ""})
        cl = cl[cl["recorded"]].assign(windows_inferred=lambda t: t["windows"] - t["windows_silent"])
        acc += acc_rows(cl, m, "saha")
    dig = digital_reference(next(R["edge"]["folder"].glob("program_*.csv")))
    for m, g in dig.groupby("mode"):
        acc += acc_rows(g, m, "sayısal")
    ACC = pd.DataFrame(acc)
    ACC.round(4).to_csv(a.out / "saha_dogrulugu.csv", index=False, encoding="utf-8")

    # --- Şekil
    tr = a.lang == "tr"
    al.setup_style()
    fig, ax = plt.subplots(figsize=(al.SINGLE_COL_IN, 2.5))
    ce, cc = al.PATH_COLORS["edge"], al.PATH_COLORS["cloud"]
    xs = np.array([0, np.nanmax(x) * 1.04])
    ax.axhspan(q(e_inf["total_latency_ms"], 25), q(e_inf["total_latency_ms"], 75), color=ce, alpha=0.18, lw=0)
    ax.axhline(edge_med, color=ce, lw=2)
    ax.plot(xs, icpt + slope * xs, color=cc, lw=1, alpha=0.6)
    ax.errorbar(x[ok], y[ok], yerr=[y[ok] - T["cloud_p25_ms"].values[ok], T["cloud_p75_ms"].values[ok] - y[ok]], fmt="o", ms=4.5,
                color=cc, mec="white", mew=0.8, elinewidth=1, capsize=0)
    ax.axhline(STRIDE_MS, color=al.INK2, lw=0.8, ls=(0, (4, 3)))
    ax.axvline(THRESHOLD_MS, color=al.INK2, lw=0.8, ls=(0, (1, 2)))
    ax.set_xlim(0, xs[1])
    ax.set_ylim(0, max(np.nanmax(T["cloud_p75_ms"]), STRIDE_MS) * 1.08)
    ax.set_xlabel("RTT (ms)")
    ax.set_ylabel("Pencere başına gecikme (ms)" if tr else "Latency per window (ms)")
    ax.text(xs[1], edge_med + 12, f"Edge  {edge_med:.0f} ms", color=al.INK, ha="right", va="bottom", fontsize=7)
    ax.text(x[ok][-1], y[ok][-1] + 22, "Cloud", color=al.INK, ha="right", va="bottom", fontsize=7)
    ax.text(xs[1], STRIDE_MS - 8, ("pencere adımı 250 ms" if tr else "window stride 250 ms"), color=al.INK2, ha="right", va="top", fontsize=6.5)
    ax.text(THRESHOLD_MS + 5, ax.get_ylim()[1] * 0.985, ("eşik 150 ms" if tr else "threshold 150 ms"), color=al.INK2, ha="left", va="top", fontsize=6.5)
    figs = al.save(fig, a.out, "fig_rtt_esigi")

    # --- Özet
    def f(v, nd=0):
        return al.fmt(float(v), nd) if v is not None else "–"
    L = ["# RTT eşiği ölçümü", "",
         "Kayıtlar: " + "; ".join(f"{m} `{r['folder'].as_posix()}` ({len(r['log'])} pencere)" for m, r in R.items()) + ".", "",
         "## Gecikme düzeyleri", "",
         "| Düzey (ms) | Uygulanan (ms) | RTT medyan (ms) | Cloud n | Cloud medyan (ms) | Cloud %95 (ms) | Cloud kuyruk medyan / %95 (ms) | "
         "Edge medyan (ms) | Adaptive medyan (ms) | Adaptive cloud payı |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in T.itertuples():
        L.append(f"| {r.level_ms} | {f(r.applied_delay_median_ms, 1)} | {f(r.rtt_median_ms)} (n={r.rtt_n}) | {r.cloud_n} | {f(r.cloud_median_ms)} | "
                 f"{f(r.cloud_p95_ms)} | {f(r.cloud_queue_median_ms)} / {f(r.cloud_queue_p95_ms)} | {f(r.edge_median_ms)} | {f(r.adaptive_median_ms)} | "
                 f"%{f(100 * r.adaptive_cloud_share)} |")
    L += ["", "## Kesişme", "",
          f"- Edge: medyan {f(edge_med)} ms, %95 {f(edge_p95)} ms (n={len(e_inf)}); yapay gecikmeden etkilenmez.",
          f"- Cloud, gecikme eklenmeden: medyan {f(K['cloud_at_zero_delay_median_ms'])} ms (RTT medyanı {f(K['rtt_at_zero_delay_median_ms'])} ms).",
          f"- Doğrusal uyum (düzey medyanları): cloud gecikmesi = {icpt:.1f} + {slope:.3f} × RTT; en büyük sapma {np.abs(resid).max():.1f} ms.",
          f"- Edge ile cloud'un kesiştiği RTT: {K['crossing_rtt_ms']:.0f} ms"
          + (" (ölçülen aralığın içinde)." if K["crossing_in_measured_range"] else
             " — **ölçülen aralığın dışında**: cloud hiçbir düzeyde edge'den hızlı değil."),
          f"- Cloud'un pencere adımına ({STRIDE_MS:.0f} ms) yetişemediği RTT: {f(K['keepup_rtt_ms_interp'])} ms (düzeyler arası doğrusal ara değer; "
          f"uyumdan {f(K['keepup_rtt_ms_fit'])} ms). Bunun üstünde istekler birikir.",
          f"- 150 ms eşiğinde cloud gecikmesi (uyumdan): {f(K['cloud_median_at_threshold_fit_ms'])} ms.", "",
          "## Saha doğruluğu", "",
          "Kayıt kararı: pencerelerin ham tahminlerinde çoğunluk; kararsız kayıt yanlış sayılır. Sayısal: aynı kayıtların hoparlörsüz, "
          "dosyadan hesaplanan sonucu (Fold 10 test olasılıkları, aynı karar kuralı).", "",
          "| Mod | Kaynak | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere | Pencere doğruluğu |", "|---|---|---|---|---|---|---|---|"]
    for r in ACC[ACC["label"] == "ALL"].itertuples():
        L.append(f"| {r.mode} | {r.source} | {r.clips} | %{100 * r.clip_acc:.1f} | {100 * r.clip_acc_ci_low:.1f}–{100 * r.clip_acc_ci_high:.1f} | "
                 f"{r.clips_without_decision} | {r.windows} | %{100 * r.window_acc:.1f} |")
    L += ["", "Dosyalar: gecikme_duzeyleri.csv, kesisim.json, adaptive_yollar.csv, saha_dogrulugu.csv, " + ", ".join(figs) +
          "; her kaydın ayrıntısı alt klasörlerde (analyze_logs.py çıktısı).",
          "Şekil: noktalar düzey medyanı, çubuklar %25–%75; mavi bant edge'in %25–%75 aralığı."]
    (a.out / "ozet.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
