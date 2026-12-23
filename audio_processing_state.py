"""Bilgisayarın varsayılan ses çıkışında etkin ses işleme: yalnızca okur, hiçbir ayarı değiştirmez.

    python audio_processing_state.py            # JSON olarak yazdırır

run_measurement.py her ölçümde bunu run.json dosyasına "playback_processing" alanı olarak yazar.

Okunanlar
    aygıt                 varsayılan çıkışın adı ve uç nokta kimliği (WinRT)
    Windows geliştirmeleri uç noktanın FxProperties anahtarı: Disable_SysFx bayrağı ve kurulu ses işleme nesneleri (APO)
                          zinciri (akış / kip / uç nokta etkileri), her birinin adı ve DLL'i
    uzamsal ses           etkin biçim (WinRT; sıfır GUID = kapalı)
    Dolby                 HKLM\\SOFTWARE\\Dolby\\DAX DolbyEnable, C:\\ProgramData\\Dolby\\DAX3\\Runtime.xml (seçili profil, kişisel ayarlar)
    Realtek ve diğerleri  kurulu uygulama paketleri ve çalışan hizmetler
    parmak izi            FxProperties değerlerinin ve Dolby dosyasının SHA-256'sı: iki ölçüm arasında ayar değişti mi

Üreticiye özgü APO parametrelerinin (Realtek, intelliGo) anlamı belgelenmemiş; yorumlanmaz, yalnızca parmak izine girer.
Ayar olmayan, ses çalınırken kendiliğinden değişen değerler (VOLATILE) parmak izine girmez, ayrıca yazılır. changed()
iki okuma arasında hangi değerlerin değiştiğini adlarıyla verir; böylece yeni bir oynak değer çıkarsa tanınabilir.
"""
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RENDER = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"
FX = "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d}"
ROLES = {"1": "akış öncesi (LFX)", "2": "karışım sonrası (GFX)", "5": "akış (SFX)", "6": "kip (MFX)", "7": "uç nokta (EFX)",
         "13": "akış, bileşik (SFX)", "14": "kip, bileşik (MFX)", "15": "uç nokta, bileşik (EFX)",
         "17": "yük boşaltmalı akış (SFX)", "18": "yük boşaltmalı kip (MFX)", "19": "yük boşaltmalı akış, bileşik (SFX)",
         "20": "yük boşaltmalı kip, bileşik (MFX)"}
DISABLE_SYSFX = "{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},5"
NAME, DEVICE = "{a45c254e-df1c-4efd-8020-67d146a850e0},2", "{b3f8fa53-0004-438e-9003-51a46e139bfc},6"
DOLBY_XML = Path(r"C:\ProgramData\Dolby\DAX3\Runtime.xml")
# Ayar değil, durum: ses akışı etkinken 2, akış bittikten birkaç saniye sonra 0 (19 Aralık 2026'da gözlendi; anlamı belgelenmemiş).
VOLATILE = {"{00123682-6ad4-4737-98cc-6092e12453cc},0"}
PS = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$o = [ordered]@{}
try {
  $null = [Windows.Media.Devices.MediaDevice, Windows.Media.Devices, ContentType = WindowsRuntime]
  $null = [Windows.Media.Audio.SpatialAudioDeviceConfiguration, Windows.Media.Audio, ContentType = WindowsRuntime]
  $did = [Windows.Media.Devices.MediaDevice]::GetDefaultAudioRenderId([Windows.Media.Devices.AudioDeviceRole]::Default)
  $o.default_render_id = $did
  $c = [Windows.Media.Audio.SpatialAudioDeviceConfiguration]::GetForDeviceId($did)
  $o.spatial_supported = $c.IsSpatialAudioSupported
  $o.spatial_active_format = "$($c.ActiveSpatialAudioFormat)"
} catch { $o.error = "$($_.Exception.Message)" }
$o.packages = @(Get-AppxPackage | Where-Object { $_.Name -match 'Dolby|Realtek|Nahimic|DTS|Waves|Sonic' } | ForEach-Object { "$($_.Name) $($_.Version)" })
$o.services = @(Get-Service | Where-Object { $_.Name -match 'Dolby|Rtk|Realtek|Nahimic|DTS|Waves|DAX|Igo' } | ForEach-Object { "$($_.Name): $($_.Status)" })
$o | ConvertTo-Json -Compress
"""


def _values(path: str, root=None):
    """Anahtarın değerleri ve son yazılma zamanı (yerel saat); anahtar yoksa (None, None)."""
    import winreg
    try:
        with winreg.OpenKey(root or winreg.HKEY_LOCAL_MACHINE, path) as k:
            n_sub, n_val, ft = winreg.QueryInfoKey(k)
            vals = {}
            for i in range(n_val):
                name, v, _ = winreg.EnumValue(k, i)
                vals[name] = v
            t = dt.datetime(1601, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(microseconds=ft // 10)
            return vals, t.astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except OSError:
        return None, None


def _apo(clsid: str) -> dict:
    name, _ = _values(rf"SOFTWARE\Classes\CLSID\{clsid}")
    dll, _ = _values(rf"SOFTWARE\Classes\CLSID\{clsid}\InprocServer32")
    path = (dll or {}).get("", "")
    return {"clsid": clsid, "name": (name or {}).get("", "") or "?", "dll": Path(path).name if path else "?"}


def _printable(v):
    if isinstance(v, bytes):
        return "bin:" + hashlib.sha256(v).hexdigest()[:16]
    return "; ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)


def _dolby() -> dict:
    out = {}
    vals, _ = _values(r"SOFTWARE\Dolby\DAX")
    out["installed"] = vals is not None
    if vals is not None:
        out["enabled"] = vals.get("DolbyEnable")
    if DOLBY_XML.exists():
        raw = DOLBY_XML.read_bytes()
        out["runtime_xml_modified"] = dt.datetime.fromtimestamp(DOLBY_XML.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        out["runtime_xml_sha256"] = hashlib.sha256(raw).hexdigest()
        try:
            root = ET.fromstring(raw)
            sel = root.find("SelectedMainProfile")
            out["selected_profile"] = sel.get("value") if sel is not None else None
            out["personalize_settings"] = {s.get("Name"): s.get("Value") for s in root.iter("Setting") if s.get("Name") != "VisualizerEnabled"}
        except ET.ParseError as exc:
            out["runtime_xml_error"] = str(exc)
    return out


def state() -> dict:
    """Varsayılan çıkış aygıtındaki ses işleme. Okunamayan kısımlar "okunamadı" diye işaretlenir; istisna atmaz."""
    res = {"read_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "method": "kayıt defteri (MMDevices FxProperties, Dolby), WinRT (varsayılan çıkış, uzamsal ses), Get-AppxPackage, Get-Service; salt okunur"}
    if sys.platform != "win32":
        return {**res, "error": "yalnızca Windows"}
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS], capture_output=True, timeout=60)
        ps = json.loads(p.stdout.decode("utf-8", "replace").strip() or "{}")
    except Exception as exc:                                           # noqa: BLE001
        ps = {"error": str(exc)}
    m = re.search(r"\}\.(\{[0-9A-Fa-f-]{36}\})", ps.get("default_render_id", ""))
    res["packages"], res["services"] = ps.get("packages", "okunamadı"), ps.get("services", "okunamadı")
    fmt = ps.get("spatial_active_format")
    res["spatial_sound"] = {"supported": ps.get("spatial_supported"), "active_format": fmt,
                            "state": "okunamadı" if fmt is None else ("kapalı" if set(fmt.strip("{}")) <= set("0-") else "açık")}
    if ps.get("error"):
        res["winrt_error"] = ps["error"]
    if not m:
        return {**res, "endpoint": "okunamadı", "windows_enhancements": "okunamadı"}
    ep = m.group(1)
    props, _ = _values(rf"{RENDER}\{ep}\Properties")
    fx, fx_time = _values(rf"{RENDER}\{ep}\FxProperties")
    res["endpoint"] = {"id": ep, "name": (props or {}).get(NAME), "device": (props or {}).get(DEVICE)}
    if fx is None:
        res["windows_enhancements"] = {"state": "ses işleme nesnesi kurulu değil (FxProperties yok)", "apo_chain": []}
    else:
        chain = []
        for key, v in sorted(fx.items()):
            if key.lower().startswith(FX + ",") and key.split(",")[1] in ROLES:
                for clsid in re.findall(r"\{[0-9A-Fa-f-]{36}\}", _printable(v)):
                    if set(clsid.strip("{}")) > set("0-"):
                        chain.append({"stage": ROLES[key.split(",")[1]], **_apo(clsid)})
        flag = fx.get(DISABLE_SYSFX)
        res["windows_enhancements"] = {
            "state": "kapalı" if flag == 1 else ("açık (aygıt varsayılanı)" if chain else "açık, ama kurulu ses işleme nesnesi yok"),
            "disable_sysfx_flag": flag, "apo_chain": chain, "fx_properties_last_write": fx_time,
            "fx_properties_sha256": hashlib.sha256("\n".join(f"{k}={_printable(v)}" for k, v in sorted(fx.items())
                                                             if k.lower() not in VOLATILE).encode("utf-8")).hexdigest(),
            "fx_property_count": len(fx),
            "volatile_values": {k: _printable(v) for k, v in sorted(fx.items()) if k.lower() in VOLATILE},
            "fingerprint_excludes": sorted(VOLATILE)}
        res["_fx_values"] = {k: _printable(v) for k, v in fx.items() if k.lower() not in VOLATILE}
    res["dolby"] = _dolby()
    vendors = sorted({a["name"].split()[0] for a in (res["windows_enhancements"].get("apo_chain") or []) if a["name"] != "?"})
    res["summary"] = (f"Windows geliştirmeleri {res['windows_enhancements']['state']}"
                      + (f"; zincirde {', '.join(vendors)}" if vendors else "")
                      + f"; uzamsal ses {res['spatial_sound']['state']}"
                      + ("; Dolby " + ("etkin" if res["dolby"].get("enabled") == 1 else "kapalı")
                         + (f", profil {res['dolby']['selected_profile']}" if res["dolby"].get("selected_profile") else "") if res["dolby"].get("installed") else ""))
    return res


def changed(before: dict, after: dict) -> list[str]:
    """İki okuma arasında değişenler (boş liste: aynı). Oynak değerler sayılmaz."""
    out = []
    pick = {"çıkış aygıtı": lambda q: (q.get("endpoint") or {}).get("id") if isinstance(q.get("endpoint"), dict) else q.get("endpoint"),
            "uzamsal ses": lambda q: (q.get("spatial_sound") or {}).get("active_format"),
            "Dolby etkin": lambda q: (q.get("dolby") or {}).get("enabled"),
            "Dolby ayar dosyası": lambda q: (q.get("dolby") or {}).get("runtime_xml_sha256"),
            "geliştirme bayrağı": lambda q: (q.get("windows_enhancements") or {}).get("disable_sysfx_flag")
            if isinstance(q.get("windows_enhancements"), dict) else q.get("windows_enhancements")}
    out += [name for name, f in pick.items() if f(before) != f(after)]
    x, y = before.get("_fx_values") or {}, after.get("_fx_values") or {}
    out += [f"FxProperties {k}" for k in sorted(set(x) | set(y)) if x.get(k) != y.get(k)]
    return out


def public(st: dict) -> dict:
    """run.json'a yazılacak hali (karşılaştırma için tutulan ham değerler çıkarılır)."""
    return {k: v for k, v in st.items() if not k.startswith("_")}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(public(state()), ensure_ascii=False, indent=2))
