"""Resmi 10 katlı koşunun bağımsız denetimi (yalnızca okur). Proje kökünden çalıştırılır: python verify_10fold_v2.py

train_10fold_v2.py'deki evaluate/vote/paired_diff/pooled_per_class islevlerini KULLANMAZ;
her sayiyi kat basina olasilik dosyalarindan ve UrbanSound8K metadata'sindan yeniden hesaplar,
sonra betigin yazdigi JSON/CSV degerleriyle karsilastirir.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

R, OLD = Path("results_10fold_v2"), Path("results_10fold")
meta = pd.read_csv("UrbanSound8K/metadata/UrbanSound8K.csv")
names = meta.sort_values("classID")["class"].drop_duplicates().tolist()
problems = []


def chk(cond, msg):
    if not cond:
        problems.append(msg)


def vote_pred(p, ci, n):
    s = np.zeros((n, p.shape[1]))
    np.add.at(s, ci, p.astype(np.float64))
    return (s / np.bincount(ci, minlength=n)[:, None]).argmax(1)


rows, pool = [], {k: [] for k in ("y", "single", "vote", "single_tfl", "vote_tfl", "fold")}
for f in range(1, 11):
    z = np.load(R / f"fold{f}_probs.npz")
    j = json.loads((R / f"fold{f}.json").read_text(encoding="utf-8"))
    o = json.loads((OLD / f"fold{f}.json").read_text(encoding="utf-8"))
    m = meta[meta.fold == f]
    y, ci = z["test_clip_label"], z["test_window_clip_idx"]
    n = len(y)
    # test kumesi: tam olarak bu katin kayitlari, etiketler metadata ile ayni
    lab = dict(zip(m.slice_file_name, m.classID))
    chk(n == len(m), f"fold{f}: kayit sayisi {n} != metadata {len(m)}")
    chk(set(z["test_clip_name"]) == set(m.slice_file_name), f"fold{f}: kayit adlari metadata ile ayni degil")
    chk(all(lab[a] == b for a, b in zip(z["test_clip_name"], y)), f"fold{f}: etiketler metadata ile ayni degil")
    fs = dict(zip(m.slice_file_name, m.fsID))
    chk(all(fs[a] == b for a, b in zip(z["test_clip_name"], z["test_clip_fsid"])), f"fold{f}: fsID uyusmuyor")
    chk(len(np.unique(ci)) == n and ci.max() == n - 1, f"fold{f}: penceresi olmayan kayit var")
    for k in z.files:
        if z[k].dtype.kind == "f":
            chk(np.isfinite(z[k]).all(), f"fold{f}: {k} icinde NaN/inf")
    chk(np.allclose(z["test_window_probs"].sum(1), 1, atol=1e-3), f"fold{f}: olasiliklar 1'e toplanmiyor")
    # dogrulama kumesinin kaynak kayitlari test katinda yok (fsID bazinda) - yalnizca bilgi
    val_fs = set(np.unique(z["val_window_fsid"]).tolist())
    shared = val_fs & set(m.fsID)

    s_k = (z["test_center_probs"].argmax(1) == y)
    v_k = (vote_pred(z["test_window_probs"], ci, n) == y)
    s_t = (z["test_center_probs_tflite"].argmax(1) == y)
    v_t = (vote_pred(z["test_window_probs_tflite"], ci, n) == y)
    w_k = (z["test_window_probs"].argmax(1) == y[ci]).mean()
    for k, v in (("y", y), ("single", z["test_center_probs"].argmax(1)), ("vote", vote_pred(z["test_window_probs"], ci, n)),
                 ("single_tfl", z["test_center_probs_tflite"].argmax(1)),
                 ("vote_tfl", vote_pred(z["test_window_probs_tflite"], ci, n)), ("fold", np.full(n, f))):
        pool[k].append(v)
    # betigin yazdigi degerlerle karsilastir (4 haneye yuvarlanmis)
    chk(abs(j["test_accuracy"] - s_k.mean()) < 6e-5, f"fold{f}: tek pencere JSON {j['test_accuracy']} != {s_k.mean():.4f}")
    chk(abs(j["voting"]["accuracy"] - v_k.mean()) < 6e-5, f"fold{f}: oylama JSON != yeniden hesap")
    chk(abs(j["window_level"]["accuracy"] - w_k) < 6e-5, f"fold{f}: pencere bazinda JSON != yeniden hesap")
    chk(abs(j["tflite"]["test_accuracy"] - s_t.mean()) < 6e-5, f"fold{f}: TFLite tek JSON != yeniden hesap")
    chk(abs(j["tflite"]["voting_accuracy"] - v_t.mean()) < 6e-5, f"fold{f}: TFLite oylama JSON != yeniden hesap")
    # tarif
    chk(j["epochs_trained"] == 30 and j["selected_epoch"] == 30 and j["best_epoch"] is None, f"fold{f}: epoch/secim tarife uymuyor")
    chk(len(j["history"]["loss"]) == 30, f"fold{f}: history 30 epoch degil")
    chk(j["seed"] == 42 + f and j["deterministic_ops"] is True, f"fold{f}: tohum/deterministik")
    chk(sorted(j["train_folds"]) == [x for x in range(1, 11) if x != f], f"fold{f}: egitim katlari")
    chk(j["test_fold"] == f, f"fold{f}: test_fold")
    rows.append(dict(kat=f, n=n, tek=100 * s_k.mean(), oy=100 * v_k.mean(), pencere=100 * w_k, tek_tfl=100 * s_t.mean(),
                     oy_tfl=100 * v_t.mean(), eski_tek=100 * o["test_accuracy"], eski_oy=100 * o["voting"]["accuracy"],
                     uyum=100 * (z["test_window_probs_tflite"].argmax(1) == z["test_window_probs"].argmax(1)).mean(),
                     dk=j["duration_sec"] / 60, son_dgr_pencere=100 * j["val_window_accuracy_per_epoch"][-1],
                     son_dgr_kayit=100 * j["val_clip_voting_accuracy_per_epoch"][-1], egt_dogr=100 * j["history"]["accuracy"][-1],
                     val_test_ortak_fsid=len(shared), tflite_bayt=j["tflite"]["size_bytes"], sch=json.dumps(j["schedule"], ensure_ascii=False)))

d = pd.DataFrame(rows).set_index("kat")
pd.set_option("display.width", 250, "display.max_columns", 40, "display.float_format", "{:.2f}".format)
print("=== Kat kat (yeniden hesap) ===")
print(d[["n", "eski_tek", "tek", "eski_oy", "oy", "pencere", "tek_tfl", "oy_tfl", "uyum", "dk"]].to_string())
print("\ntakvim (kat 10):", d.loc[10, "sch"]); print("takvim tum katlarda ayni:", d.sch.nunique() == 1)
print("TFLite boyutu (bayt):", sorted(d.tflite_bayt.unique().tolist()))
print("dogrulama ve test katinda ortak fsID sayisi (kat basina):", d.val_test_ortak_fsid.tolist())
print("\nson epoch: egitim dogrulugu / dogrulama pencere / dogrulama kayit")
print(d[["egt_dogr", "son_dgr_pencere", "son_dgr_kayit"]].T.to_string())
print("\ntoplam test kaydi:", int(d.n.sum()), "| metadata:", len(meta), "| toplam sure (saat):", round(d.dk.sum() / 60, 2))

print("\n=== Ortalama +- std (ornek std, ddof=1) ===")
for c, lab in (("eski_tek", "eski tek pencere"), ("tek", "yeni tek pencere (Keras)"), ("tek_tfl", "yeni tek pencere (TFLite)"),
               ("eski_oy", "eski oylama"), ("oy", "yeni oylama (Keras)"), ("oy_tfl", "yeni oylama (TFLite)"), ("pencere", "yeni pencere bazinda")):
    print(f"{lab:28s} {d[c].mean():.2f} +- {d[c].std(ddof=1):.2f}   (en dusuk {d[c].min():.2f}, en yuksek {d[c].max():.2f})")

print("\n=== Kat bazinda esli karsilastirma (yeni Keras - eski) ===")
pj = json.loads((R / "karsilastirma_eslestirilmis.json").read_text(encoding="utf-8"))["paired"]
for c_new, c_old, key, lab in (("tek", "eski_tek", "single_window", "tek pencere"), ("oy", "eski_oy", "voting", "oylama")):
    diff = (d[c_new] - d[c_old]).values
    m_, s_ = diff.mean(), diff.std(ddof=1)
    half = stats.t.ppf(0.975, len(diff) - 1) * s_ / np.sqrt(len(diff))
    t_, p_ = stats.ttest_rel(d[c_new], d[c_old])
    w_ = stats.wilcoxon(d[c_new], d[c_old])
    print(f"{lab:12s} ort fark {m_:+.2f}, std {s_:.2f}, %95 [{m_ - half:+.2f}; {m_ + half:+.2f}], t={t_:.2f}, p={p_:.5f}, "
          f"Wilcoxon p={w_.pvalue:.4f}, iyilesen {int((diff > 0).sum())}/10, en kucuk {diff.min():+.2f}, en buyuk {diff.max():+.2f}")
    # betigin yazdigi fark, 2 haneye yuvarlanmis kat degerlerinden; kucuk yuvarlama farki olabilir
    chk(abs(pj[key]["mean_diff"] - m_) < 0.02, f"esli {lab}: ortalama fark betikte {pj[key]['mean_diff']} != {m_:.3f}")
    chk(abs(pj[key]["ci95"][0] - (m_ - half)) < 0.03 and abs(pj[key]["ci95"][1] - (m_ + half)) < 0.03, f"esli {lab}: %95 aralik uyusmuyor")

P = {k: np.concatenate(v) for k, v in pool.items()}
print("\n=== Havuzlanmis (8732 kayit tek havuzda) dogruluk ===")
for k, lab in (("single", "tek pencere Keras"), ("vote", "oylama Keras"), ("single_tfl", "tek pencere TFLite"), ("vote_tfl", "oylama TFLite")):
    print(f"{lab:20s} {100 * (P[k] == P['y']).mean():.2f}")

print("\n=== Sinif bazinda, 10 kat havuzlanmis (yeni Keras): duyarlilik / kesinlik / F1 ===")
cs = pd.read_csv(R / "karsilastirma_sinif.csv")
print("karsilastirma_sinif.csv sutunlari:", list(cs.columns))
out = []
for i, c in enumerate(names):
    r = {"sinif": c, "n": int((P["y"] == i).sum())}
    for k, lab in (("single", "tek"), ("vote", "oy")):
        tp = ((P[k] == i) & (P["y"] == i)).sum(); fp = ((P[k] == i) & (P["y"] != i)).sum(); fn = ((P[k] != i) & (P["y"] == i)).sum()
        rec, pre = tp / (tp + fn), tp / max(1, tp + fp)
        r.update({f"{lab}_duy": 100 * rec, f"{lab}_kes": 100 * pre, f"{lab}_f1": 100 * 2 * rec * pre / (rec + pre)})
    out.append(r)
sd = pd.DataFrame(out).set_index("sinif")
print(sd.to_string())
print(f"makro ortalama: tek duy {sd.tek_duy.mean():.2f}, tek F1 {sd.tek_f1.mean():.2f} | oy duy {sd.oy_duy.mean():.2f}, oy F1 {sd.oy_f1.mean():.2f}")

# eski kosunun havuzlanmis duyarliligi (eski JSON'daki sinif bazinda recall*support'tan)
old_rec = {"tek": {}, "oy": {}}
for c in names:
    for lab, get in (("tek", lambda o: o["per_class"]), ("oy", lambda o: o["voting"]["per_class"])):
        tp = n_ = 0
        for f in range(1, 11):
            o = json.loads((OLD / f"fold{f}.json").read_text(encoding="utf-8"))
            pc = get(o)[c]
            tp += round(pc["recall"] * pc["support"]); n_ += pc["support"]
        old_rec[lab][c] = 100 * tp / n_
print("\nhavuzlanmis duyarlilik: eski -> yeni (fark)")
for c in names:
    print(f"{c:18s} tek {old_rec['tek'][c]:5.1f} -> {sd.loc[c, 'tek_duy']:5.1f} ({sd.loc[c, 'tek_duy'] - old_rec['tek'][c]:+5.1f}) | "
          f"oylama {old_rec['oy'][c]:5.1f} -> {sd.loc[c, 'oy_duy']:5.1f} ({sd.loc[c, 'oy_duy'] - old_rec['oy'][c]:+5.1f})")

# en cok karisan ciftler (oylama, havuzlanmis)
cm = np.zeros((10, 10), int); np.add.at(cm, (P["y"], P["vote"]), 1)
off = sorted([(cm[i, j], names[i], names[j]) for i in range(10) for j in range(10) if i != j], reverse=True)[:8]
print("\nEn cok karisan ciftler (gercek -> tahmin, oylama, 10 kat):", ", ".join(f"{a}->{b} {n}" for n, a, b in off))
for c in ("air_conditioner", "engine_idling", "jackhammer"):
    i = names.index(c); row = cm[i]
    print(f"  {c} (n={row.sum()}):", ", ".join(f"{names[k]} {row[k]}" for k in np.argsort(-row)[:5]))

# --- Fold 10: yeni TFLite - telefondaki TFLite, kaynak kayit bazinda esli bootstrap ---
a, b = np.load(R / "fold10_probs.npz"), np.load(R / "deployed_model_fold10_probs.npz")
y, fs, ci = a["test_clip_label"], a["test_clip_fsid"], a["test_window_clip_idx"]
assert np.array_equal(y, b["test_clip_label"]) and np.array_equal(ci, b["test_window_clip_idx"])
ok = {"tek pencere": (a["test_center_probs_tflite"].argmax(1) == y, b["test_center_probs_tflite"].argmax(1) == y),
      "oylama": (vote_pred(a["test_window_probs_tflite"], ci, len(y)) == y, vote_pred(b["test_window_probs_tflite"], ci, len(y)) == y),
      "pencere bazinda": None}
groups = np.unique(fs); idx_by_g = [np.flatnonzero(fs == g) for g in groups]
rng = np.random.default_rng(0)
print(f"\n=== Fold 10, quantize TFLite: yeni - telefondaki (esli bootstrap, {len(groups)} kaynak kayit, 5000 tekrar) ===")
for name in ("tek pencere", "oylama"):
    n_ok, d_ok = ok[name]
    diffs = []
    for _ in range(5000):
        pick = np.concatenate([idx_by_g[i] for i in rng.integers(0, len(groups), len(groups))])
        diffs.append(n_ok[pick].mean() - d_ok[pick].mean())
    q = np.percentile(diffs, [2.5, 97.5]) * 100
    print(f"{name:12s} yeni {100 * n_ok.mean():.2f}  telefon {100 * d_ok.mean():.2f}  fark {100 * (n_ok.mean() - d_ok.mean()):+.2f} "
          f"[{q[0]:+.1f}; {q[1]:+.1f}]  | yalniz yeni dogru {int((n_ok & ~d_ok).sum())}, yalniz telefon dogru {int((~n_ok & d_ok).sum())}")
print("Fold 10 sinif bazinda duyarlilik (oylama, TFLite): yeni / telefondaki")
vn, vd = vote_pred(a["test_window_probs_tflite"], ci, len(y)), vote_pred(b["test_window_probs_tflite"], ci, len(y))
sn, sdp = a["test_center_probs_tflite"].argmax(1), b["test_center_probs_tflite"].argmax(1)
for i, c in enumerate(names):
    msk = y == i
    print(f"  {c:18s} n={int(msk.sum()):3d}  oylama {100 * (vn[msk] == i).mean():5.1f} / {100 * (vd[msk] == i).mean():5.1f}   "
          f"tek {100 * (sn[msk] == i).mean():5.1f} / {100 * (sdp[msk] == i).mean():5.1f}")

print("\n=== DENETIM ===")
print("sorun yok" if not problems else "\n".join("SORUN: " + p for p in problems))
sys.exit(1 if problems else 0)
