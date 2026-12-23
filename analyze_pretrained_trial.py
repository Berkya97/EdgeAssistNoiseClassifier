"""
Ön eğitimli sunucu modeli adaylarını (seçenek B) YALNIZCA DOĞRULAMA VERİSİYLE karşılaştırır.
Ön kayıt: on_egitimli_denemeleri_server/ON_KAYIT.md

Hiçbir test katı okunmaz: yalnızca --val-only koşularının yazdığı fold10_valonly.json ve
fold10_val_epochs.npz dosyaları (Fold 10 ayrımının eğitim katlarından ayrılan, kaynak kayıt bazlı
doğrulama kümesi: 5 242 pencere, 861 kayıt, 143 kaynak kayıt) kullanılır.

Referans: telefon modelinin aynı kümedeki denemesi (CPU, tarif_denemeleri_v2/sabit30_kosinus).

KURAL (Berkay, 15 Aralık 2026; hiçbir aday sonucu görülmeden önce):
  Doğrulama yalnızca kaba eleme. Son epoch'ta kayıt bazında (pencere oylaması) doğrulama doğruluğu
  telefon modelinden EN AZ 3,0 PUAN yüksek olan aday resmi 10 kata geçer. %95 aralık (kaynak kayıt
  bazında eşleştirilmiş bootstrap) raporlanır ama geçme şartı değildir. İkisi de geçerse ikisi için
  de 10 kat koşulur (önce YAMNet); hiçbiri geçmezse başlatılmaz. Asıl karşılaştırma 10 katta yapılır.

Kullanım:
    python analyze_pretrained_trial.py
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
OUT_DIR = BASE_DIR / "on_egitimli_denemeleri_server"
FOLD = 10
MIN_GAIN, N_BOOT = 3.0, 10000

INK, MUTED, GRID = "#1f2328", "#59636e", "#d9dee3"
# Sabit sıra (doğrulayıcıdan geçti, --pairs all): telefon, aday 1, aday 2
COLORS = {"telefon_cpu": "#257de0", "yamnet_donuk": "#f47230", "cnn14_ince_ayar": "#00b894"}
LABELS = {"telefon_cpu": "Telefon modeli (referans)", "yamnet_donuk": "YAMNet (donuk) + başlık",
          "cnn14_ince_ayar": "CNN14 (ince ayar)"}
SHORT = {"telefon_cpu": "Telefon", "yamnet_donuk": "YAMNet", "cnn14_ince_ayar": "CNN14"}
CANDS = ["yamnet_donuk", "cnn14_ince_ayar"]
PHONE_PARAMS = 286090
YAMNET_BACKBONE_PARAMS = 3751369


def load_run(d: Path):
    j = json.loads((d / f"fold{FOLD}_valonly.json").read_text(encoding="utf-8"))
    with np.load(d / f"fold{FOLD}_val_epochs.npz") as z:
        arr = {k: z[k] for k in z.files}
    m = None
    if (d / "model.json").exists():
        m = json.loads((d / "model.json").read_text(encoding="utf-8"))
        m = m[-1] if isinstance(m, list) else m
    return {"json": j, "npz": arr, "model": m, "dir": d}


def accuracies(run):
    """Saklanan olasılıklardan epoch başına pencere ve kayıt (oylama) doğruluğu; koşunun yazdıklarıyla denetlenir."""
    z, j = run["npz"], run["json"]
    y_w, clip, y_c = z["val_window_label"], z["val_window_clip"], z["val_clip_label"]
    P = z["val_window_probs_epochs"]
    assert len(P) == j["epochs_trained"], (len(P), j["epochs_trained"])
    assert np.all(np.isfinite(P)) and np.abs(P.sum(-1) - 1).max() < 1e-3, "olasılıklar geçersiz"
    win = np.array([(P[e].argmax(1) == y_w).mean() for e in range(len(P))])
    clp = np.array([(vote(P[e], clip, len(y_c)).argmax(1) == y_c).mean() for e in range(len(P))])
    dw = np.abs(win - np.array(j["val_window_accuracy_per_epoch"])).max()
    dc = np.abs(clp - np.array(j["val_clip_voting_accuracy_per_epoch"])).max()
    assert dw < 1e-4 and dc < 1e-4, f"saklanan olasılıklar JSON ile uyuşmuyor ({dw:.1e}, {dc:.1e})"
    return win, clp


def main():
    ap = argparse.ArgumentParser(description="Ön eğitimli sunucu modeli adaylarını doğrulama verisiyle karşılaştır")
    ap.add_argument("--no-fig", action="store_true")
    args = ap.parse_args()

    ref = load_run(REF_DIR)
    zr = ref["npz"]
    runs = {}
    for n in CANDS:
        d = OUT_DIR / n
        if not (d / f"fold{FOLD}_valonly.json").exists():
            print(f"[atlandı] {n}: çıktı yok")
            continue
        r = load_run(d)
        if not all(np.array_equal(r["npz"][k], zr[k]) for k in
                   ("val_window_label", "val_window_fsid", "val_window_clip", "val_clip_label", "val_clip_name")):
            raise SystemExit(f"{n}: doğrulama kümesi referansla aynı değil")
        if "test" not in r["json"]["mode"] or "yüklenmedi" not in r["json"]["mode"]:
            raise SystemExit(f"{n}: yalnız-doğrulama kipinde koşulmamış")
        if r["json"].get("smoke"):
            raise SystemExit(f"{n}: duman denemesi çıktısı")
        if r["json"]["seed"] != ref["json"]["seed"]:
            raise SystemExit(f"{n}: tohum referanstan farklı")
        stray = [p.name for p in d.glob("fold*.json") if "valonly" not in p.name and "val_check" not in p.name]
        if stray:
            raise SystemExit(f"{n}: çıktı klasöründe test sonucu dosyası var: {stray}")
        runs[n] = r
    if not runs:
        raise SystemExit("Karşılaştırılacak koşu yok.")
    print(f"doğrulama kümesi {len(runs)} aday koşusunda referansla aynı: {len(zr['val_window_label'])} pencere, "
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
        d = 100 * (na[picks].sum(1) - nb[picks].sum(1)) / nn[picks].sum(1)
        return [float(x) for x in np.percentile(d, [2.5, 97.5])]

    allruns = {"telefon_cpu": ref, **runs}
    stat = {}
    for n, r in allruns.items():
        win, clp = accuracies(r)
        z, j = r["npz"], r["json"]
        p = z["val_window_probs_epochs"][-1]
        if n == "telefon_cpu":
            params, trainable = PHONE_PARAMS, PHONE_PARAMS
        elif n == "yamnet_donuk":
            trainable = int(r["model"]["head_params"])
            params = YAMNET_BACKBONE_PARAMS + trainable
        else:
            params, trainable = int(r["model"]["params"]), int(r["model"]["trainable_params"])
        stat[n] = {
            "win": win, "clip": clp, "pred_w": p.argmax(1), "w_ok": p.argmax(1) == z["val_window_label"],
            "c_ok": vote(p, z["val_window_clip"], len(z["val_clip_label"])).argmax(1) == z["val_clip_label"],
            "params": params, "trainable": trainable, "epochs": j["epochs_trained"], "schedule": j["schedule"],
            "train_acc_last": j["history"]["accuracy"][-1], "train_loss_last": j["history"]["loss"][-1],
            "val_loss_last": j["history"]["val_loss"][-1],
            "epoch_sec_median": float(np.median(j["epoch_seconds"])), "train_min": j["train_seconds"] / 60,
        }

    b = stat["telefon_cpu"]
    rows, verdict = [], {}
    for n in ["telefon_cpu"] + [c for c in CANDS if c in stat]:
        s = stat[n]
        k5 = min(5, s["epochs"])
        row = {"kosu": n, "parametre": s["params"], "egitilen_parametre": s["trainable"], "epoch": s["epochs"],
               "pencere": 100 * s["win"][-1], "kayit": 100 * s["clip"][-1],
               "dogru_kayit": int(s["c_ok"].sum()), "kayit_n": int(len(s["c_ok"])),
               "kayit_en_iyi_epoch": int(s["clip"].argmax() + 1), "kayit_en_yuksek": 100 * s["clip"].max(),
               "pencere_son5": 100 * s["win"][-k5:].mean(), "kayit_son5": 100 * s["clip"][-k5:].mean(),
               "egitim_dogr": 100 * s["train_acc_last"], "egitim_kayip": s["train_loss_last"],
               "dogr_kayip": s["val_loss_last"], "epoch_sn": s["epoch_sec_median"], "egitim_dk": s["train_min"]}
        if n != "telefon_cpu":
            row["kayit_fark"] = 100 * (s["clip"][-1] - b["clip"][-1])
            row["kayit_fark_ci"] = boot_diff(s["c_ok"], b["c_ok"], c_by_g)
            row["pencere_fark"] = 100 * (s["win"][-1] - b["win"][-1])
            row["pencere_fark_ci"] = boot_diff(s["w_ok"], b["w_ok"], w_by_g)
            row["telefonla_ayni_karar_pencere"] = 100 * float((s["pred_w"] == b["pred_w"]).mean())
            verdict[n] = {"fark": row["kayit_fark"], "ci": row["kayit_fark_ci"], "esik": MIN_GAIN,
                          "gecti": bool(row["kayit_fark"] >= MIN_GAIN),
                          "aralik_sifiri_disliyor": bool(row["kayit_fark_ci"][0] > 0 or row["kayit_fark_ci"][1] < 0)}
        rows.append(row)

    print("\n=== Son epoch, doğrulama kümesi (%); fark = aday - telefon, [%95 kaynak bazında bootstrap] ===")
    for r in rows:
        print(f"{LABELS[r['kosu']]:28s} {r['parametre']:>11,d} parametre (eğitilen {r['egitilen_parametre']:,d}) | "
              f"{r['epoch']} epoch | pencere {r['pencere']:.2f} | kayıt {r['kayit']:.2f} ({r['dogru_kayit']}/{r['kayit_n']}) "
              f"| eğitim doğr. {r['egitim_dogr']:.1f} | epoch {r['epoch_sn']:.0f} sn, toplam {r['egitim_dk']:.1f} dk")
        if "kayit_fark" in r:
            lo, hi = r["kayit_fark_ci"]
            wlo, whi = r["pencere_fark_ci"]
            print(f"      telefonla fark: kayıt {r['kayit_fark']:+.2f} [{lo:+.2f}, {hi:+.2f}] | pencere "
                  f"{r['pencere_fark']:+.2f} [{wlo:+.2f}, {whi:+.2f}] | telefonla aynı karar (pencere): "
                  f"%{r['telefonla_ayni_karar_pencere']:.1f}")
        print(f"      kayıt eğrisi: en yüksek {r['kayit_en_yuksek']:.2f} (epoch {r['kayit_en_iyi_epoch']}), son "
              f"{min(5, r['epoch'])} epoch ort. {r['kayit_son5']:.2f} (yalnızca bilgi; kural son epoch'a bakar)")

    pair = None
    cands = [c for c in CANDS if c in stat]
    if len(cands) == 2:
        a, c = stat[cands[1]], stat[cands[0]]
        pair = {"fark": 100 * (a["clip"][-1] - c["clip"][-1]), "ci": boot_diff(a["c_ok"], c["c_ok"], c_by_g),
                "pencere_fark": 100 * (a["win"][-1] - c["win"][-1]), "pencere_ci": boot_diff(a["w_ok"], c["w_ok"], w_by_g)}
        print(f"\n=== Adaylar arası (CNN14 - YAMNet, son epoch) ===\n  kayıt {pair['fark']:+.2f} "
              f"[{pair['ci'][0]:+.2f}, {pair['ci'][1]:+.2f}] | pencere {pair['pencere_fark']:+.2f} "
              f"[{pair['pencere_ci'][0]:+.2f}, {pair['pencere_ci'][1]:+.2f}]")

    print(f"\n=== Kural: kayıt bazında fark >= {MIN_GAIN:.1f} puan (telefon {100 * b['clip'][-1]:.4f}; eşik "
          f"{100 * b['clip'][-1] + MIN_GAIN:.4f}); %95 aralık yalnızca bilgi ===")
    for n in cands:
        v = verdict[n]
        print(f"  {LABELS[n]:26s} {v['fark']:+.2f} [{v['ci'][0]:+.2f}, {v['ci'][1]:+.2f}] -> "
              f"{'10 KATA GEÇER' if v['gecti'] else 'geçmedi'}"
              f" (aralık sıfırı {'dışlıyor' if v['aralik_sifiri_disliyor'] else 'içeriyor'})")
    passed = [n for n in cands if verdict[n]["gecti"]]
    print(f"  elemeyi geçenler: {passed if passed else 'yok -> kurala göre 10 katlı koşu başlatılmaz'}")

    # sınıf bazında (kayıt, son epoch)
    cn = [str(c) for c in zr["class_names"]]
    y_c = zr["val_clip_label"]
    pc = pd.DataFrame([{"sinif": name, "kayit_n": int((y_c == c).sum()),
                        **{n: round(100 * stat[n]["c_ok"][y_c == c].mean(), 1) for n in stat}}
                       for c, name in enumerate(cn)])
    print("\n=== Sınıf bazında doğrulama duyarlılığı, kayıt (oylama), son epoch (%) ===")
    print(pc.to_string(index=False))

    # ------------------------------------------------------------------ dosyalar
    pc.to_csv(OUT_DIR / "sinif_bazinda.csv", index=False)
    ep = pd.concat([pd.DataFrame({"kosu": n, "epoch": np.arange(1, s["epochs"] + 1),
                                  "pencere": np.round(100 * s["win"], 3), "kayit": np.round(100 * s["clip"], 3),
                                  "egitim_dogr": np.round(100 * np.array(allruns[n]["json"]["history"]["accuracy"]), 3),
                                  "egitim_kayip": allruns[n]["json"]["history"]["loss"],
                                  "dogr_kayip": allruns[n]["json"]["history"]["val_loss"]})
                    for n, s in stat.items()], ignore_index=True)
    ep.to_csv(OUT_DIR / "dogrulama_egrileri.csv", index=False)

    timing = None
    tp = OUT_DIR / "cikarim_suresi.json"
    if tp.exists():
        timing = json.loads(tp.read_text(encoding="utf-8"))

    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, np.integer)):
            return float(o)
        return o

    summary = {
        "kural": {"en_az_puan": MIN_GAIN, "metrik": "kayıt bazında (oylama), son epoch", "referans": "telefon (CPU denemesi)",
                  "aralik": f"kaynak kayıt (fsID) bazında eşleştirilmiş bootstrap, {N_BOOT} tekrar, tohum 0; geçme şartı değil"},
        "dogrulama_kumesi": {"pencere": int(len(zr["val_window_label"])), "kayit": int(len(y_c)), "kaynak": int(len(groups))},
        "satirlar": rows, "karar": verdict, "adaylar_arasi_cnn14_eksi_yamnet": pair, "elemeyi_gecenler": passed,
    }
    (OUT_DIR / "karsilastirma.json").write_text(json.dumps(clean(summary), indent=2, ensure_ascii=False), encoding="utf-8")

    def tcell(model, threads):
        if not timing:
            return "-"
        for t in timing.get("olcumler", []):
            if t["model"] == model and t["threads"] == threads:
                return f"{t['median_ms']:.1f} ({t['p95_ms']:.1f})"
        return "-"

    tkey = {"telefon_cpu": "telefon_tflite", "yamnet_donuk": "yamnet_donuk", "cnn14_ince_ayar": "cnn14_ince_ayar"}
    md = ["# Ön eğitimli sunucu modeli adayları (seçenek B): doğrulama karşılaştırması", "",
          f"Yalnızca doğrulama verisi (Fold 10 ayrımının eğitim katlarından, kaynak kayıt bazlı): "
          f"{len(zr['val_window_label'])} pencere, {len(y_c)} kayıt, {len(groups)} kaynak kayıt. Hiçbir test katı yüklenmedi.",
          "Tek ayrım, aday başına tek koşu, son epoch'un ağırlıkları, tohum 52. Tarifler ON_KAYIT.md içinde.", "",
          "| Model | Parametre | Epoch | Pencere | Kayıt (oylama) | Kayıtta fark (telefon) | %95 aralık | Eğitim doğr. | Eğitim (dk) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        d = f"{r['kayit_fark']:+.2f}" if "kayit_fark" in r else "-"
        ci = f"[{r['kayit_fark_ci'][0]:+.2f}, {r['kayit_fark_ci'][1]:+.2f}]" if "kayit_fark_ci" in r else "-"
        par = f"{r['parametre']:,}".replace(",", " ")
        md.append(f"| {LABELS[r['kosu']]} | {par} | {r['epoch']} | {r['pencere']:.2f} | {r['kayit']:.2f} | {d} | {ci} | "
                  f"{r['egitim_dogr']:.1f} | {r['egitim_dk']:.1f} |")
    md += ["", f"Kural (sonuçlardan önce sabitlendi): kayıt bazında fark en az {MIN_GAIN:.1f} puan olan aday 10 kata geçer; "
               f"%95 aralık yalnızca bilgi.",
           f"Elemeyi geçenler: {', '.join(LABELS[n] for n in passed) if passed else 'yok'}", ""]
    if timing:
        md += ["## Sunucu işlemcisinde pencere başına çıkarım süresi (ms; medyan, parantez içinde %95)", "",
               f"{timing.get('islemci', '')}; batch 1, {timing.get('n', '')} pencere. Kapsam: {timing.get('kapsam', '')}", "",
               "| Model | 1 iş parçacığı | 4 iş parçacığı |", "|---|---|---|"]
        md += [f"| {LABELS[n]} | {tcell(tkey[n], 1)} | {tcell(tkey[n], 4)} |" for n in ["telefon_cpu"] + cands]
        md.append("")
    (OUT_DIR / "karsilastirma.md").write_text("\n".join(md), encoding="utf-8")

    if args.no_fig:
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": MUTED, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False})
    order = ["telefon_cpu"] + cands
    fig, axes = plt.subplots(2, 1, figsize=(7.8, 7.0), sharex=True)
    lo = min(100 * stat[n][k].min() for n in order for k in ("win", "clip"))
    hi = max(100 * stat[n][k].max() for n in order for k in ("win", "clip"))
    y0, y1 = 5 * np.floor(lo / 5) - 1, 5 * np.ceil(hi / 5) + 1
    gap = (y1 - y0) / 22                       # 8 pt yazının bu eksen ölçeğindeki yüksekliğinden biraz fazla
    for ax, key, title in ((axes[0], "win", "Pencere bazında"), (axes[1], "clip", "Kayıt bazında (pencere oylaması)")):
        ends = []
        for n in order:
            s = stat[n]
            epx = np.arange(1, s["epochs"] + 1)
            style = dict(lw=1.4, ls=(0, (4, 2))) if n == "telefon_cpu" else dict(lw=2, marker="o", ms=3)
            ax.plot(epx, 100 * s[key], color=COLORS[n], label=f"{LABELS[n]} ({s['epochs']} epoch)", **style)
            ax.plot([s["epochs"]], [100 * s[key][-1]], marker="o", ms=6, color=COLORS[n], mec="white", mew=1.2, zorder=5)
            ends.append((100 * s[key][-1], n, s["epochs"]))
        # son epoch değerleri sağ kenarda; çakışmasın diye dikeyde en az `gap` aralıkla dizilir, kılavuz çizgiyle bağlanır
        ends.sort()
        ypos = [v for v, _, _ in ends]
        for _ in range(200):
            moved = False
            for i in range(1, len(ypos)):
                g = ypos[i] - ypos[i - 1]
                if g < gap - 1e-9:
                    ypos[i - 1] -= (gap - g) / 2
                    ypos[i] += (gap - g) / 2
                    moved = True
            if not moved:
                break
        for (v, n, e), y in zip(ends, ypos):
            ax.plot([e + 0.35, 30.95], [v, y], color=MUTED, lw=0.6, clip_on=False)
            ax.text(31.1, y, f"{v:.1f}  {SHORT[n]}", fontsize=8, color=INK, va="center")
        if key == "clip":
            thr = 100 * b["clip"][-1] + MIN_GAIN
            # eşik çizgisi yalnızca çizim alanında (sağdaki uç etiketlerinin üstünden geçmesin); yazısı,
            # eğrilerin boş bıraktığı alt bölgede, ince bir kılavuzla çizgiye bağlı
            ax.plot([0.5, 30.3], [thr, thr], color=MUTED, lw=0.8, ls=(0, (1, 2)), zorder=1)
            ax.annotate(f"eleme eşiği: telefon + {MIN_GAIN:.0f} puan = {thr:.1f}", xy=(22, thr), xytext=(17.5, y0 + 6 * gap),
                        fontsize=8, color=MUTED, va="center", ha="left",
                        arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6, shrinkA=2, shrinkB=1))
        ax.set_ylabel("Doğrulama doğruluğu (%)")
        ax.set_title(title, loc="left", fontsize=10, color=INK)
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_ylim(y0, y1)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.07, 1.0), frameon=False, fontsize=8, ncol=len(labels),
               columnspacing=1.2, handlelength=2.2)
    axes[1].set_xlabel("Epoch (adayların eğitim uzunlukları farklı: işaretli son nokta kuralın baktığı değer)")
    axes[1].set_xlim(0.5, 36.5)
    axes[1].set_xticks([1, 5, 10, 15, 20, 25, 30])
    fig.align_ylabels(axes)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    for ext in ("png", "pdf"):
        fig.savefig(OUT_DIR / f"fig_dogrulama_egrileri.{ext}", dpi=200)
    print(f"\nYazıldı: {OUT_DIR.name}/karsilastirma.md, karsilastirma.json, dogrulama_egrileri.csv, sinif_bazinda.csv, "
          f"fig_dogrulama_egrileri.png/pdf")


if __name__ == "__main__":
    sys.exit(main())
