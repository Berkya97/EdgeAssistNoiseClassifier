"""7.4 (ikinci cihaz): iki cihazın RTT eşiği ve CPU eşiği ölçümlerini aynı tanımlarla yan yana koyar.

    python compare_devices.py \
        --name "Redmi 13C" --edge <A edge klasörü> --cloud <A cloud klasörü> --cpu <A için analyze_cpu_threshold çıktısı> \
        --name "Galaxy Tab S6 Lite" --edge <B edge> --cloud <B cloud> --cpu <B için analyze_cpu_threshold çıktısı> \
        [--ping-levels analiz_ciktilari/rtt_esigi/gecikme_duzeyleri.csv] --out analiz_ciktilari/tablet/karsilastirma

Her cihaz için girdi: yapay gecikme basamaklı bir Edge ve bir Cloud kaydı (run_measurement.py --delays) ile yük programlı
kayıtların analyze_cpu_threshold.py çıktısı (duzeyler.csv, karsilastirma.csv, ozet.json). Hesaplar analyze_rtt_threshold.py
ile aynı yükleme ve aynı düzey tanımını kullanır; cihazlar arasında test yapılmaz, sayılar yan yana verilir.

Tanımlar
    Gecikme: total_latency_ms (pencerenin işlenme süresi; kuyruk ayrı).
    Düzey: analyze_rtt_threshold.py'deki gibi (cloud isteklerinde sunucunun o isteğe uyguladığı gecikme).
    İsteğin gidiş-dönüşü: network_ms − sunucunun işleme süresi (total_handler_ms). İkinci cihazda Adaptive kaydı
        alınmadığı için /ping ile ölçülen RTT yok; iki cihazda da aynı biçimde ölçülebilen büyüklük budur. Yüklenen
        isteğin (32 kB ham ses) gidiş-dönüşü olduğundan /ping RTT'sinden biraz büyüktür. --ping-levels verilirse ilk
        cihazın 7.1'de düzey başına ölçülen /ping RTT'si yanına yazılır (ayrı günün Adaptive kaydından).
    Kesişme: Edge ortancası ile cloud gecikmesinin (düzey ortancalarına doğrusal uyum) eşitlendiği gidiş-dönüş süresi.
    Saha doğruluğu: analyze_logs.py'nin kayıt kararı (ham tahminlerde çoğunluk; kararsız kayıt yanlış). Cihazların
        mikrofon zinciri farklı olduğu için cihazlar arasında karşılaştırılmaz, ayrı ayrı verilir.

Çıktı (--out): rtt_duzeyleri.csv, kesisim.json, cpu_duzeyleri.csv, saha_dogrulugu.csv, ozet.md, fig_cihazlar.png/pdf;
    her kaydın analyze_logs çıktısı alt klasörlerde.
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
import analyze_rtt_threshold as art

BASE = Path(__file__).resolve().parent
CPU_THRESHOLD = 80.0


def tr(v, nd=0):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "–"
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−")


def run_logs(folder: Path, out: Path, offset: float, has_server: bool) -> pd.DataFrame:
    """analyze_logs.py'yi kayıt için çalıştırır; kayıt bazındaki saha sonucunu döndürür."""
    al.main([str(next((folder / "telefon").glob("inference_log_*.csv"))), "--schedule", str(next(folder.glob("program_*.csv"))),
             "--events", str(folder / "olaylar.csv"), "--clock-offset-ms", str(offset), "--out", str(out)]
            + (["--server-metrics", str(folder / "sunucu_log.csv")] if has_server else []))
    cl = pd.read_csv(out / "field_clips.csv", keep_default_na=False, na_values=[""], dtype={"vote": str}).fillna({"vote": ""})
    return cl[cl["recorded"]].assign(windows_inferred=lambda t: t["windows"] - t["windows_silent"])


def device(name: str, edge: Path, cloud: Path, cpu: Path, out: Path, tag: str) -> dict:
    R = {"edge": art.load_run(edge), "cloud": art.load_run(cloud)}
    for m, r in R.items():
        if r["run"]["mode"] != m:
            raise SystemExit(f"{r['folder']}: mod {r['run']['mode']}, {m} bekleniyordu")
    E, C = R["edge"]["log"], R["cloud"]["log"]
    e_inf, c_inf = E[E["path"] != al.NO_INFERENCE], C[C["path"] != al.NO_INFERENCE]
    c_inf = c_inf.assign(own_rt=c_inf["network_ms"] - c_inf["total_handler_ms"])
    rows = []
    for lv in art.LEVELS:
        c, e = c_inf[c_inf["level"] == lv], e_inf[e_inf["level"] == lv]
        rows.append({"device": name, "level_ms": lv, "applied_delay_median_ms": c["sim_delay_ms"].median(),
                     "own_rt_median_ms": c["own_rt"].median(), **art.lat_stats(c, "cloud"),
                     "cloud_queue_median_ms": c["queue_ms"].median(), "cloud_queue_p95_ms": art.q(c["queue_ms"], 95),
                     **art.lat_stats(e, "edge")})
    T = pd.DataFrame(rows)
    edge_med, edge_p95 = art.q(e_inf["total_latency_ms"], 50), art.q(e_inf["total_latency_ms"], 95)
    x, y = T["own_rt_median_ms"].values, T["cloud_median_ms"].values
    slope, icpt = np.polyfit(x, y, 1)
    resid = y - (icpt + slope * x)
    failed = int((C["cloud_fallback"].astype(str).str.lower().isin(["1", "true"])).sum()) if "cloud_fallback" in C else 0
    K = {"device": name, "serial": R["edge"]["run"].get("device", {}).get("serial"),
         "edge_folder": edge.as_posix(), "cloud_folder": cloud.as_posix(),
         "edge_median_ms": edge_med, "edge_p95_ms": edge_p95, "edge_n": len(e_inf),
         "edge_mel_median_ms": float(e_inf["mel_extraction_ms"].median()), "edge_inference_median_ms": float(e_inf["inference_ms"].median()),
         "cloud_at_zero_delay_median_ms": float(T.loc[0, "cloud_median_ms"]), "cloud_at_zero_delay_p95_ms": float(T.loc[0, "cloud_p95_ms"]),
         "own_rt_at_zero_delay_median_ms": float(T.loc[0, "own_rt_median_ms"]),
         "server_handler_median_ms": float(c_inf["total_handler_ms"].median()),
         "fit_cloud_vs_own_rt": {"slope": float(slope), "intercept_ms": float(icpt), "max_abs_residual_ms": float(np.abs(resid).max())},
         "crossing_own_rt_ms": float((edge_med - icpt) / slope), "crossing_in_measured_range": bool(np.nanmin(y) <= edge_med),
         "edge_minus_cloud_at_zero_delay_ms": float(edge_med - T.loc[0, "cloud_median_ms"]),
         "keepup_own_rt_ms_interp": art.interp_cross(x, y, art.STRIDE_MS), "keepup_own_rt_ms_fit": float((art.STRIDE_MS - icpt) / slope),
         "cloud_median_at_150ms_own_rt_fit_ms": float(icpt + slope * art.THRESHOLD_MS),
         "cloud_fallback_rows": failed, "cloud_windows": len(c_inf)}

    # Yük programı: analyze_cpu_threshold çıktısı
    lev = pd.read_csv(cpu / "duzeyler.csv")
    cmp = pd.read_csv(cpu / "karsilastirma.csv")
    cmp = cmp[cmp["other"] == "cloud_raw"]
    info = {r["run"]: r for r in json.loads((cpu / "ozet.json").read_text(encoding="utf-8"))["runs"]}
    L = lev[lev["run"].isin(["edge", "cloud_raw"]) & (lev["duty"] == 100)].assign(device=name)
    first = cmp[cmp["verdict"] == "diger_hizli"]["threads"]
    K["cpu"] = {"folder": cpu.as_posix(), "edge_run": info["edge"]["folder"], "cloud_raw_run": info["cloud_raw"]["folder"],
                "first_level_raw_faster": int(first.min()) if len(first) else None,
                "last_level_edge_faster": int(cmp[cmp["verdict"] == "edge_hizli"]["threads"].max()) if (cmp["verdict"] == "edge_hizli").any() else None,
                "edge_pressure_at_first_raw_faster": float(cmp.loc[cmp["threads"] == first.min(), "edge_pressure"].iloc[0]) if len(first) else None,
                "levels_edge_pressure_over_threshold": [int(t) for t in cmp[cmp["edge_pressure"] > CPU_THRESHOLD]["threads"]]}

    # Saha doğruluğu: gecikme grubu (7.1 ile aynı kayıt türü) ve yük grubu (ikinci örnek)
    acc = []
    for grp, runs in (("gecikme", {m: (r["folder"], r["offset"], bool(r["run"]["server_rows"])) for m, r in R.items()}),
                      ("yük", {m: (BASE / info[k]["folder"], None, m == "cloud") for m, k in (("edge", "edge"), ("cloud", "cloud_raw"))})):
        for m, (f, off, srv) in runs.items():
            if off is None:
                off = json.loads(next(Path(f).glob("program_*.json")).read_text(encoding="utf-8"))["clock_offset_ms"]
            cl = run_logs(Path(f), out / f"{tag}_{grp.replace('ü', 'u')}_{m}", off, srv)
            for r in art.acc_rows(cl, m, "saha"):
                acc.append({"device": name, "group": grp, **r})
    return {"name": name, "T": T, "K": K, "L": L, "cmp": cmp.assign(device=name), "acc": pd.DataFrame(acc), "edge_prog": next(edge.glob("program_*.csv"))}


def figure(D: list, out: Path) -> list:
    al.setup_style()
    ce, cc = al.PATH_COLORS["edge"], al.PATH_COLORS["cloud"]
    style = [{"ls": "-", "mfc": None, "label": D[0]["name"]}, {"ls": (0, (4, 2)), "mfc": "white", "label": D[1]["name"]}]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(al.SINGLE_COL_IN, 4.6), gridspec_kw={"hspace": 0.45})
    top1 = 0.0
    for d, s in zip(D, style):
        T, K = d["T"], d["K"]
        x, y = T["own_rt_median_ms"].to_numpy(), T["cloud_median_ms"].to_numpy()
        a1.axhline(K["edge_median_ms"], color=ce, lw=1.4, ls=s["ls"])
        a1.plot(x, y, color=cc, lw=1.2, ls=s["ls"], marker="o", ms=4, mfc=s["mfc"] or cc, mec=cc if s["mfc"] else "white", mew=0.8,
                label=f"Cloud, {s['label']}")
        a1.plot([], [], color=ce, lw=1.4, ls=s["ls"], label=f"Edge, {s['label']}")
        top1 = max(top1, float(np.nanmax(y)))
    a1.axhline(art.STRIDE_MS, color=al.INK2, lw=0.8, ls=(0, (1, 2)))
    a1.set_xlim(0, None)
    a1.set_ylim(0, max(top1, art.STRIDE_MS) * 1.08)
    a1.text(a1.get_xlim()[1], art.STRIDE_MS - 8, "pencere adımı 250 ms", color=al.INK2, ha="right", va="top", fontsize=6.5)
    a1.set_xlabel("İsteğin gidiş-dönüş süresi (ms), düzey ortancası")
    a1.set_ylabel("Pencere başına gecikme (ms)")
    a1.legend(loc="upper left", handlelength=2.4, borderaxespad=0.2, fontsize=6.5)

    lv = sorted(set(D[0]["L"]["threads"]) | set(D[1]["L"]["threads"]))
    pos = {t: i for i, t in enumerate(lv)}
    top2 = 0.0
    for d, s in zip(D, style):
        for run, c in (("edge", ce), ("cloud_raw", cc)):
            g = d["L"][d["L"]["run"] == run].sort_values("threads")
            y = g["latency_med"].to_numpy()
            a2.errorbar([pos[t] for t in g["threads"]], y, yerr=[y - g["latency_med_min"].to_numpy(), g["latency_med_max"].to_numpy() - y],
                        ls=s["ls"], marker="o", ms=4, lw=1.2, color=c, mfc=s["mfc"] or c, mec=c if s["mfc"] else "white", mew=0.8,
                        elinewidth=0.8, capsize=0)
            top2 = max(top2, float(np.nanmax(g["latency_med_max"])))
    a2.set_ylim(0, top2 * 1.08)
    a2.set_xticks(range(len(lv)))
    a2.set_xticklabels([str(t) for t in lv])
    a2.set_xlabel("Yapay yük (meşgul iş parçacığı)")
    a2.set_ylabel("Pencere başına gecikme (ms)")
    return al.save(fig, out, "fig_cihazlar")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("name", "edge", "cloud", "cpu"):
        ap.add_argument(f"--{k}", action="append", required=True, type=str if k == "name" else Path)
    ap.add_argument("--ping-levels", type=Path, help="ilk cihaz için 7.1'in gecikme_duzeyleri.csv dosyası (/ping RTT'si)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if not (len(a.name) == len(a.edge) == len(a.cloud) == len(a.cpu) == 2):
        raise SystemExit("iki cihaz gerekli: --name, --edge, --cloud, --cpu ikişer kez verilmeli")
    a.out.mkdir(parents=True, exist_ok=True)
    D = [device(a.name[i], a.edge[i], a.cloud[i], a.cpu[i], a.out, "AB"[i]) for i in range(2)]

    T = pd.concat([d["T"] for d in D], ignore_index=True)
    ping = None
    if a.ping_levels:
        ping = pd.read_csv(a.ping_levels).set_index("level_ms")["rtt_median_ms"]
        T["ping_rtt_median_ms"] = np.where(T["device"] == D[0]["name"], T["level_ms"].map(ping), np.nan)
    T.round(2).to_csv(a.out / "rtt_duzeyleri.csv", index=False, encoding="utf-8")
    Lc = pd.concat([d["L"] for d in D], ignore_index=True)
    Lc.round(2).to_csv(a.out / "cpu_duzeyleri.csv", index=False, encoding="utf-8")
    CMP = pd.concat([d["cmp"] for d in D], ignore_index=True)
    ACC = pd.concat([d["acc"] for d in D], ignore_index=True)
    dig = art.digital_reference(D[0]["edge_prog"])
    for m, g in dig.groupby("mode"):
        ACC = pd.concat([ACC, pd.DataFrame([{"device": "–", "group": "sayısal", **r} for r in art.acc_rows(g, m, "sayısal")])], ignore_index=True)
    ACC.round(4).to_csv(a.out / "saha_dogrulugu.csv", index=False, encoding="utf-8")
    (a.out / "kesisim.json").write_text(json.dumps([d["K"] for d in D], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    figs = figure(D, a.out)

    A, B = D[0]["K"], D[1]["K"]
    nA, nB = D[0]["name"], D[1]["name"]
    M = ["# İki cihazın karşılaştırması (7.4)", "",
         f"- A: {nA} — Edge `{A['edge_folder']}`, Cloud `{A['cloud_folder']}`, yük `{A['cpu']['folder']}`",
         f"- B: {nB} — Edge `{B['edge_folder']}`, Cloud `{B['cloud_folder']}`, yük `{B['cpu']['folder']}`", "",
         "## Yüksüz gecikme ve kesişme", "", f"| | {nA} | {nB} |", "|---|---|---|"]
    def row(label, f):
        M.append(f"| {label} | {f(A)} | {f(B)} |")
    row("Edge gecikmesi, ortanca / %95 (ms)", lambda k: f"{tr(k['edge_median_ms'])} / {tr(k['edge_p95_ms'])} (n={k['edge_n']})")
    row("Edge: Mel / model, ortanca (ms)", lambda k: f"{tr(k['edge_mel_median_ms'])} / {tr(k['edge_inference_median_ms'])}")
    row("Cloud, gecikme eklenmeden, ortanca / %95 (ms)", lambda k: f"{tr(k['cloud_at_zero_delay_median_ms'])} / {tr(k['cloud_at_zero_delay_p95_ms'])}")
    row("İsteğin gidiş-dönüşü, gecikme eklenmeden (ms)", lambda k: tr(k["own_rt_at_zero_delay_median_ms"]))
    row("Edge − Cloud, gecikme eklenmeden (ms)", lambda k: tr(k["edge_minus_cloud_at_zero_delay_ms"]))
    row("Uyum: cloud gecikmesi = a + b × gidiş-dönüş", lambda k: f"{tr(k['fit_cloud_vs_own_rt']['intercept_ms'], 1)} + {tr(k['fit_cloud_vs_own_rt']['slope'], 3)} × (en büyük sapma {tr(k['fit_cloud_vs_own_rt']['max_abs_residual_ms'], 1)} ms)")
    row("Kesişme (gidiş-dönüş, ms)", lambda k: f"{tr(k['crossing_own_rt_ms'])}" + ("" if k["crossing_in_measured_range"] else " — ölçülen aralığın dışında"))
    row("150 ms gidiş-dönüşte cloud gecikmesi (uyum, ms)", lambda k: tr(k["cloud_median_at_150ms_own_rt_fit_ms"]))
    row("Cloud'un 250 ms'ye yetişemediği gidiş-dönüş (ara değer / uyum, ms)", lambda k: f"{tr(k['keepup_own_rt_ms_interp'])} / {tr(k['keepup_own_rt_ms_fit'])}")
    row("Cihaza düşen cloud isteği", lambda k: f"{k['cloud_fallback_rows']} / {k['cloud_windows']}")
    M += ["", "## Gecikme düzeyleri", "",
          f"| Düzey (ms) | {nA}: gidiş-dönüş | /ping RTT (7.1) | Cloud ortanca | %95 | kuyruk %95 | {nB}: gidiş-dönüş | Cloud ortanca | %95 | kuyruk %95 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for lv in art.LEVELS:
        ra, rb = (T[(T["device"] == n) & (T["level_ms"] == lv)].iloc[0] for n in (nA, nB))
        M.append(f"| {lv} | {tr(ra['own_rt_median_ms'])} | {tr(float(ping[lv])) if ping is not None else '–'} | {tr(ra['cloud_median_ms'])} | {tr(ra['cloud_p95_ms'])} | "
                 f"{tr(ra['cloud_queue_p95_ms'])} | {tr(rb['own_rt_median_ms'])} | {tr(rb['cloud_median_ms'])} | {tr(rb['cloud_p95_ms'])} | {tr(rb['cloud_queue_p95_ms'])} |")
    M += ["", "## Yük altında (ortanca gecikme, ms; baskı %)", "",
          f"| İş parçacığı | {nA}: Edge | Cloud + ham ses | Edge − ham ses [%95 GA] | Edge kaydında baskı | {nB}: Edge | Cloud + ham ses | Edge − ham ses [%95 GA] | Edge kaydında baskı |",
          "|---|---|---|---|---|---|---|---|---|"]
    for t in sorted(CMP["threads"].unique()):
        cells = []
        for n in (nA, nB):
            c = CMP[(CMP["device"] == n) & (CMP["threads"] == t)].iloc[0]
            cells.append(f"{tr(c['edge_latency'])} | {tr(c['other_latency'])} | {tr(c['edge_minus_other'])} [{tr(c['ci_lo'])} … {tr(c['ci_hi'])}] | {tr(c['edge_pressure'])}")
        M.append(f"| {t} | " + " | ".join(cells) + " |")
    M += [""]
    for n, k in ((nA, A), (nB, B)):
        c = k["cpu"]
        M.append(f"- {n}: ham ses yolunun açıkça hızlı olduğu ilk düzey {c['first_level_raw_faster']} iş parçacığı (Edge kaydında baskı %{tr(c['edge_pressure_at_first_raw_faster'])}); "
                 f"Edge'in açıkça hızlı olduğu son düzey {c['last_level_edge_faster']}; baskı ortancasının %80'i geçtiği düzeyler: {c['levels_edge_pressure_over_threshold'] or 'yok'}.")
    M += ["", "## Saha doğruluğu (cihazlar arasında karşılaştırılmaz)", "",
          "| Cihaz | Kayıt grubu | Mod | Kayıt | Kayıt doğruluğu | %95 aralık | Kararsız | Pencere doğruluğu |", "|---|---|---|---|---|---|---|---|"]
    for r in ACC[ACC["label"] == "ALL"].itertuples():
        M.append(f"| {r.device} | {r.group} | {r.mode} | {r.clips} | %{tr(100 * r.clip_acc, 0)} | {tr(100 * r.clip_acc_ci_low, 0)}–{tr(100 * r.clip_acc_ci_high, 0)} | "
                 f"{r.clips_without_decision} | %{tr(100 * r.window_acc, 1)} |")
    M += ["", "Dosyalar: rtt_duzeyleri.csv, kesisim.json, cpu_duzeyleri.csv, saha_dogrulugu.csv, " + ", ".join(figs) + ".",
          "Şekil: renk yolu (mavi Edge, turuncu Cloud), çizgi cihazı gösterir (düz A, kesikli ve içi boş B); altta çubuklar tekrar ortancalarının aralığı."]
    (a.out / "ozet.md").write_text("\n".join(M) + "\n", encoding="utf-8")
    print("\n".join(M))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
