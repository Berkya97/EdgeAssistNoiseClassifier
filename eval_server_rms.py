"""
Sunucu modelinin (CNN14 ince ayar) pencere başına RMS eşitlemeyle yeniden değerlendirilmesi. Eğitim yok;
resmi 10 katın saklanan ağırlıkları kullanılır. Yöntem ve sabitler test sonuçları görülmeden yazıldı:
on_egitimli_denemeleri_server/ON_KAYIT.md, "Pencere başına RMS eşitleme" bölümü.

Adımlar (sırayla):
    targets   her katın hedef RMS değeri (yalnızca o katın eğitim pencerelerinden)     [herhangi bir Python]
    server    CNN14: denetim + üç koşul, 10 kat                                        [Python 3.12, PyTorch, ekran kartı]
    phone-mel telefon modelinin -26 dB girdisi için Mel (train.extract_mel_spectrogram) [Python 3.9, librosa]
    phone     telefon modeli (Keras, float) -26 dB girdiyle, 10 kat                     [Python 3.12, TensorFlow, işlemci]
    report    durma kuralı, kat bazında eşli karşılaştırma, sınıf bazında tablo        [numpy]

Koşullar (hepsinde girdi önce 16 bit'e yuvarlanır; sunucunun telefondan alacağı biçim):
    esitlemeli_ozgun     özgün düzey, pencere başına RMS eşitleme   <- durma kuralı bu koşula bakar
    esitlemeli_-26dB     -26 dB, pencere başına RMS eşitleme
    esitlemesiz_-26dB    -26 dB, eşitleme yok (yalnızca bilgi)
    telefon_-26dB        telefon modeli, -26 dB
Çıktı: results_10fold_server_rms/<koşul>/fold{N}.json, fold{N}_probs.npz; karsilastirma.md/.json, CSV'ler.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

import raw_audio as ra
import train_10fold_v2 as base

BASE_DIR = Path(__file__).resolve().parent
OUT = BASE_DIR / "results_10fold_server_rms"
SERVER_DIR = BASE_DIR / "results_10fold_server"
PHONE_DIR = BASE_DIR / "results_10fold_v2"
MEL_DIR = BASE_DIR / "cache_10fold_v2"
WAVE_DIR = BASE_DIR / "cache_10fold_wave"
PHONE_MEL_DIR = BASE_DIR / "cache_10fold_wave" / "telefon_mel_-26dB"      # büyük, yeniden üretilebilir (depoda yok)

PHONE_LEVEL_DB = -26.0
STOP_DROP_POINTS = 1.5                 # oylama ortalaması eşitlemesiz resmi sonuca göre bundan fazla düşerse dur
VALIDATION_SPLIT = 0.1
FOLDS = list(range(1, 11))
METRICS = (("single", "Tek pencere"), ("voting", "Pencere oylaması"), ("window", "Pencere bazında"))


def meta_of(fold):
    with np.load(MEL_DIR / f"fold{fold}.npz") as z:
        return {k: z[k] for k in ("y_clip", "clip_idx", "fsid", "names", "counts", "start_sample")}


def chunked_rms(W, n=2000):
    return np.concatenate([ra.window_rms(np.asarray(W[i:i + n])) for i in range(0, len(W), n)])


def low_level(x):
    """Telefon düzeyi: -26 dB, sonra 16 bit'e yuvarlama."""
    return ra.quantize_pcm16(np.asarray(x, dtype=np.float64) * 10 ** (PHONE_LEVEL_DB / 20))


# ---------------------------------------------------------------------------
def cmd_targets(_):
    metas = {f: meta_of(f) for f in FOLDS}
    rms = {f: chunked_rms(np.load(WAVE_DIR / f"fold{f}_W.npy", mmap_mode="r")) for f in FOLDS}
    res = {"tanim": "katın eğitim pencerelerinin (özgün pencereler; doğrulama kaynakları ve test katı hariç) RMS medyanı",
           "rms_floor": ra.RMS_FLOOR, "target_rms": {}, "train_windows": {}}
    for t in FOLDS:
        tf = [f for f in FOLDS if f != t]
        y = np.concatenate([metas[f]["y_clip"][metas[f]["clip_idx"]] for f in tf])
        s = np.concatenate([metas[f]["fsid"][metas[f]["clip_idx"]] for f in tf])
        val, _ = base.group_val_split(s, y, 10, np.random.default_rng(base.SEED_BASE + t), VALIDATION_SPLIT)
        with np.load(SERVER_DIR / f"fold{t}_probs.npz") as z:                      # ayrım resmi koşununkiyle aynı mı
            assert np.array_equal(z["val_window_fsid"], s[val]) and np.array_equal(z["val_window_label"], y[val])
        r = np.concatenate([rms[f] for f in tf])[~val]
        res["target_rms"][str(t)] = round(float(np.median(r)), 6)
        res["train_windows"][str(t)] = int(len(r))
    OUT.mkdir(exist_ok=True)
    (OUT / "hedef_rms.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))


def targets():
    return {int(k): v for k, v in json.loads((OUT / "hedef_rms.json").read_text(encoding="utf-8"))["target_rms"].items()}


def save_fold(cond, fold, pw, pc, meta, class_names, extra):
    d = OUT / cond
    d.mkdir(parents=True, exist_ok=True)
    res = base.evaluate(pw, pc, meta, class_names)
    res.update({"test_fold": fold, "condition": cond, "test_samples": int(len(meta["y_clip"])), "test_windows": int(len(pw)), **extra})
    np.savez_compressed(d / f"fold{fold}_probs.npz", class_names=np.asarray(class_names),
                        test_window_probs=pw.astype(np.float32), test_window_clip_idx=meta["clip_idx"],
                        test_window_start_sample=meta["start_sample"], test_center_probs=pc.astype(np.float32),
                        test_clip_label=meta["y_clip"], test_clip_fsid=meta["fsid"], test_clip_name=meta["names"])
    (d / f"fold{fold}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")


def cmd_server(args):
    import torch
    import cnn14_server as c
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    dev = torch.device("cuda")
    T = targets()
    checks = {}
    for f in args.folds:
        t0 = time.time()
        meta, W, Wc = c.load_test(f)
        sd_path = SERVER_DIR / "models" / f"fold{f}" / "model_state.pth"
        ref_json = json.loads((SERVER_DIR / f"fold{f}.json").read_text(encoding="utf-8"))
        sha = c.file_digest(sd_path, "sha256")
        assert sha == ref_json["model_state_sha256"], "ağırlık dosyası resmi koşununki değil"
        model = c.Cnn14(10)
        model.load_state_dict(torch.load(sd_path, map_location="cpu", weights_only=True), strict=True)
        model.to(dev).eval()
        # Denetim: eşitlemesiz özgün (float) pencereler saklanan olasılıkları vermeli
        with np.load(SERVER_DIR / f"fold{f}_probs.npz") as z:
            names, ref_w, ref_c = [str(s) for s in z["class_names"]], z["test_window_probs"], z["test_center_probs"]
        dw = float(np.abs(c.predict(model, W, dev) - ref_w).max())
        dc = float(np.abs(c.predict(model, Wc, dev) - ref_c).max())
        checks[f] = {"max_abs_diff_window_probs": dw, "max_abs_diff_center_probs": dc}
        print(f"[fold {f}] denetim: saklanan olasılıklarla en büyük fark pencere {dw:.1e}, orta pencere {dc:.1e}", flush=True)
        if max(dw, dc) > 1e-3:
            raise SystemExit("saklanan olasılıklar yeniden üretilemedi; durduruldu")
        if args.check_only:
            continue
        q, qc = ra.to_float(ra.quantize_pcm16(W)), ra.to_float(ra.quantize_pcm16(Wc))
        l, lc = ra.to_float(low_level(W)), ra.to_float(low_level(Wc))
        del W, Wc
        for cond, xw, xc, eq in (("esitlemeli_ozgun", q, qc, True), ("esitlemeli_-26dB", l, lc, True),
                                 ("esitlemesiz_-26dB", l, lc, False)):
            r = ra.window_rms(xw)
            if eq:
                xw, xc = ra.rms_normalize(xw, T[f])[0], ra.rms_normalize(xc, T[f])[0]
            pw, pc = c.predict(model, xw, dev), c.predict(model, xc, dev)
            assert np.isfinite(pw).all() and np.isfinite(pc).all()
            save_fold(cond, f, pw, pc, meta, names, {
                "model_state_sha256": sha, "rms_equalized": eq, "target_rms": T[f] if eq else None,
                "rms_floor": ra.RMS_FLOOR if eq else None, "input_window_rms_median": float(np.median(r)),
                "windows_below_rms_floor": int((r < ra.RMS_FLOOR).sum())})
        print(f"[fold {f}] bitti, {time.time() - t0:.0f} sn", flush=True)
    if not args.check_only:
        (OUT / "sunucu_denetim.json").write_text(json.dumps(
            {"git": base.git_state(), "environment": c.env_info(), "checks": checks}, indent=2, ensure_ascii=False), encoding="utf-8")


def _phone_mel_fold(f):
    from train import extract_mel_spectrogram
    out = PHONE_MEL_DIR / f"fold{f}.npz"
    d = {}
    for k in ("W", "Wc"):
        W = np.load(WAVE_DIR / f"fold{f}_{k}.npy", mmap_mode="r")
        d[k] = np.stack([np.asarray(extract_mel_spectrogram(ra.to_float(low_level(W[i]))), dtype=np.float32) for i in range(len(W))])
    # Denetim: aynı işlevle özgün düzeyde hesaplanan Mel önbellektekiyle aynı mı (ilk 50 pencere)
    W = np.load(WAVE_DIR / f"fold{f}_W.npy", mmap_mode="r")
    with np.load(MEL_DIR / f"fold{f}.npz") as z:
        ref = z["X"][:50]
    diff = max(float(np.abs(np.asarray(extract_mel_spectrogram(np.asarray(W[i])), dtype=np.float32) - ref[i]).max()) for i in range(50))
    np.savez(out, X=d["W"], Xc=d["Wc"])
    return f, len(d["W"]), diff


def cmd_phone_mel(args):
    from concurrent.futures import ProcessPoolExecutor
    PHONE_MEL_DIR.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(10, len(args.folds))) as ex:
        for f, n, diff in ex.map(_phone_mel_fold, args.folds):
            print(f"[fold {f}] {n} pencere | özgün düzey Mel denetimi, en büyük fark {diff}", flush=True)
            if diff != 0.0:
                raise SystemExit("Mel önbelleği yeniden üretilemedi")


def cmd_phone(args):
    import tensorflow as tf
    checks = {}
    for f in args.folds:
        t0 = time.time()
        mdir = PHONE_DIR / "models" / f"fold{f}"
        nrm = json.loads((mdir / "norm_params.json").read_text(encoding="utf-8"))
        lo, hi = float(nrm["x_min"]), float(nrm["x_max"])
        norm = lambda a: ((a - lo) / (hi - lo)).astype(np.float32)[..., None]        # noqa: E731
        meta = meta_of(f)
        with np.load(PHONE_DIR / f"fold{f}_probs.npz") as z:
            names, ref_w, ref_c = [str(s) for s in z["class_names"]], z["test_window_probs"], z["test_center_probs"]
        with np.load(MEL_DIR / f"fold{f}.npz") as z:
            X, Xc = z["X"], z["Xc"]
        model = _build_phone_model(tf, X.shape[1:] + (1,))
        model.load_weights(mdir / "model.weights.h5")
        dw = float(np.abs(model.predict(norm(X), batch_size=256, verbose=0) - ref_w).max())
        dc = float(np.abs(model.predict(norm(Xc), batch_size=256, verbose=0) - ref_c).max())
        checks[f] = {"max_abs_diff_window_probs": dw, "max_abs_diff_center_probs": dc}
        if max(dw, dc) > 1e-3:
            raise SystemExit(f"[fold {f}] telefon modelinin saklanan olasılıkları yeniden üretilemedi ({dw}, {dc})")
        with np.load(PHONE_MEL_DIR / f"fold{f}.npz") as z:
            pw = model.predict(norm(z["X"]), batch_size=256, verbose=0)
            pc = model.predict(norm(z["Xc"]), batch_size=256, verbose=0)
        save_fold("telefon_-26dB", f, pw, pc, meta, names, {"model": "telefon modeli (Keras, float)"})
        print(f"[fold {f}] denetim: en büyük fark {max(dw, dc):.1e} | {time.time() - t0:.0f} sn", flush=True)
    (OUT / "telefon_denetim.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")


def _build_phone_model(tf, input_shape):
    """train.build_model; train.py librosa içe aktarır ve Python 3.12 ortamında librosa bozuktur. librosa burada
    kullanılmadığı için yerine boş bir modül konur (Mel, phone-mel adımında Python 3.9 ile çıkarıldı)."""
    import types
    sys.modules.setdefault("librosa", types.ModuleType("librosa"))
    from train import build_model
    return build_model(input_shape, 10)


# ---------------------------------------------------------------------------
def cmd_report(_):
    import analyze_server_10fold as an
    runs = {"telefon": PHONE_DIR, "cnn14_resmi": SERVER_DIR, "telefon_-26dB": OUT / "telefon_-26dB",
            **{k: OUT / k for k in ("esitlemeli_ozgun", "esitlemeli_-26dB", "esitlemesiz_-26dB")}}
    R = {k: {f: an.load_fold(d, f) for f in FOLDS} for k, d in runs.items()}
    for k in runs:                                                    # aynı kayıtlar, etiketler, pencere düzeni
        for f in FOLDS:
            bad = [c for c, ok in an.consistency(R["telefon"][f], R[k][f]).items() if not ok]
            assert not bad, (k, f, bad)
    names = [str(s) for s in np.load(SERVER_DIR / "fold1_probs.npz")["class_names"]]
    acc = {k: {m: [R[k][f]["acc"][m] for f in FOLDS] for m, _ in METRICS} for k in runs}
    ms = {k: {m: base.mean_std(acc[k][m]) for m, _ in METRICS} for k in runs}
    drop = 100 * (ms["cnn14_resmi"]["voting"][0] - ms["esitlemeli_ozgun"]["voting"][0])
    stop = bool(drop > STOP_DROP_POINTS)
    pairs = (("esitlemeli_ozgun", "telefon", "Özgün düzey: CNN14 + eşitleme − telefon"),
             ("esitlemeli_-26dB", "telefon_-26dB", "−26 dB: CNN14 + eşitleme − telefon (aynı −26 dB girdi)"),
             ("esitlemeli_-26dB", "telefon", "−26 dB CNN14 + eşitleme − telefon, özgün düzey"),
             ("esitlemeli_ozgun", "cnn14_resmi", "Özgün düzey: eşitlemeli − eşitlemesiz CNN14"),
             ("esitlemeli_-26dB", "esitlemeli_ozgun", "Eşitlemeli CNN14: −26 dB − özgün düzey"),
             ("esitlemeli_-26dB", "esitlemesiz_-26dB", "−26 dB: eşitlemeli − eşitlemesiz CNN14"),
             ("telefon_-26dB", "telefon", "Telefon modeli: −26 dB − özgün düzey"))
    paired = {f"{a} - {b}": {"title": t, **{m: base.paired_diff(acc[a][m], acc[b][m]) for m, _ in METRICS}} for a, b, t in pairs}
    y = np.concatenate([R["telefon"][f]["y"] for f in FOLDS])
    pcls = {k: {m: base.per_class_metrics(y, np.concatenate([R[k][f]["pred"][m] for f in FOLDS]), names)
                for m in ("voting", "single")} for k in runs}
    below = {k: [R[k][f]["json"]["windows_below_rms_floor"] for f in FOLDS] for k in ("esitlemeli_ozgun", "esitlemeli_-26dB")}
    tr = targets()
    report = {"stop_rule": {"official_voting": ms["cnn14_resmi"]["voting"][0], "equalized_voting": ms["esitlemeli_ozgun"]["voting"][0],
                            "drop_points": round(drop, 4), "limit_points": STOP_DROP_POINTS, "stop": stop},
              "target_rms": tr, "rms_floor": ra.RMS_FLOOR, "mean_std": ms, "per_fold": acc, "paired": paired,
              "per_class": pcls, "windows_below_rms_floor": below}
    (OUT / "karsilastirma.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    cols = list(runs)
    L = ["fold,metric," + ",".join(cols)]
    L += [f"{f},{m}," + ",".join(f"{acc[k][m][i]:.4f}" for k in cols) for m, _ in METRICS for i, f in enumerate(FOLDS)]
    (OUT / "kat_bazinda.csv").write_text("\n".join(L) + "\n", encoding="utf-8")
    L = ["metric,class,support," + ",".join(f"{k}_{s}" for k in cols for s in ("recall", "precision", "f1"))]
    L += [f"{m},{c},{pcls['telefon'][m][c]['support']}," + ",".join(str(pcls[k][m][c][s]) for k in cols for s in ("recall", "precision", "f1"))
          for m in ("voting", "single") for c in names]
    (OUT / "sinif_bazinda.csv").write_text("\n".join(L) + "\n", encoding="utf-8")

    p = lambda x: f"{100 * x:.2f}"                                    # noqa: E731
    label = {"telefon": "Telefon modeli, özgün düzey (resmi)", "telefon_-26dB": "Telefon modeli, −26 dB",
             "cnn14_resmi": "CNN14 eşitlemesiz, özgün düzey (resmi)", "esitlemeli_ozgun": "CNN14 + RMS eşitleme, özgün düzey",
             "esitlemeli_-26dB": "CNN14 + RMS eşitleme, −26 dB", "esitlemesiz_-26dB": "CNN14 eşitlemesiz, −26 dB"}
    order = ["telefon", "telefon_-26dB", "cnn14_resmi", "esitlemeli_ozgun", "esitlemeli_-26dB", "esitlemesiz_-26dB"]
    M = ["# CNN14, pencere başına RMS eşitlemeyle 10 kat (saklanan ağırlıklar, eğitim yok)", "",
         "Yöntem: `on_egitimli_denemeleri_server/ON_KAYIT.md`, \"Pencere başına RMS eşitleme\". Doğruluklar %, ort. ± std (n − 1).", "",
         f"**Durma kuralı:** özgün düzeyde oylama {p(ms['cnn14_resmi']['voting'][0])} → {p(ms['esitlemeli_ozgun']['voting'][0])}; "
         f"düşüş {drop:.2f} puan (sınır {STOP_DROP_POINTS}). " + ("**Sınır aşıldı: DUR.**" if stop else "Sınır aşılmadı."), "",
         "| Koşul | " + " | ".join(t for _, t in METRICS) + " |", "|---|---|---|---|"]
    M += [f"| {label[k]} | " + " | ".join(f"{p(ms[k][m][0])} ± {p(ms[k][m][1])}" for m, _ in METRICS) + " |" for k in order]
    M += ["", "## Kat bazında eşli farklar (puan; %95 aralık, t dağılımı, 9 serbestlik derecesi)", "",
          "| Karşılaştırma | Ölçüt | Ortalama fark | %95 aralık | İyileşen / kötüleşen kat |", "|---|---|---|---|---|"]
    for a, b, t in pairs:
        for m, mt in METRICS:
            d = paired[f"{a} - {b}"][m]
            M.append(f"| {t} | {mt} | {d['mean_diff']:+.2f} | {d['ci95'][0]:+.2f} ; {d['ci95'][1]:+.2f} | {d['folds_improved']} / {d['folds_worse']} |")
    for m, mt in (("voting", "pencere oylaması"), ("single", "tek pencere")):
        M += ["", f"## Kat bazında: {mt}", "", "| Kat | Hedef RMS | " + " | ".join(label[k] for k in order) + " |", "|---|" + "---|" * (len(order) + 1)]
        M += [f"| {f} | {tr[f]:.4f} | " + " | ".join(p(acc[k][m][i]) for k in order) + " |" for i, f in enumerate(FOLDS)]
    for m, mt in (("voting", "pencere oylaması"), ("single", "tek pencere")):
        for s, st in (("recall", "duyarlılık"), ("f1", "F1")):
            M += ["", f"## Sınıf bazında {st}: {mt} (10 katın 8732 kaydı havuzlanmış)", "",
                  "| Sınıf | Kayıt | " + " | ".join(label[k] for k in order) + " |", "|---|" + "---|" * (len(order) + 1)]
            M += [f"| {c} | {pcls['telefon'][m][c]['support']} | " + " | ".join(p(pcls[k][m][c][s]) for k in order) + " |" for c in names]
    M += ["", f"RMS alt sınırının (0,0003) altında kalan pencere: özgün düzeyde {sum(below['esitlemeli_ozgun'])}, "
          f"−26 dB'de {sum(below['esitlemeli_-26dB'])} / {sum(len(R['telefon'][f]['clip_idx']) for f in FOLDS)}. "
          "Uygulamada bu pencereler sessizlik kapısında elenir; burada tabloya dahildir."]
    (OUT / "karsilastirma.md").write_text("\n".join(M) + "\n", encoding="utf-8")
    print("\n".join(M[:40]))
    print("\nDURMA KURALI:", "DUR" if stop else "devam", f"(düşüş {drop:.3f} puan)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["targets", "server", "phone-mel", "phone", "report"])
    ap.add_argument("--folds", type=int, nargs="*", default=FOLDS)
    ap.add_argument("--check-only", action="store_true", help="(server) yalnızca saklanan olasılıkların yeniden üretilmesini denetle")
    a = ap.parse_args()
    {"targets": cmd_targets, "server": cmd_server, "phone-mel": cmd_phone_mel, "phone": cmd_phone, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    main()
