"""
Sunucu modeli aday mimarilerini YALNIZCA DOĞRULAMA VERİSİYLE karşılaştırır (YAPILACAKLAR 4. bölüm, adım 2).

Hiçbir test katı okunmaz: yalnızca --val-only koşularının yazdığı fold10_valonly.json ve
fold10_val_epochs.npz dosyaları (Fold 10 ayrımının eğitim katlarından ayrılan, kaynak kayıt
bazlı doğrulama kümesi: 5 242 pencere, 861 kayıt, 143 kaynak kayıt) kullanılır.

Referans: telefon modelinin aynı kümedeki denemesi (CPU, tarif_denemeleri_v2/sabit30_kosinus).
Ek denetim: aynı telefon mimarisinin ekran kartında koşulmuş hâli (ortam aynı davranıyor mu).

ÖLÇÜT (aday sonuçları görülmeden önce sabitlendi, 15 Aralık 2026):
  Bir aday telefon modelini "belirgin biçimde" geçmiş sayılır, eğer son epoch'ta kayıt bazında
  (pencere oylaması) doğrulama doğruluğu telefon modelinden EN AZ 3,0 PUAN yüksekse VE kaynak kayıt
  (fsID) bazında eşleştirilmiş bootstrap ile farkın %95 aralığı SIFIRI DIŞLIYORSA.
  Seçim: ölçütü geçenler arasında kayıt bazında en yüksek olan; ondan küçük (daha az parametreli)
  bir aday ölçütü geçiyor ve aradaki farkın %95 aralığı sıfırı içeriyorsa küçük olan.
  Hiçbiri geçmiyorsa 10 katlı koşu başlatılmaz.

Kullanım:
    python analyze_arch_trial.py                      # hepsi hazırsa
    python analyze_arch_trial.py --only telefon_gpu   # yalnızca ortam denetimi
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from train_10fold_v2 import vote

BASE_DIR = Path(__file__).resolve().parent
REF_DIR = BASE_DIR / "tarif_denemeleri_v2" / "sabit30_kosinus"
OUT_DIR = BASE_DIR / "mimari_denemeleri_server"
FOLD = 10
MIN_GAIN, N_BOOT = 3.0, 10000

INK, MUTED, GRID = "#1f2328", "#59636e", "#d9dee3"
# Sabit sıra (doğrulayıcıdan geçti, --pairs all): telefon, A, B, C
COLORS = {"telefon": "#257de0", "A_genis": "#f47230", "B_derin": "#00b894", "C_genis_derin": "#a8558c"}
LABELS = {"telefon_cpu": "Telefon (CPU, referans)", "telefon_gpu": "Telefon (GPU)", "A_genis": "A: geniş",
          "B_derin": "B: derin", "C_genis_derin": "C: geniş ve derin"}
PHONE_PARAMS = 286090


def load_run(d: Path):
    j = json.loads((d / f"fold{FOLD}_valonly.json").read_text(encoding="utf-8"))
    with np.load(d / f"fold{FOLD}_val_epochs.npz") as z:
        arr = {k: z[k] for k in z.files}
    arch = None
    if (d / "mimari.json").exists():
        arch = json.loads((d / "mimari.json").read_text(encoding="utf-8"))[-1]
    return {"json": j, "npz": arr, "arch": arch, "dir": d}


def accuracies(run):
    """Saklanan olasılıklardan epoch başına pencere ve kayıt (oylama) doğruluğu; betiğin yazdıklarıyla denetlenir."""
    z, j = run["npz"], run["json"]
    y_w, clip, y_c = z["val_window_label"], z["val_window_clip"], z["val_clip_label"]
    P = z["val_window_probs_epochs"]
    win = np.array([(P[e].argmax(1) == y_w).mean() for e in range(len(P))])
    clp = np.array([(vote(P[e], clip, len(y_c)).argmax(1) == y_c).mean() for e in range(len(P))])
    dw = np.abs(win - np.array(j["val_window_accuracy_per_epoch"])).max()
    dc = np.abs(clp - np.array(j["val_clip_voting_accuracy_per_epoch"])).max()
    assert dw < 1e-4 and dc < 1e-4, f"saklanan olasılıklar JSON ile uyuşmuyor ({dw:.1e}, {dc:.1e})"
    return win, clp


def correct_last(run):
    z = run["npz"]
    p = z["val_window_probs_epochs"][-1]
    w_ok = p.argmax(1) == z["val_window_label"]
    c_ok = vote(p, z["val_window_clip"], len(z["val_clip_label"])).argmax(1) == z["val_clip_label"]
    return w_ok, c_ok


def main():
    ap = argparse.ArgumentParser(description="Sunucu modeli adaylarını doğrulama verisiyle karşılaştır")
    ap.add_argument("--only", nargs="*", default=None, help="yalnızca bu koşular (klasör adları)")
    ap.add_argument("--no-fig", action="store_true")
    args = ap.parse_args()

    ref = load_run(REF_DIR)
    zr = ref["npz"]
    names = args.only or ["telefon_gpu", "A_genis", "B_derin", "C_genis_derin"]
    runs = {}
    for n in names:
        d = OUT_DIR / n
        if not (d / f"fold{FOLD}_valonly.json").exists():
            print(f"[atlandı] {n}: çıktı yok")
            continue
        r = load_run(d)
        same = all(np.array_equal(r["npz"][k], zr[k]) for k in
                   ("val_window_label", "val_window_fsid", "val_window_clip", "val_clip_label", "val_clip_name"))
        if not same:
            raise SystemExit(f"{n}: doğrulama kümesi referansla aynı değil")
        if "test" not in r["json"]["mode"] or "yüklenmedi" not in r["json"]["mode"]:
            raise SystemExit(f"{n}: yalnız-doğrulama kipinde koşulmamış")
        runs[n] = r
    if not runs:
        raise SystemExit("Karşılaştırılacak koşu yok.")
    print(f"doğrulama kümesi {len(runs)} koşuda referansla aynı: {len(zr['val_window_label'])} pencere, "
          f"{len(zr['val_clip_label'])} kayıt, {len(np.unique(zr['val_window_fsid']))} kaynak kayıt")

    # ------------------------------------------------------------------ kaynak bazında bootstrap
    v_fsid = zr["val_window_fsid"]
    first = np.unique(zr["val_window_clip"], return_index=True)[1]
    clip_fsid = v_fsid[first]
    groups = np.unique(v_fsid)
    w_by_g = [np.flatnonzero(v_fsid == g) for g in groups]
    c_by_g = [np.flatnonzero(clip_fsid == g) for g in groups]
    picks = np.random.default_rng(0).integers(0, len(groups), size=(N_BOOT, len(groups)))

    def boot_diff(a_ok, b_ok, by_g):
        na = np.array([a_ok[i].sum() for i in by_g], dtype=float)
        nb = np.array([b_ok[i].sum() for i in by_g], dtype=float)
        nn = np.array([len(i) for i in by_g], dtype=float)
        tot = nn[picks].sum(1)
        d = 100 * (na[picks].sum(1) - nb[picks].sum(1)) / tot
        return [float(x) for x in np.percentile(d, [2.5, 97.5])]

    allruns = {"telefon_cpu": ref, **runs}
    stat = {}
    for n, r in allruns.items():
        win, clp = accuracies(r)
        w_ok, c_ok = correct_last(r)
        j = r["json"]
        params = r["arch"]["description"]["params"] if r["arch"] else PHONE_PARAMS
        stat[n] = {
            "win": win, "clip": clp, "w_ok": w_ok, "c_ok": c_ok, "params": params,
            "train_acc_last": j["history"]["accuracy"][-1], "val_loss_last": j["history"]["val_loss"][-1],
            "train_loss_last": j["history"]["loss"][-1],
            "epoch_sec_median": float(np.median(j["epoch_seconds"])), "train_min": j["train_seconds"] / 60,
            "epochs": j["epochs_trained"], "schedule": j["schedule"], "seed": j["seed"],
            "deterministic": j["deterministic_ops"], "hw": j.get("hardware_software", {}),
        }
        for k in ("schedule", "seed"):
            if j[k] != ref["json"][k]:
                raise SystemExit(f"{n}: {k} referanstan farklı: {j[k]} != {ref['json'][k]}")

    # ------------------------------------------------------------------ ortam denetimi (telefon CPU - GPU)
    env = None
    if "telefon_gpu" in stat:
        a, b = stat["telefon_gpu"], stat["telefon_cpu"]
        hg, hc = runs["telefon_gpu"]["json"]["history"], ref["json"]["history"]
        pg = runs["telefon_gpu"]["npz"]["val_window_probs_epochs"]
        pc = zr["val_window_probs_epochs"]
        env = {
            "epoch1": {k: [hc[k][0], hg[k][0]] for k in ("loss", "accuracy", "val_loss", "val_accuracy")},
            "max_abs_diff_per_epoch_train_loss": float(np.abs(np.array(hg["loss"]) - np.array(hc["loss"])).max()),
            "mean_abs_diff_val_window_acc_pts": float(100 * np.abs(a["win"] - b["win"]).mean()),
            "mean_abs_diff_val_clip_acc_pts": float(100 * np.abs(a["clip"] - b["clip"]).mean()),
            "last_epoch": {"pencere": [100 * b["win"][-1], 100 * a["win"][-1]], "kayit": [100 * b["clip"][-1], 100 * a["clip"][-1]]},
            "last_epoch_diff_ci": {"pencere": boot_diff(a["w_ok"], b["w_ok"], w_by_g),
                                   "kayit": boot_diff(a["c_ok"], b["c_ok"], c_by_g)},
            "last5_mean": {"pencere": [100 * b["win"][-5:].mean(), 100 * a["win"][-5:].mean()],
                           "kayit": [100 * b["clip"][-5:].mean(), 100 * a["clip"][-5:].mean()]},
            "last_epoch_window_argmax_agreement": float((pg[-1].argmax(1) == pc[-1].argmax(1)).mean()),
            "epoch1_val_probs_max_abs_diff": float(np.abs(pg[0] - pc[0]).max()),
            "bit_identical": bool(np.array_equal(pg, pc)),
        }
        print("\n=== Ortam denetimi: telefon mimarisi, CPU (referans) - GPU ===")
        for k, (c, g) in env["epoch1"].items():
            print(f"  epoch 1 {k:13s} CPU {c:.5f} | GPU {g:.5f} | fark {g - c:+.5f}")
        print(f"  epoch 1 doğrulama olasılıklarında en büyük fark: {env['epoch1_val_probs_max_abs_diff']:.2e} "
              f"(bit düzeyinde aynı: {env['bit_identical']})")
        print(f"  30 epoch boyunca ortalama mutlak fark: pencere {env['mean_abs_diff_val_window_acc_pts']:.2f} puan, "
              f"kayıt {env['mean_abs_diff_val_clip_acc_pts']:.2f} puan")
        for k in ("pencere", "kayit"):
            c, g = env["last_epoch"][k]
            lo, hi = env["last_epoch_diff_ci"][k]
            c5, g5 = env["last5_mean"][k]
            print(f"  son epoch {k:8s} CPU {c:.2f} | GPU {g:.2f} | fark {g - c:+.2f} [%95: {lo:+.2f}, {hi:+.2f}] "
                  f"| son 5 epoch ort. CPU {c5:.2f} | GPU {g5:.2f}")
        print(f"  son epoch'ta aynı kararı veren doğrulama penceresi: %{100 * env['last_epoch_window_argmax_agreement']:.1f}")

    # ------------------------------------------------------------------ adaylar
    cands = [n for n in ("A_genis", "B_derin", "C_genis_derin") if n in stat]
    rows, verdict = [], {}
    refs = [("telefon_cpu", "cpu")] + ([("telefon_gpu", "gpu")] if "telefon_gpu" in stat else [])
    for n in ["telefon_cpu"] + [k for k in ("telefon_gpu",) if k in stat] + cands:
        s = stat[n]
        row = {"kosu": n, "parametre": s["params"], "pencere": 100 * s["win"][-1], "kayit": 100 * s["clip"][-1],
               "pencere_son5": 100 * s["win"][-5:].mean(), "kayit_son5": 100 * s["clip"][-5:].mean(),
               "egitim_dogr": 100 * s["train_acc_last"], "dogr_kayip": s["val_loss_last"],
               "epoch_sn": s["epoch_sec_median"], "egitim_dk": s["train_min"]}
        for rn, tag in refs:
            if n == rn or (n.startswith("telefon") and tag == "gpu"):
                continue
            b = stat[rn]
            row[f"kayit_fark_{tag}"] = 100 * (s["clip"][-1] - b["clip"][-1])
            row[f"kayit_fark_{tag}_ci"] = boot_diff(s["c_ok"], b["c_ok"], c_by_g)
            row[f"pencere_fark_{tag}"] = 100 * (s["win"][-1] - b["win"][-1])
            row[f"pencere_fark_{tag}_ci"] = boot_diff(s["w_ok"], b["w_ok"], w_by_g)
        rows.append(row)
        if n in cands:
            v = {}
            for rn, tag in refs:
                d, (lo, hi) = row[f"kayit_fark_{tag}"], row[f"kayit_fark_{tag}_ci"]
                v[tag] = {"fark": d, "ci": [lo, hi], "gecti": bool(d >= MIN_GAIN and lo > 0)}
            verdict[n] = v

    print("\n=== Son epoch (30), doğrulama kümesi (%); fark = aday - telefon, [%95 kaynak bazında bootstrap] ===")
    for r in rows:
        line = (f"{LABELS[r['kosu']]:26s} {r['parametre']:>10,d} parametre | pencere {r['pencere']:.2f} | kayıt {r['kayit']:.2f} "
                f"| son 5 epoch ort. {r['pencere_son5']:.2f} / {r['kayit_son5']:.2f} | eğitim {r['egitim_dogr']:.1f} "
                f"| epoch {r['epoch_sn']:.0f} sn, toplam {r['egitim_dk']:.1f} dk")
        print(line)
        for tag in ("cpu", "gpu"):
            if f"kayit_fark_{tag}" in r:
                lo, hi = r[f"kayit_fark_{tag}_ci"]
                wlo, whi = r[f"pencere_fark_{tag}_ci"]
                print(f"      telefon ({tag.upper()}) ile fark: kayıt {r[f'kayit_fark_{tag}']:+.2f} [{lo:+.2f}, {hi:+.2f}] | "
                      f"pencere {r[f'pencere_fark_{tag}']:+.2f} [{wlo:+.2f}, {whi:+.2f}]")

    pair = {}
    if len(cands) > 1:
        print("\n=== Adaylar arası (kayıt bazında, son epoch; satır - sütun) ===")
        for i, a in enumerate(cands):
            for b in cands[i + 1:]:
                d = 100 * (stat[a]["clip"][-1] - stat[b]["clip"][-1])
                lo, hi = boot_diff(stat[a]["c_ok"], stat[b]["c_ok"], c_by_g)
                pair[f"{a}-{b}"] = {"fark": d, "ci": [lo, hi]}
                print(f"  {a} - {b}: {d:+.2f} [{lo:+.2f}, {hi:+.2f}]")

    choice = None
    if cands:
        print(f"\n=== Ölçüt: kayıt bazında fark >= {MIN_GAIN:.1f} puan VE %95 aralığın alt ucu > 0 (referans: telefon, CPU) ===")
        for n in cands:
            for tag, v in verdict[n].items():
                print(f"  {LABELS[n]:20s} telefon ({tag.upper()}): {v['fark']:+.2f} [{v['ci'][0]:+.2f}, {v['ci'][1]:+.2f}] -> "
                      f"{'GEÇTİ' if v['gecti'] else 'geçmedi'}")
        passed = [n for n in cands if verdict[n]["cpu"]["gecti"]]
        if passed:
            best = max(passed, key=lambda n: stat[n]["clip"][-1])
            choice = best
            for n in sorted(passed, key=lambda n: stat[n]["params"]):
                if stat[n]["params"] >= stat[best]["params"]:
                    break
                lo, hi = boot_diff(stat[best]["c_ok"], stat[n]["c_ok"], c_by_g)
                if lo <= 0 <= hi:                      # en iyiyle farkı aralığın içinde: küçük olan
                    choice = n
                    break
            print(f"  ölçütü geçenler: {passed} | kayıt bazında en yüksek: {best} | kurala göre seçim: {choice}")
        else:
            print("  ölçütü geçen aday yok -> kurala göre 10 katlı koşu başlatılmaz")

    # sınıf bazında (kayıt, son epoch)
    cn = [str(c) for c in zr["class_names"]]
    y_c = zr["val_clip_label"]
    pc_rows = []
    for c, name in enumerate(cn):
        m = y_c == c
        pc_rows.append({"sinif": name, "kayit_n": int(m.sum()),
                        **{n: round(100 * stat[n]["c_ok"][m].mean(), 1) for n in stat}})
    pc = pd.DataFrame(pc_rows)
    print("\n=== Sınıf bazında doğrulama duyarlılığı, kayıt (oylama), son epoch (%) ===")
    print(pc.to_string(index=False))

    # ------------------------------------------------------------------ dosyalar
    if args.only:
        return
    pc.to_csv(OUT_DIR / "sinif_bazinda.csv", index=False)
    ep = pd.DataFrame({"epoch": np.arange(1, 31)})
    for n, s in stat.items():
        ep[f"{n}_pencere"] = np.round(100 * s["win"], 3)
        ep[f"{n}_kayit"] = np.round(100 * s["clip"], 3)
        ep[f"{n}_egitim_dogr"] = np.round(100 * np.array(allruns[n]["json"]["history"]["accuracy"]), 3)
    ep.to_csv(OUT_DIR / "dogrulama_egrileri.csv", index=False)

    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, np.integer)):
            return float(o)
        return o

    summary = {
        "olcut": {"en_az_puan": MIN_GAIN, "bootstrap": N_BOOT, "birim": "kaynak kayıt (fsID)", "metrik": "kayıt bazında (oylama), son epoch",
                  "referans": "telefon (CPU)"},
        "dogrulama_kumesi": {"pencere": int(len(zr["val_window_label"])), "kayit": int(len(y_c)), "kaynak": int(len(groups))},
        "ortam_denetimi": env, "satirlar": rows, "karar": verdict, "adaylar_arasi": pair, "kurala_gore_secim": choice,
    }
    (OUT_DIR / "karsilastirma.json").write_text(json.dumps(clean(summary), indent=2, ensure_ascii=False), encoding="utf-8")

    md = ["# Sunucu modeli adayları: doğrulama karşılaştırması", "",
          f"Yalnızca doğrulama verisi (Fold 10 ayrımının eğitim katlarından, kaynak kayıt bazlı): "
          f"{len(zr['val_window_label'])} pencere, {len(y_c)} kayıt, {len(groups)} kaynak kayıt. Hiçbir test katı yüklenmedi.",
          "Tarif hepsinde aynı (sabit 30 epoch, 5 epoch ısınma, kosinüsle sıfıra, son epoch'un ağırlıkları, tohum 52).", "",
          "| Koşu | Parametre | Pencere | Kayıt (oylama) | Kayıtta fark (telefon CPU) | %95 aralık | Eğitim doğr. | Epoch (sn) |",
          "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        d = f"{r['kayit_fark_cpu']:+.2f}" if "kayit_fark_cpu" in r else "-"
        ci = f"[{r['kayit_fark_cpu_ci'][0]:+.2f}, {r['kayit_fark_cpu_ci'][1]:+.2f}]" if "kayit_fark_cpu_ci" in r else "-"
        par = f"{r['parametre']:,}".replace(",", " ")
        md.append(f"| {LABELS[r['kosu']]} | {par} | {r['pencere']:.2f} | {r['kayit']:.2f} | {d} | {ci} | "
                  f"{r['egitim_dogr']:.1f} | {r['epoch_sn']:.0f} |")
    md += ["", f"Ölçüt (sonuçlardan önce sabitlendi): kayıt bazında fark en az {MIN_GAIN:.1f} puan ve %95 aralık sıfırı dışlıyor.",
           f"Kurala göre seçim: {choice or 'yok (ölçütü geçen aday yok)'}", ""]
    (OUT_DIR / "karsilastirma.md").write_text("\n".join(md), encoding="utf-8")

    if args.no_fig:
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": MUTED, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False})
    LABEL_GAP = 2.7   # puan; 8 pt yazının bu eksen ölçeğindeki yüksekliğinden biraz fazla
    SHORT = {"telefon_cpu": "Telefon CPU", "telefon_gpu": "Telefon GPU", "A_genis": "A", "B_derin": "B", "C_genis_derin": "C"}
    fig, axes = plt.subplots(2, 1, figsize=(7.8, 7.0), sharex=True)
    epx = np.arange(1, 31)
    order = ["telefon_cpu"] + [n for n in ("telefon_gpu", "A_genis", "B_derin", "C_genis_derin") if n in stat]
    for ax, key, title in ((axes[0], "win", "Pencere bazında"), (axes[1], "clip", "Kayıt bazında (pencere oylaması)")):
        ends = []
        for n in order:
            col = COLORS["telefon" if n.startswith("telefon") else n]
            style = dict(lw=1.4, ls=(0, (4, 2)), marker=None) if n == "telefon_cpu" else dict(lw=2, marker="o", ms=3)
            ax.plot(epx, 100 * stat[n][key], color=col, label=LABELS[n], **style)
            ends.append((100 * stat[n][key][-1], n))
        # uç değer etiketleri: çakışmasın diye dikeyde en az LABEL_GAP puan aralıkla, iki yöne açılarak dizilir;
        # yerinden oynayan etiket hangi çizgiye ait olduğu anlaşılsın diye kısa adıyla ve ince bir kılavuz çizgiyle yazılır
        ends.sort()
        ypos = [v for v, _ in ends]
        for _ in range(200):
            moved = False
            for i in range(1, len(ypos)):
                gap = ypos[i] - ypos[i - 1]
                if gap < LABEL_GAP - 1e-9:
                    ypos[i - 1] -= (LABEL_GAP - gap) / 2
                    ypos[i] += (LABEL_GAP - gap) / 2
                    moved = True
            if not moved:
                break
        for (v, n), y in zip(ends, ypos):
            ax.plot([30.25, 30.95], [v, y], color=MUTED, lw=0.6, clip_on=False)
            ax.text(31.1, y, f"{v:.1f}  {SHORT[n]}", fontsize=8, color=INK, va="center")
        ax.set_ylabel("Doğrulama doğruluğu (%)")
        ax.set_title(title, loc="left", fontsize=10, color=INK)
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
    lo = min(100 * stat[n][k].min() for n in order for k in ("win", "clip"))
    hi = max(100 * stat[n][k].max() for n in order for k in ("win", "clip"))
    for ax in axes:
        ax.set_ylim(5 * np.floor(lo / 5) - 1, 5 * np.ceil(hi / 5) + 1)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.07, 1.0), frameon=False, fontsize=8, ncol=len(labels),
               columnspacing=1.2, handlelength=2.2)
    axes[1].set_xlabel("Epoch")
    axes[1].set_xlim(0.5, 37.5)
    axes[1].set_xticks([1, 5, 10, 15, 20, 25, 30])
    fig.align_ylabels(axes)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    for ext in ("png", "pdf"):
        fig.savefig(OUT_DIR / f"fig_dogrulama_egrileri.{ext}", dpi=200)
    print(f"\nYazıldı: {OUT_DIR.name}/karsilastirma.md, karsilastirma.json, dogrulama_egrileri.csv, sinif_bazinda.csv, "
          f"fig_dogrulama_egrileri.png/pdf")


if __name__ == "__main__":
    sys.exit(main())
