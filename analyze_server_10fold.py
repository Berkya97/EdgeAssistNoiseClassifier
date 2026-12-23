"""
Sunucu modeli (PANNs CNN14, ince ayar) resmi 10 kat sonuçlarının telefon modeliyle karşılaştırması.

Girdi : results_10fold_server/   (cnn14_server.py train --folds 10 1 2 ... 9)
        results_10fold_v2/       (telefon modeli; train_10fold_v2.py --fixed-epochs 30)
Çıktı : <çıktı klasörü>/karsilastirma.md, karsilastirma.json, kat_bazinda.csv, sinif_bazinda.csv,
        kaynak_kayit_bazinda.csv

Yöntem resmi koşu başlamadan önce yazıldı ve commit edildi (on_egitimli_denemeleri_server/ON_KAYIT.md,
"Resmi 10 kat" bölümü); test sonuçları görüldükten sonra yöntem seçilmez:
  - Ölçütler her katın olasılık dosyasından yeniden hesaplanır ve kat JSON'ındaki değerle karşılaştırılır;
    iki koşunun test kayıtları (ad, etiket, pencere düzeni) birebir aynı değilse rapor yazılmaz.
  - Asıl karşılaştırma: kat bazında eşli fark (sunucu - telefon), ortalama, std ve t dağılımıyla %95 aralık
    (serbestlik derecesi kat sayısı - 1). Tek orta pencere, pencere oylaması ve pencere bazında.
  - Sınıf bazında: 10 katın 8732 kaydı havuzlanarak duyarlılık, kesinlik, F1.
  - Kaynak kayıt (fsID) bazında: kazancın kaç kaynağa dağıldığı; havuzlanmış oylama farkı için kaynak bazlı
    bootstrap (10 000 tekrar, tohum 0) ek bilgi olarak.
  - Fold 10 modeli (sunucu adayı; Fold 1-9 ile eğitildi) ile telefondaki model aynı test katında.

Yalnızca numpy kullanır; hiçbir model yüklenmez ya da çalıştırılmaz.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import train_10fold_v2 as base

BASE_DIR = Path(__file__).resolve().parent
PHONE_DIR = BASE_DIR / "results_10fold_v2"
SERVER_DIR = BASE_DIR / "results_10fold_server"
TRIAL_TIMING = BASE_DIR / "on_egitimli_denemeleri_server" / "cikarim_suresi.json"
PHONE_PARAMS = 286_090            # train.build_model (64x30 girdi, 10 sınıf); önceki raporlardaki değer
BOOT_REPS, BOOT_SEED = 10_000, 0
ALL_FOLDS = list(range(1, 11))
METRICS = (("single", "Tek pencere"), ("voting", "Pencere oylaması"), ("window", "Pencere bazında"))


def load_fold(d: Path, fold: int) -> dict:
    j = json.loads((d / f"fold{fold}.json").read_text(encoding="utf-8"))
    with np.load(d / f"fold{fold}_probs.npz") as z:
        r = {"json": j, "y": z["test_clip_label"].astype(np.int64), "fsid": z["test_clip_fsid"].astype(np.int64),
             "names": z["test_clip_name"], "clip_idx": z["test_window_clip_idx"].astype(np.int64),
             "pw": z["test_window_probs"], "pc": z["test_center_probs"]}
        for k in ("test_window_probs_tflite", "test_center_probs_tflite"):
            if k in z.files:
                r[k] = z[k]
    r["pred"] = preds(r["pw"], r["pc"], r["clip_idx"], len(r["y"]))
    r["acc"] = accs(r["pred"], r["y"], r["clip_idx"])
    return r


def preds(pw, pc, clip_idx, n_clips):
    return {"single": pc.argmax(1), "voting": base.vote(pw, clip_idx, n_clips).argmax(1), "window": pw.argmax(1)}


def accs(pred, y, clip_idx):
    return {"single": float((pred["single"] == y).mean()), "voting": float((pred["voting"] == y).mean()),
            "window": float((pred["window"] == y[clip_idx]).mean())}


def consistency(p, s) -> dict:
    c = {"clip_names_equal": bool(np.array_equal(p["names"], s["names"])),
         "labels_equal": bool(np.array_equal(p["y"], s["y"])),
         "fsid_equal": bool(np.array_equal(p["fsid"], s["fsid"])),
         "window_layout_equal": bool(np.array_equal(p["clip_idx"], s["clip_idx"]))}
    for name, r in (("phone", p), ("server", s)):
        j = r["json"]
        c[f"{name}_json_matches_probs"] = bool(
            round(r["acc"]["single"], 4) == j["test_accuracy"]
            and round(r["acc"]["voting"], 4) == j["voting"]["accuracy"]
            and round(r["acc"]["window"], 4) == j["window_level"]["accuracy"])
    return c


def source_analysis(y, fsid, fold, p_ok, s_ok, class_names):
    """Kaynak kayıt (fsID) bazında oylama sonuçları. Dönen: özet sözlüğü ve kaynak başına satırlar."""
    groups, inv = np.unique(fsid, return_inverse=True)
    G, K = len(groups), len(class_names)
    n = np.bincount(inv, minlength=G).astype(np.int64)
    po = np.bincount(inv, weights=p_ok, minlength=G).astype(np.int64)
    so = np.bincount(inv, weights=s_ok, minlength=G).astype(np.int64)
    diff = so - po
    cls = np.zeros((G, K), dtype=np.int64)
    np.add.at(cls, (inv, y), 1)
    g_class = cls.argmax(1)
    g_folds = [sorted(set(int(f) for f in fold[inv == g])) for g in range(G)]
    N, net = int(n.sum()), int(diff.sum())
    gain, loss = int(diff[diff > 0].sum()), int(-diff[diff < 0].sum())
    order = np.argsort(-diff, kind="stable")                    # en çok kazandıran kaynak başta
    cum = np.cumsum(diff[order])

    def k_reaching(target):                                     # birikimli kazancı hedefe ulaştıran en az kaynak sayısı
        hit = np.flatnonzero(cum >= target)
        return int(hit[0]) + 1 if len(hit) else None

    conc = {"sources_for_50pct_of_gross_gain": k_reaching(0.5 * gain) if gain else None,
            "sources_for_80pct_of_gross_gain": k_reaching(0.8 * gain) if gain else None,
            "sources_for_50pct_of_net_gain": k_reaching(0.5 * net) if net > 0 else None,
            "sources_for_80pct_of_net_gain": k_reaching(0.8 * net) if net > 0 else None,
            "top_k": []}
    for k in (1, 2, 5, 10, 20):
        if k > G:
            continue
        rest_n = N - int(n[order[:k]].sum())
        conc["top_k"].append({
            "k": k, "clips_gained_by_top_k": int(cum[k - 1]),
            "share_of_net_gain": round(float(cum[k - 1] / net), 4) if net > 0 else None,
            "clips_in_top_k": int(n[order[:k]].sum()),
            "pooled_diff_points_without_top_k": round(100.0 * (net - int(cum[k - 1])) / rest_n, 3) if rest_n else None})

    rng = np.random.default_rng(BOOT_SEED)                      # kaynak bazlı bootstrap: havuzlanmış fark
    boot = np.empty(BOOT_REPS)
    for i in range(0, BOOT_REPS, 1000):
        idx = rng.integers(0, G, size=(min(1000, BOOT_REPS - i), G))
        boot[i:i + len(idx)] = diff[idx].sum(1) / n[idx].sum(1)
    acc_p, acc_s = po / n, so / n
    per_class = {}
    for c, name in enumerate(class_names):
        m = g_class == c
        per_class[name] = {"sources": int(m.sum()), "better": int((diff[m] > 0).sum()), "worse": int((diff[m] < 0).sum()),
                           "equal": int((diff[m] == 0).sum()), "net_clips": int(diff[m].sum())}
    summary = {
        "sources": G, "clips": N, "phone_correct": int(po.sum()), "server_correct": int(so.sum()),
        "pooled_accuracy_points": {"phone": round(100.0 * po.sum() / N, 3), "server": round(100.0 * so.sum() / N, 3),
                                   "diff": round(100.0 * net / N, 3),
                                   "diff_ci95_source_bootstrap": [round(100 * float(np.percentile(boot, 2.5)), 3),
                                                                  round(100 * float(np.percentile(boot, 97.5)), 3)],
                                   "bootstrap": {"reps": BOOT_REPS, "seed": BOOT_SEED, "unit": "fsID"}},
        "sources_better": int((diff > 0).sum()), "sources_worse": int((diff < 0).sum()),
        "sources_equal": int((diff == 0).sum()),
        "sources_equal_both_all_correct": int(((diff == 0) & (po == n)).sum()),
        "clips_gained": gain, "clips_lost": loss, "net_clips": net,
        "mean_per_source_accuracy_diff_points": round(100.0 * float((acc_s - acc_p).mean()), 3),
        "sources_in_two_folds": int(sum(len(f) > 1 for f in g_folds)),
        "concentration": conc, "per_class": per_class,
    }
    rows = [{"fsid": int(groups[g]), "class": class_names[g_class[g]], "folds": " ".join(map(str, g_folds[g])),
             "clips": int(n[g]), "phone_correct": int(po[g]), "server_correct": int(so[g]), "diff": int(diff[g])}
            for g in order]
    return summary, rows


def load_timing(path: Path):
    if not path.exists():
        return None
    t = json.loads(path.read_text(encoding="utf-8"))
    out = {"file": str(path.relative_to(BASE_DIR)) if path.is_relative_to(BASE_DIR) else str(path),
           "measured": t.get("olculdu"), "cpu": t.get("islemci"), "scope": t.get("kapsam"), "rows": {}}
    for m in t.get("olcumler", []):
        out["rows"].setdefault(m["model"], {})[int(m["threads"])] = (m["median_ms"], m["p95_ms"])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--server", type=Path, default=SERVER_DIR)
    ap.add_argument("--phone", type=Path, default=PHONE_DIR)
    ap.add_argument("--out", type=Path, default=None, help="varsayılan: sunucu klasörü")
    ap.add_argument("--timing", type=Path, default=None, help="çıkarım süresi dosyası (measure_server_inference.py)")
    ap.add_argument("--allow-partial", action="store_true", help="(yalnız kuru çalıştırma) 10 katın hepsi olmadan da çalış")
    args = ap.parse_args()
    out_dir = args.out or args.server
    out_dir.mkdir(parents=True, exist_ok=True)

    folds = [f for f in ALL_FOLDS if (args.server / f"fold{f}.json").exists() and (args.phone / f"fold{f}.json").exists()]
    if len(folds) < 10 and not args.allow_partial:
        raise SystemExit(f"10 katın hepsi tamamlanmamış (ortak katlar: {folds}); rapor yazılmadı.")
    if not folds:
        raise SystemExit("ortak kat yok")
    P = {f: load_fold(args.phone, f) for f in folds}
    S = {f: load_fold(args.server, f) for f in folds}
    class_names = [str(c) for c in np.load(args.server / f"fold{folds[0]}_probs.npz")["class_names"]]

    checks = {f: consistency(P[f], S[f]) for f in folds}
    bad = {f: [k for k, v in c.items() if not v] for f, c in checks.items() if not all(c.values())}
    if bad:
        print("TUTARLILIK DENETİMİ BAŞARISIZ:", bad)
        raise SystemExit(2)
    smoke = [f for f in folds if S[f]["json"].get("smoke")]

    pct = lambda x: f"{100 * x:.2f}"                                   # noqa: E731
    # ---- Kat bazında ----
    table = {k: {"phone": [P[f]["acc"][k] for f in folds], "server": [S[f]["acc"][k] for f in folds]} for k, _ in METRICS}
    paired = {k: base.paired_diff(table[k]["server"], table[k]["phone"]) for k, _ in METRICS}
    stats = {k: {m: dict(zip(("mean", "std"), base.mean_std(table[k][m]))) for m in ("phone", "server")} for k, _ in METRICS}

    # ---- Havuzlanmış diziler ----
    y = np.concatenate([P[f]["y"] for f in folds])
    fsid = np.concatenate([P[f]["fsid"] for f in folds])
    fold_of = np.concatenate([np.full(len(P[f]["y"]), f) for f in folds])
    pooled = {m: {k: np.concatenate([R[f]["pred"][k] for f in folds]) for k in ("single", "voting")}
              for m, R in (("phone", P), ("server", S))}
    per_class = {k: {m: base.per_class_metrics(y, pooled[m][k], class_names) for m in ("phone", "server")}
                 for k in ("single", "voting")}
    cm_server = np.asarray(base.confusion(y, pooled["server"]["voting"], len(class_names)))
    cm_phone = np.asarray(base.confusion(y, pooled["phone"]["voting"], len(class_names)))
    p_ok, s_ok = pooled["phone"]["voting"] == y, pooled["server"]["voting"] == y
    agree = {"both_correct": int((p_ok & s_ok).sum()), "only_server_correct": int((~p_ok & s_ok).sum()),
             "only_phone_correct": int((p_ok & ~s_ok).sum()), "both_wrong": int((~p_ok & ~s_ok).sum())}
    src, src_rows = source_analysis(y, fsid, fold_of, p_ok, s_ok, class_names)

    # ---- Fold 10 modeli ----
    f10 = None
    if 10 in folds:
        p10, s10 = P[10], S[10]
        tfl = None
        if "test_window_probs_tflite" in p10:
            tp = preds(p10["test_window_probs_tflite"], p10["test_center_probs_tflite"], p10["clip_idx"], len(p10["y"]))
            tfl = {"acc": accs(tp, p10["y"], p10["clip_idx"]), "pred": tp}
        ref = tfl["pred"] if tfl else p10["pred"]                     # telefondaki model: quantize TFLite
        a, b = ref["voting"] == p10["y"], s10["pred"]["voting"] == s10["y"]
        root_sha = None
        mp = BASE_DIR / "model.tflite"
        if mp.exists():
            root_sha = hashlib.sha256(mp.read_bytes()).hexdigest()
        f10 = {
            "clips": int(len(s10["y"])), "windows": int(len(s10["clip_idx"])),
            "server": s10["acc"], "phone_keras": p10["acc"], "phone_tflite": tfl["acc"] if tfl else None,
            "phone_tflite_sha256": p10["json"].get("tflite", {}).get("sha256"),
            "deployed_model_tflite_sha256": root_sha,
            "deployed_is_this_fold10_tflite": bool(root_sha and root_sha == p10["json"].get("tflite", {}).get("sha256")),
            "voting_agreement_vs_phone_tflite": {
                "both_correct": int((a & b).sum()), "only_server_correct": int((~a & b).sum()),
                "only_phone_correct": int((a & ~b).sum()), "both_wrong": int((~a & ~b).sum())},
            "per_class_voting": {"server": base.per_class_metrics(s10["y"], s10["pred"]["voting"], class_names),
                                 "phone_tflite": base.per_class_metrics(p10["y"], ref["voting"], class_names)},
            "server_model_state_bytes": s10["json"].get("model_state_bytes"),
            "server_model_state_sha256": s10["json"].get("model_state_sha256"),
            "sources": {"server_better": None},
        }
        g, inv = np.unique(s10["fsid"], return_inverse=True)
        d10 = np.bincount(inv, weights=b.astype(float)) - np.bincount(inv, weights=a.astype(float))
        f10["sources"] = {"total": int(len(g)), "server_better": int((d10 > 0).sum()), "server_worse": int((d10 < 0).sum()),
                          "equal": int((d10 == 0).sum())}

    val_check = None
    vc = args.server / "fold10_val_check.json"
    if vc.exists():
        val_check = json.loads(vc.read_text(encoding="utf-8"))
    timing = load_timing(args.timing) if args.timing else (load_timing(args.server / "cikarim_suresi.json")
                                                          or load_timing(TRIAL_TIMING))
    sj = S[folds[0]]["json"]
    phone_tfl_bytes = (P[10]["json"] if 10 in folds else P[folds[0]]["json"]).get("tflite", {}).get("size_bytes")
    server_bytes = sorted({S[f]["json"].get("model_state_bytes") for f in folds if S[f]["json"].get("model_state_bytes")})
    warn = sorted({w for f in folds for w in (S[f]["json"].get("warnings_so_far") or [])})
    dur = {m: round(sum(R[f]["json"]["duration_sec"] for f in folds) / 60, 1) for m, R in (("phone", P), ("server", S))}

    report = {
        "folds": folds, "complete": len(folds) == 10, "smoke_folds": smoke, "consistency_checks": checks,
        "per_fold": {str(f): {"clips": int(len(P[f]["y"])), "windows": int(len(P[f]["clip_idx"])),
                              "phone": P[f]["acc"], "server": S[f]["acc"]} for f in folds},
        "mean_std": stats, "paired_server_minus_phone": paired,
        "pooled_voting_agreement": agree, "per_class": per_class,
        "confusion_voting": {"classes": class_names, "server": cm_server.tolist(), "phone": cm_phone.tolist()},
        "source_recordings_voting": src, "fold10_model": {k: v for k, v in (f10 or {}).items()} or None,
        "val_check_fold10": val_check, "timing": timing,
        "models": {"phone": {"params": PHONE_PARAMS, "tflite_bytes": phone_tfl_bytes},
                   "server": {"params": sj.get("params"), "trainable_params": sj.get("trainable_params"),
                              "model_state_bytes": server_bytes}},
        "total_duration_min": dur, "server_warnings": warn,
        "server_git_commits": sorted({(r.get("git") or {}).get("commit") for r in json.loads(
            (args.server / "run_info.json").read_text(encoding="utf-8")).get("invocations", [])} - {None})
        if (args.server / "run_info.json").exists() else None,
    }
    (out_dir / "karsilastirma.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- CSV'ler ----
    L = ["fold,clips,windows,phone_single,server_single,phone_voting,server_voting,phone_window,server_window,"
         "server_epochs,server_duration_sec"]
    for f in folds:
        L.append(f"{f},{len(P[f]['y'])},{len(P[f]['clip_idx'])},{P[f]['acc']['single']:.4f},{S[f]['acc']['single']:.4f},"
                 f"{P[f]['acc']['voting']:.4f},{S[f]['acc']['voting']:.4f},{P[f]['acc']['window']:.4f},"
                 f"{S[f]['acc']['window']:.4f},{S[f]['json']['epochs_trained']},{S[f]['json']['duration_sec']}")
    (out_dir / "kat_bazinda.csv").write_text("\n".join(L) + "\n", encoding="utf-8")
    L = ["metric,class,support,phone_recall,server_recall,phone_precision,server_precision,phone_f1,server_f1"]
    for k in ("voting", "single"):
        for c in class_names:
            a, b = per_class[k]["phone"][c], per_class[k]["server"][c]
            L.append(f"{k},{c},{a['support']},{a['recall']},{b['recall']},{a['precision']},{b['precision']},{a['f1']},{b['f1']}")
    (out_dir / "sinif_bazinda.csv").write_text("\n".join(L) + "\n", encoding="utf-8")
    L = ["fsid,class,folds,clips,phone_correct,server_correct,diff"]
    L += [f"{r['fsid']},{r['class']},{r['folds']},{r['clips']},{r['phone_correct']},{r['server_correct']},{r['diff']}"
          for r in src_rows]
    (out_dir / "kaynak_kayit_bazinda.csv").write_text("\n".join(L) + "\n", encoding="utf-8")

    # ---- Markdown ----
    M = ["# Sunucu modeli (PANNs CNN14, ince ayar): resmi 10 kat ve telefon modeliyle karşılaştırma", ""]
    if len(folds) < 10 or smoke:
        M += [f"**KISMİ / DENEME ÇIKTISI** (katlar: {folds}; duman denemesi katları: {smoke}). Rapor olarak kullanılmaz.", ""]
    M += [f"Katlar: {', '.join(map(str, folds))}. Telefon modeli: `{args.phone.name}/` (Keras, float; sabit 30 epoch tarifi). "
          f"Sunucu modeli: `{args.server.name}/` (AudioSet ile ön eğitimli CNN14, 10 epoch ince ayar; quantize edilmedi). "
          "İki koşuda test kayıtları, etiketler ve pencere düzeni birebir aynı; değerler olasılık dosyalarından yeniden "
          "hesaplandı ve kat sonuç dosyalarıyla tutuyor. Doğruluklar %.", "",
          "## Modeller", "",
          "| Model | Parametre | Dosya boyutu | Tek pencere (ort. ± std) | Oylama (ort. ± std) | Oylamada eşli fark | %95 aralık | "
          "İşlemci, pencere başına (1 / 4 iş parçacığı, medyan ms) |", "|---|---|---|---|---|---|---|---|"]

    def tcell(model):
        if not timing or model not in timing["rows"]:
            return "-"
        r = timing["rows"][model]
        return " / ".join(f"{r[t][0]:.2f}" if t in r else "-" for t in (1, 4))

    sp, ss = stats["single"], stats["voting"]
    pv = paired["voting"]
    ci = pv.get("ci95")
    M.append(f"| Telefon modeli (Mel girdisi, TFLite) | {PHONE_PARAMS:,} | "
             + (f"{phone_tfl_bytes / 1e6:.2f} MB (quantize TFLite)" if phone_tfl_bytes else "-")
             + f" | {pct(sp['phone']['mean'])} ± {pct(sp['phone']['std'])} | {pct(ss['phone']['mean'])} ± {pct(ss['phone']['std'])} "
             f"| - | - | {tcell('telefon_tflite')} |")
    M.append(f"| CNN14 ince ayar (ham ses, PyTorch) | {sj.get('params', 0):,} | "
             + (f"{server_bytes[0] / 1e6:.0f} MB (float32 ağırlıklar)" if server_bytes else "-")
             + f" | {pct(sp['server']['mean'])} ± {pct(sp['server']['std'])} | {pct(ss['server']['mean'])} ± {pct(ss['server']['std'])} "
             f"| {pv['mean_diff']:+.2f} | " + (f"{ci[0]:+.2f} ; {ci[1]:+.2f}" if ci else "-") + f" | {tcell('cnn14_ince_ayar')} |")
    M += ["", "Telefon satırındaki doğruluklar Keras (float) modelindendir; süre, telefon modelinde hazır Mel girdisinden, "
          "CNN14'te 1 sn'lik ham pencereden (ön işleme dahil) olasılığa kadardır."
          + (f" Süre dosyası: `{timing['file']}` ({timing.get('measured')}; {timing.get('cpu')})." if timing else ""),
          "YAMNet (gövde donuk) doğrulama elemesini geçemediği için 10 kat koşulmadı (ON_KAYIT.md kuralı).", "",
          "## Kat bazında", "",
          "| Test katı | Kayıt | Tek pencere: telefon | CNN14 | fark | Oylama: telefon | CNN14 | fark | Pencere bazında: telefon | CNN14 | "
          "CNN14 süre (dk) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for f in folds:
        a, b = P[f]["acc"], S[f]["acc"]
        M.append(f"| {f} | {len(P[f]['y'])} | {pct(a['single'])} | {pct(b['single'])} | {100 * (b['single'] - a['single']):+.2f} | "
                 f"{pct(a['voting'])} | {pct(b['voting'])} | {100 * (b['voting'] - a['voting']):+.2f} | {pct(a['window'])} | "
                 f"{pct(b['window'])} | {S[f]['json']['duration_sec'] / 60:.1f} |")
    st = stats
    M.append(f"| **Ortalama ± std** | | {pct(st['single']['phone']['mean'])} ± {pct(st['single']['phone']['std'])} | "
             f"{pct(st['single']['server']['mean'])} ± {pct(st['single']['server']['std'])} | {paired['single']['mean_diff']:+.2f} | "
             f"{pct(st['voting']['phone']['mean'])} ± {pct(st['voting']['phone']['std'])} | "
             f"{pct(st['voting']['server']['mean'])} ± {pct(st['voting']['server']['std'])} | {paired['voting']['mean_diff']:+.2f} | "
             f"{pct(st['window']['phone']['mean'])} ± {pct(st['window']['phone']['std'])} | "
             f"{pct(st['window']['server']['mean'])} ± {pct(st['window']['server']['std'])} | {dur['server']:.0f} (toplam) |")
    M += ["", "## Kat bazında eşli karşılaştırma (CNN14 - telefon, puan)", "",
          f"Aynı test katındaki doğruluk farkı; %95 aralık {len(folds)} katın farkları üzerinden t dağılımıyla "
          "(serbestlik derecesi kat sayısı - 1). Std örneklem standart sapmasıdır.", "",
          "| Ölçüt | Ortalama fark | Farkların std'si | %95 aralık | İyileşen kat | Kötüleşen kat |", "|---|---|---|---|---|---|"]
    for k, title in METRICS:
        p_ = paired[k]
        ci = p_.get("ci95")
        M.append(f"| {title} | {p_['mean_diff']:+.2f} | {p_.get('std_diff', float('nan')):.2f} | "
                 + (f"{ci[0]:+.2f} ; {ci[1]:+.2f}" if ci else "-")
                 + f" | {p_['folds_improved']}/{p_['n_folds']} | {p_['folds_worse']}/{p_['n_folds']} |")

    for k, title in (("voting", "Pencere oylaması"), ("single", "Tek pencere")):
        M += ["", f"## Sınıf bazında: {title}", "",
              f"{len(folds)} katın {len(y)} kaydı havuzlanmış. Duyarlılık = o sınıfın kayıtlarından doğru bulunanların oranı.", "",
              "| Sınıf | Kayıt | Duyarlılık: telefon | CNN14 | fark | Kesinlik: telefon | CNN14 | F1: telefon | CNN14 | fark |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for c in class_names:
            a, b = per_class[k]["phone"][c], per_class[k]["server"][c]
            M.append(f"| {c} | {a['support']} | {pct(a['recall'])} | {pct(b['recall'])} | {100 * (b['recall'] - a['recall']):+.2f} | "
                     f"{pct(a['precision'])} | {pct(b['precision'])} | {pct(a['f1'])} | {pct(b['f1'])} | "
                     f"{100 * (b['f1'] - a['f1']):+.2f} |")
    off = [(int(cm_server[i, j]), class_names[i], class_names[j]) for i in range(len(class_names))
           for j in range(len(class_names)) if i != j]
    off.sort(reverse=True)
    M += ["", "CNN14'ün oylamada en sık yaptığı karışıklıklar (gerçek → tahmin, kayıt sayısı; telefonda aynı hücre): "
          + "; ".join(f"{a} → {b}: {n} ({int(cm_phone[class_names.index(a), class_names.index(b)])})" for n, a, b in off[:6]) + "."]

    pp = src["pooled_accuracy_points"]
    cz = src["concentration"]
    M += ["", "## Kazancın kaynak kayıtlara dağılımı (pencere oylaması)", "",
          f"{src['clips']} kayıt {src['sources']} kaynak kayıttan (fsID) geliyor"
          + (f"; {src['sources_in_two_folds']} kaynak iki ayrı kata dağılmış" if src["sources_in_two_folds"] else "") + ".", "",
          f"- Havuzlanmış oylama doğruluğu: telefon {pp['phone']:.2f}, CNN14 {pp['server']:.2f}, fark {pp['diff']:+.2f} puan "
          f"(kaynak bazlı bootstrap %95 aralık {pp['diff_ci95_source_bootstrap'][0]:+.2f} ; {pp['diff_ci95_source_bootstrap'][1]:+.2f}; "
          "ek bilgi, asıl karşılaştırma kat bazında eşli farktır).",
          f"- Kayıt bazında: ikisi de doğru {agree['both_correct']}, yalnız CNN14 doğru {agree['only_server_correct']}, "
          f"yalnız telefon doğru {agree['only_phone_correct']}, ikisi de yanlış {agree['both_wrong']}.",
          f"- Kaynak bazında: CNN14 {src['sources_better']} kaynakta daha iyi, {src['sources_worse']} kaynakta daha kötü, "
          f"{src['sources_equal']} kaynakta eşit ({src['sources_equal_both_all_correct']} kaynakta iki model de bütün kayıtları doğru).",
          f"- Kazanılan kayıt {src['clips_gained']}, kaybedilen {src['clips_lost']}, net {src['net_clips']:+d}.",
          (f"- Net kazancın yarısı en çok kazandıran {cz['sources_for_50pct_of_net_gain']} kaynaktan, %80'i "
           f"{cz['sources_for_80pct_of_net_gain']} kaynaktan geliyor (brüt kazancın yarısı {cz['sources_for_50pct_of_gross_gain']}, "
           f"%80'i {cz['sources_for_80pct_of_gross_gain']} kaynaktan)." if src["net_clips"] > 0 else
           "- Net kazanç yok (sıfır ya da negatif); yoğunlaşma hesaplanmadı."),
          f"- Kaynaklar eşit ağırlıklı alınırsa (kaynak başına doğruluk farkının ortalaması): "
          f"{src['mean_per_source_accuracy_diff_points']:+.2f} puan.", "",
          "| En çok kazandıran ilk k kaynak | Bu kaynaklardaki kayıt | Kazandırdığı kayıt | Net kazançtaki payı | "
          "Bu kaynaklar çıkarılınca havuzlanmış fark (puan) |", "|---|---|---|---|---|"]
    for t in cz["top_k"]:
        M.append(f"| {t['k']} | {t['clips_in_top_k']} | {t['clips_gained_by_top_k']:+d} | "
                 + (f"%{100 * t['share_of_net_gain']:.1f}" if t["share_of_net_gain"] is not None else "-")
                 + f" | {t['pooled_diff_points_without_top_k']:+.2f} |")
    M += ["", "| Sınıf (kaynağın çoğunluk sınıfı) | Kaynak | CNN14 daha iyi | daha kötü | eşit | Net kayıt |", "|---|---|---|---|---|---|"]
    for c in class_names:
        r = src["per_class"][c]
        M.append(f"| {c} | {r['sources']} | {r['better']} | {r['worse']} | {r['equal']} | {r['net_clips']:+d} |")
    M += ["", "En çok kazandıran 10 ve en çok kaybettiren 5 kaynak (tam liste `kaynak_kayit_bazinda.csv`):", "",
          "| fsID | Sınıf | Kat | Kayıt | Telefon doğru | CNN14 doğru | Fark |", "|---|---|---|---|---|---|---|"]
    for r in src_rows[:10] + [None] + src_rows[-5:]:
        M.append("| … | | | | | | |" if r is None else
                 f"| {r['fsid']} | {r['class']} | {r['folds']} | {r['clips']} | {r['phone_correct']} | {r['server_correct']} | {r['diff']:+d} |")

    if f10:
        M += ["", "## Fold 10 modeli (sunucu adayı: Fold 1-9 eğitim, Fold 10 test)", "",
              f"{f10['clips']} kayıt, {f10['windows']} pencere. Telefondaki model, telefon koşusunun Fold 10 quantize TFLite modelidir"
              + (" (kökteki `model.tflite` ile özeti aynı)." if f10["deployed_is_this_fold10_tflite"] else
                 " (kökteki `model.tflite` özeti bununla AYNI DEĞİL ya da dosya yok)."), "",
              "| Model | Tek pencere | Oylama | Pencere bazında |", "|---|---|---|---|",
              f"| CNN14 ince ayar (PyTorch, float32) | {pct(f10['server']['single'])} | {pct(f10['server']['voting'])} | "
              f"{pct(f10['server']['window'])} |"]
        if f10["phone_tflite"]:
            M.append(f"| Telefondaki model (quantize TFLite) | {pct(f10['phone_tflite']['single'])} | "
                     f"{pct(f10['phone_tflite']['voting'])} | {pct(f10['phone_tflite']['window'])} |")
        M.append(f"| Telefon modeli, Keras (float) | {pct(f10['phone_keras']['single'])} | {pct(f10['phone_keras']['voting'])} | "
                 f"{pct(f10['phone_keras']['window'])} |")
        ag = f10["voting_agreement_vs_phone_tflite"]
        M += ["", f"Oylamada telefondaki modele göre: ikisi de doğru {ag['both_correct']}, yalnız CNN14 doğru "
              f"{ag['only_server_correct']}, yalnız telefon doğru {ag['only_phone_correct']}, ikisi de yanlış {ag['both_wrong']}. "
              f"Kaynak bazında ({f10['sources']['total']} kaynak): CNN14 {f10['sources']['server_better']} kaynakta daha iyi, "
              f"{f10['sources']['server_worse']} kaynakta daha kötü, {f10['sources']['equal']} kaynakta eşit.", "",
              "| Sınıf | Kayıt | Duyarlılık (oylama): telefondaki model | CNN14 | fark |", "|---|---|---|---|---|"]
        for c in class_names:
            a, b = f10["per_class_voting"]["phone_tflite"][c], f10["per_class_voting"]["server"][c]
            M.append(f"| {c} | {a['support']} | {pct(a['recall'])} | {pct(b['recall'])} | {100 * (b['recall'] - a['recall']):+.2f} |")
        if f10.get("server_model_state_sha256"):
            M += ["", f"Aday ağırlık dosyası: `{args.server.name}/models/fold10/model_state.pth` "
                  f"({f10['server_model_state_bytes']:,} bayt, sha256 `{f10['server_model_state_sha256']}`)."]

    M += ["", "## Koşu denetimleri", ""]
    if val_check and "last_epoch_points" in val_check:
        le = val_check["last_epoch_points"]
        M.append(f"- Fold 10 doğrulama sonucu doğrulama denemesiyle karşılaştırıldı: birebir aynı: "
                 f"{'evet' if val_check['identical'] else 'hayır'}; son epoch pencere {le['window']['this_run']:.2f} "
                 f"(deneme {le['window']['trial']:.2f}), kayıt {le['clip']['this_run']:.2f} (deneme {le['clip']['trial']:.2f}); "
                 f"son epoch olasılıklarında en büyük fark {val_check['final_val_probs_max_abs_diff']}.")
    M += [f"- Her katta doğrulama ayrımı telefon koşusundakiyle aynı: "
          f"{'evet' if all(S[f]['json'].get('same_val_split_as_phone_run') for f in folds) else 'denetlenmedi ya da hayır'}.",
          f"- Test kaynak kayıtlarından eğitimde de bulunanlar (resmi katların kendi yapısı): "
          + ", ".join(f"Fold {f}: {S[f]['json'].get('test_sources_also_in_training')}" for f in folds) + ".",
          f"- Eğitim sırasında PyTorch uyarısı: {('; '.join(warn)) if warn else 'yok'}.",
          f"- Toplam süre: CNN14 {dur['server']:.0f} dk (ekran kartı), telefon modeli {dur['phone']:.0f} dk (işlemci).",
          f"- Kod sürümü (git): {', '.join(report['server_git_commits'] or ['-'])}."]
    (out_dir / "karsilastirma.md").write_text("\n".join(M) + "\n", encoding="utf-8")
    print(f"yazıldı: {out_dir / 'karsilastirma.md'}")


if __name__ == "__main__":
    main()
