"""Uyarlanabilir modun senaryo karşılaştırması (YAPILACAKLAR 7.3): iyi ağ, kötüleşen ağ, sunucu kesintisi, CPU yükü.

    python analyze_scenarios.py <kayıt klasörü> [<kayıt klasörü> ...] --out analiz_ciktilari/adaptive_senaryolar/<ad>

Girdi: run_measurement.py'nin yazdığı kayıt klasörleri (run.json, olaylar.csv, telefon/, program_*). Her kaydın türü ve
kolu run.json'dan okunur; klasörlerin sırası önemli değildir.

Tanımlar (ölçümden önce sabitlendi)
    Kol         mod + RTT ölçümünün yeri: edge, cloud, adaptive (async_probing açık), adaptive_sync (kapalı).
    Kayıt türü  ağ profili olan kayıt: 'kesinti' bölümü varsa kesinti, yoksa kotulesen_ag, ikisi de varsa karma (ön deneme);
                yük programı olan kayıt: cpu; hiçbiri yoksa olaysiz.
    Pencere zamanı  pencerenin işlenmeye başladığı an (bilgisayar saatinde): timestamp - cpu_probe_ms - total_latency_ms - saat farkı.
    Yol değişimi çıkarım yapılan ardışık iki pencerenin yolu farklıysa bir değişim; değişimin olduğu pencerenin bölümüne yazılır.
    Bölüm       ağ profilinin bir parçası (olaylar.csv, net_segment). Sınıfı: döngünün ilk '0' bölümü = iyi; sonraki '0'
                bölümleri = toparlanma; diğerleri kendi etiketi (50, 100, 125+40, 200, 300, kesinti).
    Senaryo     kotulesen_ag / kesinti / karma: o türden kaydın profil süresindeki bütün pencereleri (edge kolu: olaysız kaydın
                tamamı, çünkü edge ağa istek göndermez). iyi_ag: her kolun 'iyi' bölümleri ve olaysız kayıtları.
                cpu: yük programı süresindeki pencereler.
    Gecikme     total_latency_ms (pencerenin işlenme süresi). Sonuç yaşı = queue_ms + total_latency_ms: pencerenin son
                örneğinden sonucun çıkmasına kadar geçen süre. Geç pencere: sonuç yaşı 1000 ms'den büyük.
    İstatistikler çıkarım yapılan pencereler üzerindendir (sessizlik kapısına takılanlar hariç).
    İşlenmeyen ses  bir zaman aralığında beklenen pencere sayısı (süre / 0,25 sn) eksi o aralıkta mikrofondan okunan pencere
                sayısı, saniyeye çevrilmiş. İşleme takılınca uygulamanın 64 pencerelik arabelleği dolar, mikrofon okunmaz
                ve o ses hiç pencereye dönüşmez; bu pencereler logda yoktur, yukarıdaki istatistiklere de girmez.
                Okuma anı: pencere zamanı - queue_ms. Karar ölçütü değildir; dayanıklılık için ayrıca raporlanır.
    Doğruluk    kayıt başına çoğunluk oyu (analyze_logs.field_accuracy), kaydın tamamı üzerinden.
    Kazanır     adaptive, bir senaryoda edge'e ve cloud'a karşı ne sonuç yaşının %95'inde ne doğrulukta anlamlı biçimde
                geride değilse (farkın %95 güven aralığı sıfırı içeriyor ya da adaptive lehine). Güven aralığı: yaş için
                döngü bloklu bootstrap (döngüler, sonra döngü içinde pencereler), doğruluk için kayıt eşli bootstrap.

Çıktı (--out)
    kayitlar.csv      kayıt başına denetimler          bolumler.csv     kol x kayıt türü x bölüm
    senaryolar.csv    kol x senaryo                    gecisler.csv     adaptive kollarda yol değişiminin gecikmesi
    kesintiler.csv    kesinti başına etki              dogruluk.csv     kayıt başına doğruluk
    karsilastirma.csv adaptive ile diğer kolların farkları ve karar
    histerezis_benzetimi.csv  kötüleşen ağ kayıtlarının RTT dizisinde alt eşik denemeleri (benzetim; uygulama değişmedi)
    fig_<senaryo>.png/pdf, ozet.md, ozet.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

import analyze_logs as al  # noqa: E402

NO = al.NO_INFERENCE
CLOUD_PATHS = ("cloud", "cloud_raw")
LATE_MS = 1000.0
STRIDE_MS = 250.0                                          # uygulamanın pencere adımı
NET_KINDS = ("kotulesen_ag", "kesinti", "karma")
ARMS = ["edge", "cloud", "adaptive", "adaptive_sync"]
ARM_TR = {"edge": "Edge", "cloud": "Cloud", "adaptive": "Adaptive", "adaptive_sync": "Adaptive, ASYNC kapalı"}
SCEN_TR = {"iyi_ag": "İyi ağ", "kotulesen_ag": "Kötüleşen ağ", "kesinti": "Sunucu kesintisi", "cpu": "CPU yükü", "karma": "Karma (ön deneme)"}
PATH_TR = {"edge": "Edge yolu", "cloud_raw": "Cloud yolu (ham ses)", "cloud": "Cloud yolu (Mel)"}


def q(x, p):
    x = pd.Series(x).dropna()
    return float(np.percentile(x, p)) if len(x) else np.nan


def load_run(folder: Path, cycle_s: float) -> dict:
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    prog = al.load_program(next(folder.glob("program_*.csv")))
    off = float(prog["meta"]["clock_offset_ms"])
    d = al.load_log(next((folder / "telefon").glob("inference_log_*.csv"))).sort_values("window_index").reset_index(drop=True)
    for c in ("cloud_failed_ms", "decision_us", "cloud_fallback", "queue_ms", "cpu_probe_ms"):
        d[c] = pd.to_numeric(d[c], errors="coerce") if c in d else np.nan
    d["t_pc"] = d["timestamp"] - d["cpu_probe_ms"].fillna(0) - d["total_latency_ms"].fillna(0) - off
    d["age_ms"] = d["queue_ms"].fillna(0) + d["total_latency_ms"]
    d["t_cap"] = d["t_pc"] - d["queue_ms"].fillna(0)        # pencerenin mikrofondan okunduğu an
    inf = d["path"] != NO                                  # yol değişimi: çıkarım yapılan ardışık iki pencerenin yolu farklıysa, ikincisine yazılır
    d["switch"] = False
    d.loc[inf, "switch"] = (d.loc[inf, "path"] != d.loc[inf, "path"].shift()).values
    if inf.any():
        d.loc[d.index[inf][0], "switch"] = False
    sched = prog["sched"]
    clips = sched[sched["label"] != al.REFERENCE]
    first, last = float(clips["start_ms"].min()), float(clips["end_ms"].max())
    ev = pd.read_csv(folder / "olaylar.csv")
    seg = ev[ev["event"] == "net_segment"].reset_index(drop=True)
    first_late_s = 0.0
    inst = []                                              # bölüm örnekleri: cycle, index, label, cls, t0, t1 (bilgisayar saati, ms)
    if len(seg) > 1:
        labels = set(seg["value"][:-1])
        kind = "karma" if "kesinti" in labels and len(labels - {"0", "kesinti"}) else "kesinti" if "kesinti" in labels else "kotulesen_ag"
        for k in range(len(seg) - 1):
            m = re.match(r"döngü (\d+)/\d+, bölüm (\d+)/\d+", str(seg["note"][k]))
            c, i, label = int(m.group(1)), int(m.group(2)), str(seg["value"][k])
            cls = label if label != "0" else ("iyi" if i == 1 else "toparlanma")
            inst.append({"cycle": c, "index": i, "label": label, "cls": cls, "t0": float(seg["timestamp_ms"][k]), "t1": float(seg["timestamp_ms"][k + 1])})
        # Ölçüm betiği cloud modunda ham ses denetimini beklerken ilk bölümü birkaç saniye geç yazar. Gecikme o ana kadar da
        # 0'dır (başlangıç ayarı), sonraki bölümler plandaki anlarındadır: ilk bölümün başı plandaki süresine göre geri alınır.
        planned = ((run.get("net_profile") or {}).get("segments") or [{}])[0]
        if planned.get("delay_ms") == 0 and not planned.get("jitter_ms") and float(ev["value"].iloc[0]) == 0:
            late = planned["seconds"] * 1000 - (inst[0]["t1"] - inst[0]["t0"])
            if late > 200:
                first_late_s = late / 1000
                inst[0]["t0"] -= late
    elif run.get("load_plan"):
        kind = "cpu"
        st = run.get("load_steps") or []
        t0, t1 = st[1]["timestamp"] - off, st[-1]["timestamp"] - off          # ilk yük basamağı ... sabit düzeye dönüş
        n = int(run["load_plan"]["reps"])
        for c in range(n):
            inst.append({"cycle": c + 1, "index": 1, "label": "yük programı", "cls": "yuk", "t0": t0 + (t1 - t0) * c / n, "t1": t0 + (t1 - t0) * (c + 1) / n})
    else:
        kind = "olaysiz"
        n = max(int((last - first) // (cycle_s * 1000)), 1)
        for c in range(n):
            inst.append({"cycle": c + 1, "index": 1, "label": "0", "cls": "iyi", "t0": first + c * cycle_s * 1000,
                         "t1": first + (c + 1) * cycle_s * 1000 if c < n - 1 else last})
    d["inst"] = -1
    for k, s in enumerate(inst):
        d.loc[(d["t_pc"] >= s["t0"]) & (d["t_pc"] < s["t1"]), "inst"] = k
    arm = run["mode"] + ("_sync" if run["mode"] == "adaptive" and run.get("async_probing") is False else "")
    scr = (run.get("phone_screen") or {}).get("disturbed") or {}
    lost = int((d["window_index"].diff().fillna(1) - 1).clip(lower=0).sum())
    expected = int(round((d["t_cap"].max() - d["t_cap"].min()) / STRIDE_MS)) + 1
    play = d[(d["t_pc"] >= first) & (d["t_pc"] <= last)]                       # kayıtların çaldığı süre: düzen denetimi için ses düzeyi
    rms = pd.to_numeric(play["rms"], errors="coerce") if "rms" in play else pd.Series(dtype=float)
    check = {"arm": arm, "kind": kind, "folder": folder.as_posix(), "session": run["session_id"], "fold": run["program_info"].get("fold"),
             "async_probing": run.get("async_probing"), "cloud_path": run["config"]["cloud_path"], "rules_id": run.get("rules_id"),
             "rows": len(d), "lost_windows": lost, "expected_windows": expected,
             "unprocessed_s": max(expected - len(d), 0) * STRIDE_MS / 1000, "inferred": int((d["path"] != NO).sum()),
             "profile": (run.get("net_profile") or {}).get("profile", ""), "profile_complete": (run.get("net_profile") or {}).get("complete"),
             "playback_complete": run.get("playback_complete"), "screen_bad_rows": (scr.get("rms_zero_rows") or 0) + (scr.get("network_none_rows") or 0),
             "cloud_failed": int(d["cloud_fallback"].fillna(0).sum()), "queue_max_ms": float(d["queue_ms"].max()),
             "temp_start_c": float(d["battery_temp_c"].iloc[0]), "temp_max_c": float(d["battery_temp_c"].max()),
             "battery_start_pct": float(d["battery_percent"].iloc[0]), "battery_end_pct": float(d["battery_percent"].iloc[-1]),
             "rms_median": q(rms, 50), "rms_p90": q(rms, 90), "silent_share": float((play["path"] == NO).mean()) if len(play) else np.nan,
             "clock_offset_ms": off, "first_segment_logged_late_s": round(first_late_s, 2)}
    return {"folder": folder, "run": run, "prog": prog, "off": off, "log": d, "inst": inst, "kind": kind, "arm": arm, "check": check}


def unprocessed_s(d: pd.DataFrame, spans) -> float:
    """Verilen aralıklarda (t0, t1; bilgisayar saati, ms) beklenen pencere sayısı ile okunan pencere sayısının farkı, saniye."""
    miss = sum((t1 - t0) / STRIDE_MS - int(((d["t_cap"] >= t0) & (d["t_cap"] < t1)).sum()) for t0, t1 in spans)
    return max(miss, 0.0) * STRIDE_MS / 1000


def stats(w: pd.DataFrame) -> dict:
    x = w[w["path"] != NO]
    p = x["path"].values
    return {"n": len(w), "n_inferred": len(x),
            "latency_med": q(x["total_latency_ms"], 50), "latency_p95": q(x["total_latency_ms"], 95),
            "age_med": q(x["age_ms"], 50), "age_p95": q(x["age_ms"], 95), "age_max": float(x["age_ms"].max()) if len(x) else np.nan,
            "late_share": float((x["age_ms"] > LATE_MS).mean()) if len(x) else np.nan,
            "cloud_share": float(np.isin(p, CLOUD_PATHS).mean()) if len(x) else np.nan,
            "cloud_failed": int(x["cloud_fallback"].fillna(0).sum()), "stall_s": float(x["cloud_failed_ms"].fillna(0).sum() / 1000),
            "switches": int(x["switch"].sum()),
            "rtt_med": q(x["rtt_ms"], 50), "rtt_min": float(x["rtt_ms"].min()) if x["rtt_ms"].notna().any() else np.nan,
            "rtt_max": float(x["rtt_ms"].max()) if x["rtt_ms"].notna().any() else np.nan,
            "decision_ms_med": q(x["decision_us"], 50) / 1000, "decision_ms_p95": q(x["decision_us"], 95) / 1000,
            "decision_ms_max": float(x["decision_us"].max() / 1000) if x["decision_us"].notna().any() else np.nan}


def scenario_windows(runs: list[dict], scen: str, arm: str):
    """Senaryonun bu kol için pencereleri: [(kayıt, pencereler, blok numarası dizisi)] ve kaynak açıklaması."""
    out = []
    for r in runs:
        if r["arm"] != arm:
            continue
        d, inst = r["log"], r["inst"]
        if scen == "iyi_ag":
            keep = [k for k, s in enumerate(inst) if s["cls"] == "iyi"] if r["kind"] in NET_KINDS + ("olaysiz",) else []
        elif scen == "cpu":
            keep = list(range(len(inst))) if r["kind"] == "cpu" else []
        else:
            keep = list(range(len(inst))) if r["kind"] == scen or (arm == "edge" and r["kind"] == "olaysiz") else []
        if keep:
            w = d[d["inst"].isin(keep)]
            block = w["inst"].map(lambda k: f"{r['check']['session']}:{inst[k]['cycle']}")
            out.append((r, w, block.values))
    return out


def boot_p95_diff(a_blocks: list[np.ndarray], b_blocks: list[np.ndarray], n: int, rng) -> tuple[float, float]:
    def draw(blocks):
        pick = rng.integers(0, len(blocks), len(blocks))
        return np.percentile(np.concatenate([rng.choice(blocks[k], len(blocks[k])) for k in pick]), 95)
    v = np.array([draw(a_blocks) - draw(b_blocks) for _ in range(n)])
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def age_blocks(parts) -> list[np.ndarray]:
    out = []
    for _, w, block in parts:
        x = w["path"].values != NO
        for b in pd.unique(block):
            v = w["age_ms"].values[x & (block == b)]
            if len(v):
                out.append(v.astype(float))
    return out


def transitions(r: dict) -> list[dict]:
    """Bölüm başında yol, bölümün yerleştiği yoldan farklıysa: bölüm başından o yola ilk geçişe kadar süre."""
    d = r["log"][r["log"]["path"] != NO]
    rows = []
    for k, s in enumerate(r["inst"]):
        g = d[d["inst"] == k]
        half = g[g["t_pc"] >= (s["t0"] + s["t1"]) / 2]
        before = d[(d["t_pc"] < s["t0"]) & (d["t_pc"] >= s["t0"] - 10000)]
        if not len(half) or not len(before):
            continue
        settled, prev = half["path"].mode().iloc[0], before["path"].iloc[-1]
        if settled == prev:
            continue
        hit = g[(g["path"] == settled) & (g["cloud_fallback"].fillna(0) == 0)]      # düşen istek yol seçimi sayılmaz
        rows.append({"arm": r["arm"], "kind": r["kind"], "session": r["check"]["session"], "cycle": s["cycle"], "segment": s["label"], "cls": s["cls"],
                     "from": prev, "to": settled, "delay_s": (hit["t_pc"].iloc[0] - s["t0"]) / 1000 if len(hit) else np.nan,
                     "settled_share": float((half["path"] == settled).mean())})
    return rows


def outages(r: dict) -> list[dict]:
    d = r["log"]
    x = d[d["path"] != NO]
    rows = []
    for s in r["inst"]:
        if s["label"] != "kesinti":
            continue
        dur = x[(x["t_pc"] >= s["t0"]) & (x["t_pc"] < s["t1"])]
        aft = x[(x["t_pc"] >= s["t1"]) & (x["t_pc"] < s["t1"] + 60000)]
        both = pd.concat([dur, aft])
        late_after = aft[aft["age_ms"] > LATE_MS]
        back = aft[np.isin(aft["path"].values, CLOUD_PATHS) & (aft["cloud_fallback"].fillna(0) == 0)]
        rows.append({"arm": r["arm"], "kind": r["kind"], "session": r["check"]["session"], "cycle": s["cycle"], "outage_s": (s["t1"] - s["t0"]) / 1000,
                     "inferred_during": len(dur), "cloud_failed": int(both["cloud_fallback"].fillna(0).sum()),
                     "unprocessed_s": unprocessed_s(d, [(s["t0"], s["t1"] + 60000)]),
                     "stall_s": float(both["cloud_failed_ms"].fillna(0).sum() / 1000), "latency_med_during": q(dur["total_latency_ms"], 50),
                     "latency_p95_during": q(dur["total_latency_ms"], 95), "age_med_during": q(dur["age_ms"], 50),
                     "age_max": float(both["age_ms"].max()) if len(both) else np.nan,
                     "late_share_during": float((dur["age_ms"] > LATE_MS).mean()) if len(dur) else np.nan,
                     "late_until_after_end_s": (late_after["t_pc"].max() - s["t1"]) / 1000 if len(late_after) else 0.0,
                     "cloud_again_after_end_s": (back["t_pc"].iloc[0] - s["t1"]) / 1000 if len(back) else np.nan})
    return rows


def hysteresis_sim(r: dict, upper: float = 150.0, lowers=(150, 140, 130, 120, 100)) -> list[dict]:
    """Kayıtlı RTT dizisinde 'RTT > üst -> edge; RTT < alt -> cloud; arada önceki yol' kuralı. alt = üst: bugünkü kural.
    Yalnızca yol değişimi sayısını ve Edge payını verir; gecikmeyi benzetmez. RTT ölçülemeyen pencere Edge sayılır."""
    d = r["log"][(r["log"]["path"] != NO) & (r["log"]["inst"] >= 0)]
    rtt = pd.to_numeric(d["rtt_ms"], errors="coerce").values
    real = int((d["path"].values[1:] != d["path"].values[:-1]).sum())
    rows = []
    for lo in lowers:
        state, sw, edge_n = None, 0, 0
        for v in rtt:
            new = "edge" if (np.isnan(v) or v > upper) else "cloud" if (v < lo or lo >= upper) else (state or "cloud")
            sw += state is not None and new != state
            state = new
            edge_n += new == "edge"
        rows.append({"arm": r["arm"], "kind": r["kind"], "session": r["check"]["session"], "upper_ms": upper, "lower_ms": lo,
                     "switches": int(sw), "switches_logged": real, "edge_share": edge_n / len(d) if len(d) else np.nan})
    return rows


def figure(runs: list[dict], scen: str, out: Path) -> list[str]:
    sel = [r for a in ARMS for r in runs if r["arm"] == a and r["kind"] == scen]
    if not sel:
        return []
    al.setup_style()
    order = ["edge", "cloud", "cloud_raw"]
    fig, axes = plt.subplots(len(sel), 1, figsize=(2 * al.SINGLE_COL_IN, 1.25 * len(sel) + 0.7), sharex=True, sharey=True, squeeze=False)
    ref = [s for s in sel[0]["inst"] if s["cycle"] == 1]
    t_ref = ref[0]["t0"]
    for ax, r in zip(axes[:, 0], sel):
        d = r["log"][(r["log"]["path"] != NO) & (r["log"]["inst"] >= 0)]
        start = {s["cycle"]: min(v["t0"] for v in r["inst"] if v["cycle"] == s["cycle"]) for s in r["inst"]}
        cyc = d["inst"].map(lambda k: r["inst"][k]["cycle"])
        x = (d["t_pc"] - cyc.map(start)) / 1000
        for p in [p for p in order if (d["path"] == p).any()]:
            m = d["path"] == p
            ax.scatter(x[m], d["age_ms"][m].clip(lower=10), s=3, color=al.path_color(p, order), alpha=0.6, linewidths=0, rasterized=True)
        for s in ref:
            ax.axvline((s["t0"] - t_ref) / 1000, color=al.AXIS, lw=0.5, zorder=0)
        ax.axhline(LATE_MS, color=al.INK2, lw=0.5, ls=(0, (1, 2)))
        ax.set_yscale("log")
        ax.set_ylim(15, 40000)
        ax.set_title(ARM_TR[r["arm"]], loc="left", fontsize=8, color=al.INK, pad=2)
        ax.set_ylabel("Sonuç yaşı (ms)")
    top = axes[0, 0]
    for s in ref:
        label = {"0": "0", "kesinti": "kesinti"}.get(s["label"], s["label"])
        top.text(((s["t0"] + s["t1"]) / 2 - t_ref) / 1000, 1.22, label, transform=top.get_xaxis_transform(), ha="center", va="bottom", fontsize=6.5, color=al.INK2)
    top.text(0, 1.42, "Sunucuya eklenen gecikme (ms)", transform=top.transAxes, ha="left", va="bottom", fontsize=6.5, color=al.INK2)
    axes[-1, 0].set_xlabel("Döngü başından süre (sn); döngüler üst üste")
    axes[-1, 0].set_xlim(0, (ref[-1]["t1"] - t_ref) / 1000)
    used = [p for p in order if any((r["log"]["path"] == p).any() for r in sel)]
    fig.legend(handles=[Line2D([], [], marker="o", ls="", ms=3.5, color=al.path_color(p, order), label=PATH_TR[p]) for p in used]
               + [Line2D([], [], color=al.INK2, lw=0.6, ls=(0, (1, 2)), label="1 sn (geç pencere sınırı)")],
               loc="lower center", ncol=len(used) + 1, bbox_to_anchor=(0.5, -0.02), handletextpad=0.4, columnspacing=1.2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    return al.save(fig, out, f"fig_{scen}")


def tr(v, nd=0, pct=False):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "–"
    if pct:
        return ("%" + f"{100 * v:.{nd}f}").replace(".", ",")
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cycle-s", type=float, default=150.0, help="olaysız kayıtların bootstrap için bölüneceği blok süresi")
    ap.add_argument("--boot", type=int, default=4000)
    ap.add_argument("--min-overlap", type=float, default=0.85)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    runs = [load_run(f, a.cycle_s) for f in a.runs]
    dup = pd.Series([(r["arm"], r["kind"]) for r in runs]).value_counts()
    if (dup > 1).any():
        raise SystemExit(f"Aynı kol ve türden birden çok kayıt verildi: {dup[dup > 1].to_dict()}")
    pd.DataFrame([r["check"] for r in runs]).to_csv(a.out / "kayitlar.csv", index=False)

    # --- Bölümler
    rows = []
    for r in runs:
        for cls in dict.fromkeys(s["cls"] for s in r["inst"]):
            ks = [k for k, s in enumerate(r["inst"]) if s["cls"] == cls]
            w = r["log"][r["log"]["inst"].isin(ks)]
            rows.append({"arm": r["arm"], "kind": r["kind"], "phase": cls, "instances": len(ks),
                         "seconds": sum(r["inst"][k]["t1"] - r["inst"][k]["t0"] for k in ks) / 1000, **stats(w)})
    phases = pd.DataFrame(rows)
    phases.to_csv(a.out / "bolumler.csv", index=False)

    # --- Doğruluk (kaydın tamamı)
    acc_rows, clip_tables = [], {}
    for r in runs:
        res = al.field_accuracy(str(r["check"]["session"]), r["log"], r["prog"], r["off"], a.min_overlap)
        if res is None:
            continue
        cls_rows, clips, info = res
        allrow = next(x for x in cls_rows if x["label"] == "ALL")
        C = pd.DataFrame(clips)
        clip_tables[(r["arm"], r["kind"])] = C[C["recorded"]].set_index("clip")["correct"]
        acc_rows.append({"arm": r["arm"], "kind": r["kind"], "session": r["check"]["session"], "clips": allrow["clips"], "clip_acc": allrow["clip_acc"],
                         "ci_low": allrow["clip_acc_ci_low"], "ci_high": allrow["clip_acc_ci_high"], "window_acc_raw": allrow["window_acc_raw"],
                         "windows_inferred": allrow["windows_inferred"], "paths": info["paths"], "align_lag_ms": info["align_lag_ms"]})
    acc = pd.DataFrame(acc_rows)
    acc.to_csv(a.out / "dogruluk.csv", index=False)

    # --- Senaryolar
    kinds = {r["kind"] for r in runs}
    scens = [s for s in ("iyi_ag", "kotulesen_ag", "kesinti", "cpu", "karma") if s == "iyi_ag" or s in kinds]
    srows, parts_of = [], {}
    for scen in scens:
        for arm in ARMS:
            parts = scenario_windows(runs, scen, arm)
            if not parts:
                continue
            parts_of[(scen, arm)] = parts
            w = pd.concat([p[1] for p in parts]).sort_values("t_pc")
            src = "+".join(sorted({p[0]["kind"] for p in parts}))
            own = [p[0] for p in parts if p[0]["kind"] == (scen if scen != "iyi_ag" else "olaysiz") or (arm == "edge" and p[0]["kind"] == "olaysiz")]
            ac = acc[(acc["arm"] == arm) & (acc["kind"] == own[0]["kind"])] if own and len(acc) else pd.DataFrame()
            st = stats(w)
            minutes = sum(s["t1"] - s["t0"] for p in parts for k, s in enumerate(p[0]["inst"]) if k in set(p[1]["inst"])) / 60000
            unproc = sum(unprocessed_s(p[0]["log"], [(s["t0"], s["t1"]) for k, s in enumerate(p[0]["inst"]) if k in set(p[1]["inst"])]) for p in parts)
            srows.append({"scenario": scen, "arm": arm, "source_kinds": src, "minutes": minutes, **st, "unprocessed_s": unproc,
                          "switches_per_min": st["switches"] / minutes if minutes else np.nan,
                          "clip_acc": ac["clip_acc"].iloc[0] if len(ac) else np.nan, "acc_ci_low": ac["ci_low"].iloc[0] if len(ac) else np.nan,
                          "acc_ci_high": ac["ci_high"].iloc[0] if len(ac) else np.nan, "acc_kind": ac["kind"].iloc[0] if len(ac) else ""})
    S = pd.DataFrame(srows)
    S.to_csv(a.out / "senaryolar.csv", index=False)

    # --- Karşılaştırma: adaptive kolları diğerlerine karşı
    crows = []
    for scen in scens:
        for arm, others in (("adaptive", ("edge", "cloud", "adaptive_sync")), ("adaptive_sync", ("edge", "cloud"))):
            if (scen, arm) not in parts_of:
                continue
            A = age_blocks(parts_of[(scen, arm)])
            sa = S[(S["scenario"] == scen) & (S["arm"] == arm)].iloc[0]
            for o in others:
                if (scen, o) not in parts_of:
                    continue
                B = age_blocks(parts_of[(scen, o)])
                so = S[(S["scenario"] == scen) & (S["arm"] == o)].iloc[0]
                lo, hi = boot_p95_diff(A, B, a.boot, rng)
                row = {"scenario": scen, "arm": arm, "other": o, "age_p95": sa["age_p95"], "other_age_p95": so["age_p95"],
                       "age_p95_diff": sa["age_p95"] - so["age_p95"], "age_ci_lo": lo, "age_ci_hi": hi, "blocks": len(A), "other_blocks": len(B),
                       "acc": sa["clip_acc"], "other_acc": so["clip_acc"], "acc_diff": np.nan, "acc_ci_lo": np.nan, "acc_ci_hi": np.nan, "acc_clips": 0}
                ka, ko = (arm, sa["acc_kind"]), (o, so["acc_kind"])
                if ka in clip_tables and ko in clip_tables:
                    j = pd.concat([clip_tables[ka], clip_tables[ko]], axis=1, join="inner").values.astype(float)
                    pick = rng.integers(0, len(j), (a.boot, len(j)))
                    v = (j[pick, 0] - j[pick, 1]).mean(axis=1)
                    row.update({"acc_diff": float((j[:, 0] - j[:, 1]).mean()), "acc_ci_lo": float(np.percentile(v, 2.5)),
                                "acc_ci_hi": float(np.percentile(v, 97.5)), "acc_clips": len(j)})
                row["age_verdict"] = "geride" if lo > 0 else "önde" if hi < 0 else "ayırt edilemiyor"
                row["acc_verdict"] = ("–" if not np.isfinite(row["acc_diff"]) else "geride" if row["acc_ci_hi"] < 0
                                      else "önde" if row["acc_ci_lo"] > 0 else "ayırt edilemiyor")
                crows.append(row)
    Cmp = pd.DataFrame(crows)
    Cmp.to_csv(a.out / "karsilastirma.csv", index=False)

    T = pd.DataFrame([t for r in runs if r["arm"].startswith("adaptive") for t in transitions(r)])
    T.to_csv(a.out / "gecisler.csv", index=False)
    O = pd.DataFrame([o for r in runs for o in outages(r)])
    O.to_csv(a.out / "kesintiler.csv", index=False)
    H = pd.DataFrame([h for r in runs if r["arm"].startswith("adaptive") and r["kind"] == "kotulesen_ag" for h in hysteresis_sim(r)])
    H.to_csv(a.out / "histerezis_benzetimi.csv", index=False)
    figs = [f for scen in NET_KINDS for f in figure(runs, scen, a.out)]

    # --- Özet
    L = ["# Uyarlanabilir mod: senaryo karşılaştırması (7.3)", "",
         "Gecikme: pencerenin işlenme süresi. Sonuç yaşı: kuyrukta bekleme + işlenme süresi. Geç: sonuç yaşı 1 sn'den büyük. "
         "İstatistikler çıkarım yapılan pencereler üzerinden. İşlenmeyen ses: işleme takıldığı için mikrofondan hiç okunmayan, "
         "pencereye dönüşmeyen ses (beklenen eksi okunan pencere); istatistiklere girmez.", ""]
    for scen in scens:
        g = S[S["scenario"] == scen]
        if not len(g):
            continue
        L += [f"## {SCEN_TR[scen]}", "",
              "| Kol | Kaynak | Süre (dk) | Çıkarım | Gecikme ortanca / %95 (ms) | Sonuç yaşı ortanca / %95 / en çok (ms) | Geç | İşlenmeyen ses (sn) | Cloud payı | Başarısız istek | Yol değişimi | Doğruluk (kayıt) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for _, x in g.iterrows():
            accs = f"{tr(x['clip_acc'], 0, True)} [{tr(x['acc_ci_low'], 0, True)}–{tr(x['acc_ci_high'], 0, True)}]" if np.isfinite(x["clip_acc"]) else "–"
            L.append(f"| {ARM_TR[x['arm']]} | {x['source_kinds']} | {tr(x['minutes'], 1)} | {x['n_inferred']} | {tr(x['latency_med'])} / {tr(x['latency_p95'])} | "
                     f"{tr(x['age_med'])} / {tr(x['age_p95'])} / {tr(x['age_max'])} | {tr(x['late_share'], 1, True)} | {tr(x['unprocessed_s'], 1)} | {tr(x['cloud_share'], 0, True)} | "
                     f"{x['cloud_failed']} | {x['switches']} | {accs} |")
        c = Cmp[Cmp["scenario"] == scen] if len(Cmp) else Cmp
        if len(c):
            L += ["", "| Kol | Karşı | Sonuç yaşı %95 farkı (ms) | %95 GA | Yaş | Doğruluk farkı (puan) | %95 GA | Doğruluk |", "|---|---|---|---|---|---|---|---|"]
            for _, x in c.iterrows():
                L.append(f"| {ARM_TR[x['arm']]} | {ARM_TR[x['other']]} | {tr(x['age_p95_diff'])} | {tr(x['age_ci_lo'])} … {tr(x['age_ci_hi'])} | {x['age_verdict']} | "
                         f"{tr(100 * x['acc_diff'], 0) if np.isfinite(x['acc_diff']) else '–'} | "
                         f"{(tr(100 * x['acc_ci_lo'], 0) + ' … ' + tr(100 * x['acc_ci_hi'], 0)) if np.isfinite(x['acc_diff']) else '–'} | {x['acc_verdict']} |")
            ad = c[(c["arm"] == "adaptive") & c["other"].isin(["edge", "cloud"])]
            if len(ad) == 2:
                behind = [f"{ARM_TR[x['other']]} karşısında {what}" for _, x in ad.iterrows()
                          for what, v in (("sonuç yaşında", x["age_verdict"]), ("doğrulukta", x["acc_verdict"])) if v == "geride"]
                noacc = " Doğruluk bu senaryoda ayrı ölçülmedi; karar yalnızca sonuç yaşına dayanıyor." if (ad["acc_verdict"] == "–").any() else ""
                L += ["", "**Karar (ölçümden önce yazılan tanımla):** Adaptive " + ("kazanıyor (iki kola karşı da geride değil)." if not behind
                                                                                else "kazanmıyor: " + "; ".join(behind) + " geride.") + noacc]
        L.append("")
    if len(phases):
        L += ["## Bölümler", "", "| Kol | Kayıt türü | Bölüm | Süre (sn) | Çıkarım | RTT ortanca [en az–en çok] | Gecikme ortanca / %95 | Sonuç yaşı ortanca / %95 / en çok | Geç | Cloud payı | Başarısız | Yol değişimi | Karar süresi ortanca / en çok (ms) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for _, x in phases.iterrows():
            L.append(f"| {ARM_TR[x['arm']]} | {x['kind']} | {x['phase']} | {tr(x['seconds'])} | {x['n_inferred']} | {(tr(x['rtt_med']) + ' [' + tr(x['rtt_min']) + '–' + tr(x['rtt_max']) + ']') if np.isfinite(x['rtt_med']) else '–'} | "
                     f"{tr(x['latency_med'])} / {tr(x['latency_p95'])} | {tr(x['age_med'])} / {tr(x['age_p95'])} / {tr(x['age_max'])} | {tr(x['late_share'], 1, True)} | "
                     f"{tr(x['cloud_share'], 0, True)} | {x['cloud_failed']} | {x['switches']} | {(tr(x['decision_ms_med'], 2) + ' / ' + tr(x['decision_ms_max'], 0)) if np.isfinite(x['decision_ms_med']) else '–'} |")
        L.append("")
    if len(O):
        L += ["## Kesintiler", "", "| Kol | Döngü | Başarısız istek | Bekleme (sn) | İşlenmeyen ses (sn; kesinti + 60 sn) | Kesintide gecikme ortanca / %95 (ms) | Kesintide geç pencere | En büyük sonuç yaşı (ms) | Bitişten sonra son geç pencere (sn) | Bitişten sonra Cloud'a dönüş (sn) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for _, x in O.iterrows():
            L.append(f"| {ARM_TR[x['arm']]} | {x['cycle']} | {x['cloud_failed']} | {tr(x['stall_s'], 1)} | {tr(x['unprocessed_s'], 1)} | {tr(x['latency_med_during'])} / {tr(x['latency_p95_during'])} | "
                     f"{tr(x['late_share_during'], 0, True)} | {tr(x['age_max'])} | {tr(x['late_until_after_end_s'], 1)} | {tr(x['cloud_again_after_end_s'], 1)} |")
        L.append("")
    if len(T):
        g = T.groupby(["arm", "kind", "segment", "from", "to"])["delay_s"].agg(["count", "median", "max"]).reset_index()
        L += ["## Yol değişiminin gecikmesi (adaptive)", "", "| Kol | Kayıt türü | Bölüm | Geçiş | Sayı | Ortanca (sn) | En çok (sn) |", "|---|---|---|---|---|---|---|"]
        L += [f"| {ARM_TR[x['arm']]} | {x['kind']} | {x['segment']} | {x['from']} → {x['to']} | {x['count']} | {tr(x['median'], 1)} | {tr(x['max'], 1)} |" for _, x in g.iterrows()]
        L.append("")
    if len(H):
        L += ["## Histerezis benzetimi (kötüleşen ağ kayıtlarının RTT dizisi; uygulama değişmedi)", "",
              "Kural: RTT > 150 ms ise Edge; RTT < alt eşik ise Cloud; arada önceki yol. Alt eşik 150 = bugünkü kural.", "",
              "| Kol | Alt eşik (ms) | Yol değişimi | Logdaki yol değişimi | Edge payı |", "|---|---|---|---|---|"]
        L += [f"| {ARM_TR[x['arm']]} | {tr(x['lower_ms'])} | {x['switches']} | {x['switches_logged']} | {tr(x['edge_share'], 0, True)} |" for _, x in H.iterrows()]
        L.append("")
    L += ["## Kayıtlar", "", "| Kol | Tür | Klasör | Kat | Pencere | Beklenen | İşlenmeyen ses (sn) | Kayıp | Profil tam | Çalma tam | Ekran sorunu (satır) | Başarısız istek | En uzun kuyruk (ms) | Sıcaklık (°C) | İlk bölüm geç yazıldı (sn) | Pil (%) | Çalmada RMS ortanca / %90 | Sessiz pencere payı |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        c = r["check"]
        L.append(f"| {ARM_TR[c['arm']]} | {c['kind']} | `{c['folder']}` | {c['fold']} | {c['rows']} | {c['expected_windows']} | {tr(c['unprocessed_s'], 1)} | {c['lost_windows']} | {c['profile_complete']} | {c['playback_complete']} | "
                 f"{c['screen_bad_rows']} | {c['cloud_failed']} | {tr(c['queue_max_ms'])} | {tr(c['temp_start_c'])} → {tr(c['temp_max_c'])} | {tr(c['first_segment_logged_late_s'], 1)} | "
                 f"{tr(c['battery_start_pct'])} → {tr(c['battery_end_pct'])} | {tr(c['rms_median'], 4)} / {tr(c['rms_p90'], 4)} | {tr(c['silent_share'], 1, True)} |")
    if figs:
        L += ["", "Şekiller: " + ", ".join(f"`{f}`" for f in figs)]
    (a.out / "ozet.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (a.out / "ozet.json").write_text(json.dumps({"late_ms": LATE_MS, "bootstrap": a.boot, "seed": a.seed, "cycle_s": a.cycle_s,
                                                 "runs": [r["check"] for r in runs]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print((a.out / "ozet.md").read_text(encoding="utf-8"))
    print(f"Çıktı: {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
