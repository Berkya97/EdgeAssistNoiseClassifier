# -*- coding: utf-8 -*-
"""
Tarif denemesinin incelenmesi - YALNIZCA DOĞRULAMA VERİSİ
=========================================================
train_10fold_v2.py --val-only ile koşulan bir tarif denemesini, erken durdurmalı referans
koşuyla (results_10fold_v2_erken_durdurma/) doğrulama verisi üzerinden karşılaştırır. Hiçbir test katı
okunmaz: referans olasılık dosyasından yalnızca `val_*` dizileri, referans JSON'dan yalnızca
`history` ve doğrulama alanları kullanılır.

Yaptıkları:
  1. Doğrulama ayrımını önbellekten bağımsız olarak yeniden kurar ve iki koşudakiyle
     birebir aynı olduğunu denetler.
  2. Doğrulama kümesinin yapısını çıkarır (kaynak kayıt sayısı, en büyük kaynakların payı,
     sınıf başına kaynak/kayıt/pencere).
  3. Deneme bittiyse: epoch başına doğrulama doğruluğunu (pencere ve kayıt bazında) referans
     koşunun eğrisiyle yan yana koyar, son epoch'u referansın seçilen epoch'uyla karşılaştırır
     (kaynak kayıt bazında eşleştirilmiş bootstrap) ve şekli çizer.

Kullanım:
    python analyze_recipe_trial.py --trial tarif_denemeleri_v2/sabit30_kosinus
    python analyze_recipe_trial.py --trial ... --structure-only     # deneme bitmeden
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
INK, MUTED, GRID = "#1f2328", "#59636e", "#d9dee3"
C_REF, C_NEW = "#257de0", "#f47230"          # sabit sıra: 1 = referans koşu, 2 = deneme


def lr_end_of_epoch(n_epochs, steps_per_epoch_fit, sched_steps, max_epochs, warmup_epochs, peak, alpha):
    """train.WarmupCosineDecay + CosineDecay'in epoch sonlarındaki değeri."""
    out = []
    warm, decay = sched_steps * warmup_epochs, sched_steps * (max_epochs - warmup_epochs)
    for e in range(1, n_epochs + 1):
        step = steps_per_epoch_fit * e
        if step < warm:
            out.append(peak * step / max(warm, 1))
        else:
            frac = min(step - warm, decay) / decay
            out.append(peak * ((1 - alpha) * 0.5 * (1 + np.cos(np.pi * frac)) + alpha))
    return out


def rebuild_split(test_fold):
    """Doğrulama ayrımını eğitim betiğinin kullandığı işlevle, önbellekten yeniden kurar."""
    from train_10fold_v2 import group_val_split, CACHE_DIR, SEED_BASE, ALL_FOLDS
    from train import VALIDATION_SPLIT
    fsid, y, clip, names, fold_of_clip, off = [], [], [], [], [], 0
    for f in [k for k in ALL_FOLDS if k != test_fold]:
        with np.load(CACHE_DIR / f"fold{f}.npz") as z:           # yalnızca küçük diziler okunur
            ci, yc, fs, nm = z["clip_idx"], z["y_clip"], z["fsid"], z["names"]
        fsid.append(fs[ci]); y.append(yc[ci]); clip.append(off + ci)
        names.append(nm); fold_of_clip.append(np.full(len(yc), f)); off += len(yc)
    fsid, y, clip = np.concatenate(fsid), np.concatenate(y), np.concatenate(clip)
    names, fold_of_clip = np.concatenate(names), np.concatenate(fold_of_clip)
    rng = np.random.default_rng(SEED_BASE + test_fold)
    mask, val_fsids = group_val_split(fsid, y, int(y.max()) + 1, rng, VALIDATION_SPLIT)
    return {"fsid": fsid, "y": y, "clip": clip, "mask": mask, "val_fsids": val_fsids,
            "names": names, "fold_of_clip": fold_of_clip}


def structure(sp, class_names, out_dir):
    m = sp["mask"]
    v = pd.DataFrame({"fsid": sp["fsid"][m], "cls": sp["y"][m], "klip": sp["clip"][m]})
    t = pd.DataFrame({"fsid": sp["fsid"][~m], "cls": sp["y"][~m], "klip": sp["clip"][~m]})
    n_win = len(v)
    src = (v.groupby("fsid").agg(sinif=("cls", lambda s: class_names[int(s.mode().iloc[0])]),
                                 kayit=("klip", "nunique"), pencere=("klip", "size"))
           .sort_values("pencere", ascending=False).reset_index())
    src["pay_yuzde"] = (100 * src.pencere / n_win).round(2)
    src["kumulatif_yuzde"] = src.pay_yuzde.cumsum().round(2)
    src.to_csv(out_dir / "dogrulama_kaynaklari.csv", index=False)

    rows = []
    for c, name in enumerate(class_names):
        vc, tc = v[v.cls == c], t[t.cls == c]
        by_src = vc.groupby("fsid").size()
        rows.append({"sinif": name, "dogr_kaynak": vc.fsid.nunique(), "dogr_kayit": vc.klip.nunique(),
                     "dogr_pencere": len(vc), "en_buyuk_kaynak_payi_yuzde": round(100 * by_src.max() / len(vc), 1),
                     "egitim_kaynak": tc.fsid.nunique(), "egitim_kayit": tc.klip.nunique(),
                     "egitim_pencere": len(tc), "dogr_pencere_orani_yuzde": round(100 * len(vc) / (len(vc) + len(tc)), 1)})
    per_class = pd.DataFrame(rows)
    per_class.to_csv(out_dir / "dogrulama_yapisi.csv", index=False)

    share = src.pencere.values / n_win
    print("=== Doğrulama kümesinin yapısı ===")
    print(f"kaynak kayıt (fsID): {v.fsid.nunique()} | kayıt (dilim): {v.klip.nunique()} | pencere: {n_win} "
          f"(tüm eğitim katı pencerelerinin %{100 * m.mean():.1f}'i)")
    print(f"eğitimde kalan: {t.fsid.nunique()} kaynak kayıt, {t.klip.nunique()} kayıt, {len(t)} pencere")
    print(f"kaynak başına pencere: medyan {int(np.median(src.pencere))}, en çok {int(src.pencere.max())}, "
          f"en az {int(src.pencere.min())}")
    print(f"en büyük 5 kaynağın payı: %{100 * share[:5].sum():.1f} | en büyük 10: %{100 * share[:10].sum():.1f} | "
          f"en büyük 20: %{100 * share[:20].sum():.1f} | etkin kaynak sayısı (1/Σpay²): {1 / (share ** 2).sum():.0f}")
    print("\nEn büyük 5 kaynak:")
    print(src.head(5).to_string(index=False))
    print("\nSınıf bazında:")
    print(per_class.to_string(index=False))
    return src, per_class


def rel(path):
    """Proje köküne göre yol (çıktılarda kullanıcı klasörü görünmesin)."""
    try:
        return Path(path).resolve().relative_to(BASE_DIR).as_posix()
    except ValueError:
        return str(path)


def vote_acc(p, clip_dense, y_clip):
    s = np.zeros((len(y_clip), p.shape[1]))
    np.add.at(s, clip_dense, p)
    return (s.argmax(1) == y_clip)


def main():
    ap = argparse.ArgumentParser(description="Tarif denemesini referans koşuyla doğrulama verisi üzerinden karşılaştır")
    ap.add_argument("--trial", type=Path, required=True, help="deneme klasörü (train_10fold_v2.py --val-only çıktısı)")
    ap.add_argument("--ref", type=Path, default=BASE_DIR / "results_10fold_v2_erken_durdurma",
                    help="referans koşunun klasörü (erken durdurmalı 16:37 koşusu)")
    ap.add_argument("--fold", type=int, default=10, help="dışarıda tutulan kat (yalnızca dosya adları ve ayrım için)")
    ap.add_argument("--structure-only", action="store_true", help="yalnızca doğrulama kümesinin yapısı")
    ap.add_argument("--boot", type=int, default=5000)
    args = ap.parse_args()
    out = args.trial
    out.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(BASE_DIR / "UrbanSound8K" / "metadata" / "UrbanSound8K.csv")
    class_names = df.sort_values("classID")["class"].drop_duplicates().tolist()

    sp = rebuild_split(args.fold)
    m = sp["mask"]
    v_fsid, v_y = sp["fsid"][m], sp["y"][m]
    v_clips, v_first, v_dense = np.unique(sp["clip"][m], return_index=True, return_inverse=True)
    y_clip = v_y[v_first]

    with np.load(args.ref / f"fold{args.fold}_probs.npz") as z:        # yalnızca val_* dizileri
        ref_probs = z["val_window_probs"]
        same_ref = np.array_equal(z["val_window_fsid"], v_fsid) and np.array_equal(z["val_window_label"], v_y)
    print(f"yeniden kurulan ayrım referans koşudakiyle aynı: {same_ref}")
    if not same_ref:
        raise SystemExit("Ayrım referans koşuyla uyuşmuyor.")

    src, per_class = structure(sp, class_names, out)
    if args.structure_only:
        return

    # ------------------------------------------------------------------ eğriler
    ref = json.loads((args.ref / f"fold{args.fold}.json").read_text(encoding="utf-8"))
    tri = json.loads((out / f"fold{args.fold}_valonly.json").read_text(encoding="utf-8"))
    with np.load(out / f"fold{args.fold}_val_epochs.npz") as z:
        tri_probs = z["val_window_probs_epochs"]
        same_tri = (np.array_equal(z["val_window_fsid"], v_fsid) and np.array_equal(z["val_window_label"], v_y)
                    and np.array_equal(z["val_window_clip"], v_dense))
    print(f"\nyeniden kurulan ayrım denemedekiyle aynı: {same_tri}")
    if not same_tri:
        raise SystemExit("Ayrım denemeyle uyuşmuyor.")

    hr, ht = ref["history"], tri["history"]
    n_ref, n_tri = len(hr["loss"]), len(ht["loss"])
    spe_fit = int(np.ceil(tri["train_samples"] / tri["schedule"]["batch_size"]))
    sched_steps = tri["schedule"]["schedule_steps_per_epoch"]
    lr_ref = lr_end_of_epoch(n_ref, spe_fit, sched_steps, ref["max_epochs"], 5, 1e-3, 1e-6)
    lr_tri = tri["lr_end_of_epoch"]
    lr_chk = lr_end_of_epoch(n_tri, spe_fit, sched_steps, tri["schedule"]["max_epochs"],
                             tri["schedule"]["warmup_epochs"], tri["schedule"]["peak_lr"], tri["schedule"]["cosine_alpha"])
    print(f"kaydedilen LR ile formül arasındaki en büyük fark: {np.abs(np.array(lr_tri) - np.array(lr_chk)).max():.2e}")

    win_tri = np.array([(tri_probs[e].argmax(1) == v_y).mean() for e in range(n_tri)])
    clip_tri = np.array([vote_acc(tri_probs[e], v_dense, y_clip).mean() for e in range(n_tri)])
    print("geri çağrının yazdığı değerlerle fark (pencere / kayıt): "
          f"{np.abs(win_tri - np.array(tri['val_window_accuracy_per_epoch'])).max():.1e} / "
          f"{np.abs(clip_tri - np.array(tri['val_clip_voting_accuracy_per_epoch'])).max():.1e}; "
          f"Keras val_accuracy ile fark: {np.abs(win_tri - np.array(ht['val_accuracy'])).max():.1e}")
    warm_same = all(hr[k][:5] == ht[k][:5] for k in ("loss", "accuracy", "val_loss", "val_accuracy"))
    print(f"ısınma dönemi (ilk 5 epoch, iki koşuda aynı LR) birebir aynı: {warm_same}")

    best = ref.get("selected_epoch") or ref["best_epoch"]
    ref_win_ok = (ref_probs.argmax(1) == v_y)
    ref_clip_ok = vote_acc(ref_probs, v_dense, y_clip)
    print(f"referans, epoch {best} (saklanan olasılıklar): pencere {100 * ref_win_ok.mean():.2f}% "
          f"(history: {100 * hr['val_accuracy'][best - 1]:.2f}%) | kayıt (oylama) {100 * ref_clip_ok.mean():.2f}%")

    n = max(n_ref, n_tri)
    pad = lambda a, k: list(a) + [np.nan] * (k - len(a))           # noqa: E731
    tab = pd.DataFrame({
        "epoch": np.arange(1, n + 1),
        "ref_lr": pad(lr_ref, n), "ref_egitim_dogr": pad(hr["accuracy"], n), "ref_dogr_kayip": pad(hr["val_loss"], n),
        "ref_dogr_pencere": pad(hr["val_accuracy"], n),
        "deneme_lr": pad(lr_tri, n), "deneme_egitim_dogr": pad(ht["accuracy"], n), "deneme_dogr_kayip": pad(ht["val_loss"], n),
        "deneme_dogr_pencere": pad(win_tri, n), "deneme_dogr_kayit_oylama": pad(clip_tri, n),
    })
    tab.to_csv(out / "dogrulama_egrileri.csv", index=False, float_format="%.6g")
    print("\n=== Epoch başına doğrulama (%, LR ×1e-3) ===")
    print("epoch | referans: LR  eğitim  dğr.pencere | deneme: LR  eğitim  dğr.pencere  dğr.kayıt(oylama)")
    for i in range(n):
        r = (f"{lr_ref[i] * 1e3:5.3f}  {100 * hr['accuracy'][i]:5.1f}   {100 * hr['val_accuracy'][i]:5.1f}"
             + (" *" if i + 1 == best else "  ")) if i < n_ref else " " * 24
        t = (f"{lr_tri[i] * 1e3:5.3f}  {100 * ht['accuracy'][i]:5.1f}   {100 * win_tri[i]:5.1f}        "
             f"{100 * clip_tri[i]:5.1f}") if i < n_tri else ""
        print(f"{i + 1:4d}  |  {r}  |  {t}")
    print(f"(* = referans koşuda erken durdurmanın seçtiği epoch: {best})")

    def seg(a, lo, hi):
        a = np.asarray(a[lo - 1:hi]) * 100
        d = np.abs(np.diff(a))
        return (f"ort {a.mean():5.1f}  en az {a.min():5.1f}  en çok {a.max():5.1f}  std {a.std(ddof=1):4.1f}  "
                f"ort. epoch-arası sıçrama {d.mean():4.1f}  en büyük {d.max():4.1f}")

    print("\n=== Sıçramalar (doğrulama doğruluğu, puan) ===")
    print(f"referans pencere,  epoch 6-{n_ref}: {seg(hr['val_accuracy'], 6, n_ref)}")
    for lo, hi in ((6, 15), (16, 25), (26, n_tri)):
        print(f"deneme   pencere,  epoch {lo}-{hi}: {seg(win_tri, lo, hi)}")
    for lo, hi in ((6, 15), (16, 25), (26, n_tri)):
        print(f"deneme   kayıt,    epoch {lo}-{hi}: {seg(clip_tri, lo, hi)}")

    # ------------------------------------------------ son epoch - referansın seçilen epoch'u
    last = tri_probs[-1]
    tri_win_ok, tri_clip_ok = (last.argmax(1) == v_y), vote_acc(last, v_dense, y_clip)
    groups = np.unique(v_fsid)
    w_by_g = [np.flatnonzero(v_fsid == g) for g in groups]
    clip_fsid = v_fsid[v_first]
    c_by_g = [np.flatnonzero(clip_fsid == g) for g in groups]
    rng = np.random.default_rng(0)
    picks = rng.integers(0, len(groups), size=(args.boot, len(groups)))

    def boot(a_ok, b_ok, by_g):
        a, b = [], []
        for row in picks:
            idx = np.concatenate([by_g[i] for i in row])
            a.append(a_ok[idx].mean()); b.append(b_ok[idx].mean())
        a, b = np.array(a) * 100, np.array(b) * 100
        q = lambda x: np.percentile(x, [2.5, 97.5])               # noqa: E731
        return q(a), q(b), q(a - b)

    print(f"\n=== Deneme son epoch ({n_tri}) - referans epoch {best} (aynı {len(v_y)} pencere, {len(y_clip)} kayıt, "
          f"{len(groups)} kaynak; kaynak bazında bootstrap, {args.boot} tekrar) ===")
    res = {}
    for name, a_ok, b_ok, by_g in (("pencere", tri_win_ok, ref_win_ok, w_by_g), ("kayıt (oylama)", tri_clip_ok, ref_clip_ok, c_by_g)):
        qa, qb, qd = boot(a_ok, b_ok, by_g)
        d = 100 * (a_ok.mean() - b_ok.mean())
        res[name] = {"deneme": 100 * a_ok.mean(), "referans": 100 * b_ok.mean(), "fark": d, "fark_ci": qd.tolist()}
        print(f"{name:15s} deneme {100 * a_ok.mean():.2f} [%95: {qa[0]:.1f}, {qa[1]:.1f}] | referans {100 * b_ok.mean():.2f} "
              f"[{qb[0]:.1f}, {qb[1]:.1f}] | fark {d:+.2f} [{qd[0]:+.1f}, {qd[1]:+.1f}]")

    print("\nSınıf bazında doğrulama duyarlılığı (%): pencere ref/deneme | kayıt ref/deneme")
    rows = []
    for c, name in enumerate(class_names):
        mw, mc = (v_y == c), (y_clip == c)
        rows.append({"sinif": name, "pencere_n": int(mw.sum()), "pencere_ref": round(100 * ref_win_ok[mw].mean(), 1),
                     "pencere_deneme": round(100 * tri_win_ok[mw].mean(), 1), "kayit_n": int(mc.sum()),
                     "kayit_ref": round(100 * ref_clip_ok[mc].mean(), 1), "kayit_deneme": round(100 * tri_clip_ok[mc].mean(), 1)})
    pc = pd.DataFrame(rows)
    pc.to_csv(out / "dogrulama_sinif_bazinda.csv", index=False)
    print(pc.to_string(index=False))

    # son 5 epoch'un birbirine göre kararlılığı: pencerelerin ne kadarı karar değiştiriyor
    pred = tri_probs.argmax(2)
    flips = [(pred[e] != pred[e - 1]).mean() * 100 for e in range(1, n_tri)]
    print("\nArdışık epoch'lar arasında kararı değişen doğrulama penceresi oranı (%):")
    print("  " + "  ".join(f"{e + 1}:{f:.0f}" for e, f in enumerate(flips, start=1)))

    (out / "karsilastirma_ozet.json").write_text(json.dumps({
        "referans": {"klasor": rel(args.ref), "epoch": best, "epochs_trained": n_ref},
        "deneme": {"klasor": rel(out), "epochs": n_tri, "schedule": tri["schedule"]},
        "ayni_dogrulama_ayrimi": True, "isinma_donemi_birebir_ayni": bool(warm_same),
        "son_epoch_karsilastirma": res,
        "deneme_son5_pencere": [round(float(x), 5) for x in win_tri[-5:]],
        "deneme_son5_kayit": [round(float(x), 5) for x in clip_tri[-5:]],
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------------ şekil
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": MUTED, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(3, 1, figsize=(7.2, 7.4), sharex=True, gridspec_kw={"height_ratios": [3, 3, 1.3]})
    ep_r, ep_t = np.arange(1, n_ref + 1), np.arange(1, n_tri + 1)
    lab_r = f"16:37 koşusu (erken durdurma, {ref['max_epochs']} epoch'luk takvim)"
    lab_t = f"Deneme (sabit {n_tri} epoch, LR sıfıra iner)"

    ax = axes[0]
    ax.plot(ep_r, 100 * np.array(hr["val_accuracy"]), color=C_REF, lw=2, marker="o", ms=3.5, label=lab_r)
    ax.plot(ep_t, 100 * win_tri, color=C_NEW, lw=2, marker="o", ms=3.5, label=lab_t)
    ax.plot([best], [100 * hr["val_accuracy"][best - 1]], marker="o", ms=9, mfc="none", mec=INK, mew=1.2, ls="none")
    ax.annotate(f"seçilen epoch {best}: {100 * hr['val_accuracy'][best - 1]:.1f}", (best, 100 * hr["val_accuracy"][best - 1]),
                xytext=(6, 9), textcoords="offset points", fontsize=8, color=INK)
    ax.annotate(f"{100 * win_tri[-1]:.1f}", (n_tri, 100 * win_tri[-1]), xytext=(6, -3), textcoords="offset points",
                fontsize=8, color=INK)
    ax.set_ylabel("Doğrulama doğruluğu (%)")
    ax.set_title("Pencere bazında", loc="left", fontsize=10, color=INK)
    ax.legend(loc="lower right", frameon=False, fontsize=8)

    ax = axes[1]
    ax.plot(ep_t, 100 * clip_tri, color=C_NEW, lw=2, marker="o", ms=3.5, label=lab_t)
    ax.plot([best], [100 * ref_clip_ok.mean()], marker="o", ms=7, color=C_REF, ls="none",
            label=f"16:37 koşusu, yalnızca seçilen epoch {best}")
    ax.annotate(f"{100 * ref_clip_ok.mean():.1f}", (best, 100 * ref_clip_ok.mean()), xytext=(7, 5),
                textcoords="offset points", fontsize=8, color=INK)
    ax.annotate(f"{100 * clip_tri[-1]:.1f}", (n_tri, 100 * clip_tri[-1]), xytext=(6, -3), textcoords="offset points",
                fontsize=8, color=INK)
    ax.set_ylabel("Doğrulama doğruluğu (%)")
    ax.set_title("Kayıt bazında (pencere oylaması)", loc="left", fontsize=10, color=INK)
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    lo = min(100 * np.min(hr["val_accuracy"]), 100 * win_tri.min(), 100 * clip_tri.min())
    hi = max(100 * np.max(hr["val_accuracy"]), 100 * win_tri.max(), 100 * clip_tri.max())
    for a in axes[:2]:
        a.set_ylim(5 * np.floor(lo / 5) - 2, 5 * np.ceil(hi / 5) + 2)
        a.grid(axis="y", color=GRID, lw=0.6)
        a.set_axisbelow(True)

    ax = axes[2]
    ax.plot(ep_r, 1e3 * np.array(lr_ref), color=C_REF, lw=2)
    ax.plot(ep_t, 1e3 * np.array(lr_tri), color=C_NEW, lw=2)
    ax.set_ylabel("Epoch sonu LR (×10⁻³)")
    ax.set_xlabel("Epoch")
    ax.set_title("Öğrenme oranı", loc="left", fontsize=10, color=INK)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.set_xlim(0.5, n + 2.2)
    ax.set_xticks([1, 5, 10, 15, 20, 25, 30] + ([n_ref] if n_ref > 30 else []))
    fig.align_ylabels(axes)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(out / f"fig_dogrulama_egrileri.{ext}", dpi=200)
    print(f"\nYazıldı: {out / 'dogrulama_egrileri.csv'}, fig_dogrulama_egrileri.png/pdf, karsilastirma_ozet.json")


if __name__ == "__main__":
    sys.exit(main())
