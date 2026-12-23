"""İki telefonun aynı kalibrasyon sesini aynı konumda kaydetmesinin karşılaştırması: alçak frekans kaybı telefona mı, düzeneğe mi ait?

    python compare_calibrations.py <A klasörü> <B klasörü> [--names "Redmi 13C" "İkinci telefon"] [--out KLASOR]

Her klasör bir kalibrasyon kaydıdır (run_measurement.py --calibration); analizi yoksa analyze_calibration.py çalıştırılır.
A, ölçümlerin yapıldığı telefondur.

Kayıt (ölçüm günü, aynı hoparlör, aynı ses düzeyi, masada işaretli aynı yer; telefonlar sırayla):
    python server.py --dump-dir ham_ses
    python run_measurement.py --scenario telefon_karsilastirma --mode cloud --calibration --dump-dir ham_ses \\
        --volume 70 --position "<konum>" --serial <A'nın adb seri numarası>
    (telefonu değiştir, aynı yere koy)
    python run_measurement.py ... --serial <B'nin adb seri numarası>
    python compare_calibrations.py olcum_loglari/<tarih>_telefon_karsilastirma/cloud_<A> olcum_loglari/<tarih>_telefon_karsilastirma/cloud_<B>

Yöntem
    Her kaydın frekans yanıtı (iki süpürmenin ortalaması, 1/6 oktav) kendi 500-4000 Hz ortalamasına göre alınır; böylece
    telefonların duyarlılık farkı düşer. İki göreli yanıtın farkında hoparlör ve oda ortaktır ve birbirini götürür;
    geriye telefonlar arasındaki fark kalır. Karşılaştırma yalnızca iki kayıtta da gürültünün üstünde kalan
    frekanslarda yapılır.
Karar (350 Hz altındaki ortalama fark, A - B)
    |fark| <= 3 dB      telefonlar aynı: kayıp A'ya özgü değil (düzeneğe ait ya da iki telefonda ortak)
    fark <= -6 dB       A daha zayıf: kaybın en az bu kadarı A'nın kayıt zincirine ait
    fark >= +6 dB       B daha zayıf
    arası               belirsiz
    Eşikler, incelenen kaybın büyüklüğüne (13-16 dB) ve süpürme yinelemesindeki farka (yaklaşık 1 dB) göre seçildi.
Sınırlar
    İki telefonun mikrofonu aynı noktada olamaz; 350 Hz altında (dalga boyu 1 m'den uzun) birkaç santimlik fark önemsizdir,
    yüksek frekanslardaki fark ise konumdan da gelebilir. B'de de görülen kayıp düzeneğe mi yoksa iki telefona birden mi ait,
    bu karşılaştırma ayıramaz.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
LOW_HZ = 354.0
REF_BAND = (500.0, 4000.0)
SAME_DB, DIFF_DB = 3.0, 6.0
BAND_EDGES = [0, 177, 250, 354, 500, 707, 1000, 1414, 2000, 2828, 4000, 5657, 8000]


def tr(v, nd: int = 1, sign: bool = False) -> str:
    """Türkçe sayı yazımı: ondalık virgül, eksi işareti."""
    return "–" if v is None else f"{v + 0.0:{'+' if sign else ''}.{nd}f}".replace(".", ",").replace("-", "−")


def load(folder: Path) -> dict:
    k = folder / "kalibrasyon" / "kalibrasyon.json"
    if not k.exists():
        subprocess.run([sys.executable, "-W", "ignore", str(BASE / "analyze_calibration.py"), str(folder)], check=True, stdout=subprocess.DEVNULL)
    cal = json.loads(k.read_text(encoding="utf-8"))
    run = json.loads((folder / "run.json").read_text(encoding="utf-8")) if (folder / "run.json").exists() else {}
    prog = json.loads(next(folder.glob("program_*.json")).read_text(encoding="utf-8"))
    grid = np.array(cal["response"]["grid_hz"], float)
    sw = np.array([[np.nan if v is None else v for v in s] for s in cal["response"]["sweep_gain_db"]], float)
    valid = np.isfinite(sw).all(axis=0) if len(sw) else np.zeros(len(grid), bool)
    g = np.where(valid, sw.mean(axis=0), np.nan) if len(sw) else np.full(len(grid), np.nan)
    inref = (grid >= REF_BAND[0]) & (grid < REF_BAND[1]) & valid
    ref = float(g[inref].mean()) if inref.any() else np.nan
    dev = run.get("device", {})
    proc = run.get("playback_processing") or {}
    return {"folder": str(folder), "grid": grid, "valid": valid, "rel": g - ref, "ref_gain_db": ref,
            "repeat_db": np.abs(sw[0] - sw[1]) if len(sw) == 2 else np.full(len(grid), np.nan),
            "device": dev.get("market_name") or dev.get("model") or "?", "serial": dev.get("adb_serial"),
            "setup": {"signal_sha256": prog.get("audio_sha256"), "position": prog.get("position"),
                      "windows_volume": (prog.get("volume") or {}).get("percent"), "speaker": prog.get("speaker"),
                      "playback_device": (prog.get("playback") or {}).get("device"),
                      "processing_fingerprint": (proc.get("windows_enhancements") or {}).get("fx_properties_sha256")
                      if isinstance(proc.get("windows_enhancements"), dict) else None,
                      "dolby": [(proc.get("dolby") or {}).get("enabled"), (proc.get("dolby") or {}).get("runtime_xml_sha256")]},
            "started": (prog.get("playback") or {}).get("start_ms"),
            "audio_source": (run.get("audio") or {}).get("summary") or (run.get("audio") or {}).get("requested_source"),
            "unprocessed_supported": (run.get("audio") or {}).get("device_declares_unprocessed_support"),
            "lag_ms": cal["lag"]["total_ms"], "slope": cal["linearity"]["slope_db_per_db"], "ambient_dbfs": cal["linearity"]["ambient_dbfs"],
            "reference_dbfs": [r.get("log_window_dbfs") for r in cal.get("reference_noise", [])], "warnings": cal.get("warnings", [])}


def bands(grid, rel, valid):
    out = []
    for lo, hi in zip(BAND_EDGES[:-1], BAND_EDGES[1:]):
        m = (grid >= lo) & (grid < hi) & valid
        out.append(round(float(10 * np.log10(np.mean(10 ** (rel[m] / 10)))), 1) if m.sum() >= 1 else None)
    return out


def compare(A: dict, B: dict) -> dict:
    grid = A["grid"]
    both = A["valid"] & B["valid"]
    d = A["rel"] - B["rel"]
    low = both & (grid < LOW_HZ)
    res = {"a": {"folder": A["folder"], "device": A["device"], "serial": A["serial"]}, "b": {"folder": B["folder"], "device": B["device"], "serial": B["serial"]},
           "grid_hz": [round(float(g), 1) for g in grid],
           "relative_a_db": [None if not v else round(float(x), 2) for x, v in zip(A["rel"], A["valid"])],
           "relative_b_db": [None if not v else round(float(x), 2) for x, v in zip(B["rel"], B["valid"])],
           "difference_a_minus_b_db": [None if not v else round(float(x), 2) for x, v in zip(d, both)],
           "bands": {"edges_hz": BAND_EDGES, "a_db": bands(grid, A["rel"], A["valid"]), "b_db": bands(grid, B["rel"], B["valid"])}}
    res["bands"]["difference_db"] = [None if a is None or b is None else round(a - b, 1) for a, b in zip(res["bands"]["a_db"], res["bands"]["b_db"])]
    # Düzenek aynı mı
    same, diffs = True, []
    for key, label in (("signal_sha256", "kalibrasyon sinyali"), ("position", "konum metni"), ("windows_volume", "Windows ses düzeyi"),
                       ("speaker", "hoparlör"), ("playback_device", "çıkış aygıtı"), ("processing_fingerprint", "bilgisayarın ses işleme ayarları"),
                       ("dolby", "Dolby ayarları")):
        if A["setup"][key] != B["setup"][key]:
            same = False
            diffs.append(label)
    gap = None if A["started"] is None or B["started"] is None else round(abs(A["started"] - B["started"]) / 60000.0, 1)
    res["setup"] = {"same": same, "different": diffs, "minutes_between_recordings": gap, "a": A["setup"], "b": B["setup"]}
    warnings = [f"düzenek iki kayıtta aynı değil: {', '.join(diffs)}"] if diffs else []
    warnings += [f"A kaydı: {w}" for w in A["warnings"]] + [f"B kaydı: {w}" for w in B["warnings"]]
    if A["device"] == B["device"] and A["serial"] == B["serial"]:
        warnings.append("iki kayıt aynı telefondan görünüyor")
    # 350 Hz altı
    n_low = int(low.sum())
    low_res = {"points": n_low, "lowest_common_hz": round(float(grid[low].min())) if n_low else None}
    if n_low >= 3:
        rep = float(np.nanmax([np.nanpercentile(A["repeat_db"][low], 95), np.nanpercentile(B["repeat_db"][low], 95)]))
        low_res.update({"mean_difference_a_minus_b_db": round(float(d[low].mean()), 2), "min_db": round(float(d[low].min()), 2),
                        "max_db": round(float(d[low].max()), 2), "a_relative_db": round(float(A["rel"][low].mean()), 2),
                        "b_relative_db": round(float(B["rel"][low].mean()), 2), "sweep_repeat_p95_db": round(rep, 2)})
        m = low_res["mean_difference_a_minus_b_db"]
        if abs(m) <= SAME_DB:
            verdict = "ayni"
            text = (f"İki telefon 350 Hz altını aynı oranda kaydediyor (fark {tr(m, sign=True)} dB). Kayıp A telefonuna özgü değil: düzeneğe "
                    f"(hoparlör, oda, konum) ait ya da iki telefonda ortak.")
        elif m <= -DIFF_DB:
            verdict = "a_zayif"
            text = (f"A telefonu 350 Hz altını B'ye göre {tr(-m)} dB zayıf kaydediyor: kaybın en az bu kadarı A'nın kayıt zincirine ait. "
                    f"B'de de görülen {tr(-low_res['b_relative_db'])} dB'lik kısım düzeneğe ait ya da iki telefonda ortak.")
        elif m >= DIFF_DB:
            verdict = "b_zayif"
            text = f"B telefonu 350 Hz altını A'ya göre {tr(m)} dB zayıf kaydediyor; A'daki kayıp B'dekinden küçük."
        else:
            verdict = "belirsiz"
            text = f"350 Hz altındaki fark {tr(m, sign=True)} dB: ne aynı ({SAME_DB:g} dB içinde) ne de belirgin biçimde farklı ({DIFF_DB:g} dB ve üstü)."
        if rep > SAME_DB:
            warnings.append(f"350 Hz altında süpürme yinelemesi {tr(rep)} dB oynuyor; karar eşiğine göre gürültülü")
    else:
        verdict = "yapilamadi"
        text = ("350 Hz altında iki kayıtta da gürültünün üstünde kalan en az üç nokta yok; hoparlör bu bölgede yeterince ses vermiyor "
                "ya da düzey düşük. Karşılaştırma yapılamadı.")
    res["low_band"] = {**low_res, "verdict": verdict, "text": text, "rule": {"same_db": SAME_DB, "different_db": DIFF_DB, "below_hz": LOW_HZ}}
    res["other"] = {k: {"a": A[k], "b": B[k]} for k in ("ref_gain_db", "lag_ms", "slope", "ambient_dbfs", "reference_dbfs", "audio_source",
                                                         "unprocessed_supported")}
    res["warnings"] = warnings
    return res


def figure(res, names, out: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import analyze_logs as al
    al.setup_style()
    grid = np.array(res["grid_hz"])
    f = lambda v: np.array([np.nan if q is None else q for q in v], float)   # noqa: E731
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(al.SINGLE_COL_IN * 2.05, 2.4), sharex=True)
    ax.plot(grid, f(res["relative_a_db"]), color=al.PATH_COLORS["edge"], lw=2, label=names[0])
    ax.plot(grid, f(res["relative_b_db"]), color=al.PATH_COLORS["cloud"], lw=2, label=names[1])
    ax.axvline(LOW_HZ, color=al.AXIS, lw=0.8, ls=":")
    ax.set_ylabel("Göreli kazanç (dB)")
    ax.set_title("Yanıt (500–4000 Hz ortalamasına göre)", loc="left")
    ax.legend(loc="lower right")
    bx.axhspan(-SAME_DB, SAME_DB, color=al.GRID, lw=0)
    bx.axhline(0, color=al.AXIS, lw=0.8)
    bx.plot(grid, f(res["difference_a_minus_b_db"]), color=al.INK, lw=1.6)
    bx.axvline(LOW_HZ, color=al.AXIS, lw=0.8, ls=":")
    bx.set_ylabel("Fark (dB)")
    bx.set_title(f"{names[0]} − {names[1]} (gri bant: ±3 dB)", loc="left")
    for a in (ax, bx):
        a.set_xscale("log")
        a.set_xticks([63, 125, 250, 500, 1000, 2000, 4000])
        a.set_xticklabels(["63", "125", "250", "500", "1k", "2k", "4k"])
        a.minorticks_off()
        a.set_xlim(50, 7300)
        a.set_xlabel("Frekans (Hz)")
    fig.tight_layout()
    al.save(fig, out, "fig_telefon_karsilastirma")


def summary(res, names) -> str:
    f = lambda v, u="": "–" if v is None else f"{v + 0.0:g}{u}".replace(".", ",").replace("-", "−")   # noqa: E731
    lb, st, ot = res["low_band"], res["setup"], res["other"]
    L = ["# İki telefonun aynı kalibrasyon sesini kaydetmesi", "",
         f"- A: {names[0]} ({res['a']['serial'] or '?'}) — `{res['a']['folder']}`",
         f"- B: {names[1]} ({res['b']['serial'] or '?'}) — `{res['b']['folder']}`",
         f"- Düzenek iki kayıtta {'aynı' if st['same'] else 'AYNI DEĞİL (' + ', '.join(st['different']) + ')'}; kayıtlar arası "
         f"{f(st['minutes_between_recordings'], ' dk')}; konum: {st['a']['position']}", "",
         "## Sonuç (350 Hz altı)", "", f"**{lb['text']}**", ""]
    if lb["verdict"] != "yapilamadi":
        L += [f"- Ortalama fark (A − B): {tr(lb['mean_difference_a_minus_b_db'], sign=True)} dB ({lb['points']} nokta, {f(lb['lowest_common_hz'], ' Hz')} ve üstü; "
              f"en küçük {tr(lb['min_db'], sign=True)}, en büyük {tr(lb['max_db'], sign=True)})",
              f"- 350 Hz altı, her telefonun kendi 500–4000 Hz ortalamasına göre: A {tr(lb['a_relative_db'])} dB, B {tr(lb['b_relative_db'])} dB",
              f"- Süpürme yinelemesindeki fark (%95): {tr(lb['sweep_repeat_p95_db'])} dB", ""]
    L += ["## Bant bant (500–4000 Hz ortalamasına göre, dB)", "",
          "| Bant (Hz) | " + " | ".join(f"{a}–{b}" for a, b in zip(BAND_EDGES[:-1], BAND_EDGES[1:])) + " |", "|---|" + "---|" * (len(BAND_EDGES) - 1),
          f"| A: {names[0]} | " + " | ".join(tr(v) for v in res["bands"]["a_db"]) + " |",
          f"| B: {names[1]} | " + " | ".join(tr(v) for v in res["bands"]["b_db"]) + " |",
          "| Fark (A − B) | " + " | ".join(tr(v, sign=True) for v in res["bands"]["difference_db"]) + " |", "",
          "Boş hücre: o bantta süpürme en az bir kayıtta gürültünün altında.", "",
          "## Diğer", "", "| | A | B |", "|---|---|---|",
          f"| 500–4000 Hz kazancı (dB) | {tr(ot['ref_gain_db']['a'])} | {tr(ot['ref_gain_db']['b'])} |",
          f"| Gecikme (ms) | {tr(ot['lag_ms']['a'])} | {tr(ot['lag_ms']['b'])} |",
          f"| Düzey doğrusallığı (dB/dB) | {tr(ot['slope']['a'], 2)} | {tr(ot['slope']['b'], 2)} |",
          f"| Ortam gürültüsü (dBFS) | {tr(ot['ambient_dbfs']['a'])} | {tr(ot['ambient_dbfs']['b'])} |",
          f"| Referans gürültü (dBFS) | {'; '.join(tr(v) for v in ot['reference_dbfs']['a'])} | {'; '.join(tr(v) for v in ot['reference_dbfs']['b'])} |",
          f"| UNPROCESSED desteğini bildiriyor | {ot['unprocessed_supported']['a']} | {ot['unprocessed_supported']['b']} |", "",
          "## Uyarılar", ""]
    L += [f"- {w}" for w in res["warnings"]] or ["- yok"]
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a", type=Path, help="ölçümlerin yapıldığı telefonun kalibrasyon kaydı")
    ap.add_argument("b", type=Path, help="ikinci telefonun kalibrasyon kaydı")
    ap.add_argument("--names", nargs=2, help="şekil ve tabloda kullanılacak adlar (varsayılan: cihazın pazar adı)")
    ap.add_argument("--out", type=Path, help="çıktı klasörü (varsayılan: analiz_ciktilari/telefon_karsilastirma)")
    a = ap.parse_args()
    A, B = load(a.a), load(a.b)
    names = a.names or [A["device"], B["device"]]
    if names[0] == names[1]:
        names = [names[0] + " (A)", names[1] + " (B)"]
    res = compare(A, B)
    out = a.out or BASE / "analiz_ciktilari" / "telefon_karsilastirma"
    out.mkdir(parents=True, exist_ok=True)
    (out / "karsilastirma.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    figure(res, names, out)
    md = summary(res, names)
    (out / "ozet.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
