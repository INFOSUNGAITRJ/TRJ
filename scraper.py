import hashlib, json, os, re, shutil, requests
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

TZ_MY = timezone(timedelta(hours=8))
NOW = datetime.now(TZ_MY)
TARIKH_HARI_INI = NOW.strftime("%Y-%m-%d")
MASA_SEMAK = NOW.strftime("%d/%m/%Y %H:%M:%S")
MASA_PENDEK = NOW.strftime("%d/%m %I:%M %p")
MASA_JAM_12 = NOW.strftime("%I:%M %p")

data_lama = {"water_level": {}, "rainfall": {}, "siren": {"jumlah": 24, "aktif": []}, "cctv": {}, "status_rumah": {}}
if os.path.exists("data.json"):
    try:
        with open("data.json", "r", encoding="utf-8") as f:
            data_lama = json.load(f)
    except Exception:
        pass

for k in list(data_lama.get("water_level", {}).keys()):
    st = data_lama["water_level"][k]
    if k != "kundang_f2" or not (18.0 <= st.get("aras", 0) <= 30.0):
        del data_lama["water_level"][k]
    else:
        if not (18.0 <= st.get("aras_sebelum", 0) <= 30.0):
            st["aras_sebelum"] = st["aras"]
            st["beza"] = 0.0

WL_TARGETS = [
    {
        "key": "kundang_f2",
        "id": "3215480",
        "nama": "KG. MELAYU SERI KUNDANG",
        "utama": True,
        "keywords": ["3215480", "BGBK0034", "SERI KUNDANG", "SRI KUNDANG"]
    }
]

RF_TARGETS = [
    {"key": "rf_desa_kundang", "nama": "Taman Desa Kundang", "keywords": ["DESA KUNDANG"]},
    {"key": "rf_batu_arang", "nama": "Batu Arang", "keywords": ["BATU ARANG"]},
    {"key": "rf_sri_kundang", "nama": "Kg. Melayu Sri Kundang", "keywords": ["SERI KUNDANG", "SRI KUNDANG"]},
    {"key": "rf_setia_kuang", "nama": "Kg. Setia Kuang", "keywords": ["SETIA KUANG"]}
]

CCTV_TARGETS = [
    {"key": "cam1", "id": "232", "nama": "Taman Rahmat Jaya"},
    {"key": "cam2", "id": "3", "nama": "Kg. Melayu Sri Kundang"},
    {"key": "cam3", "id": "230", "nama": "Jalan B27 Rawang"}
]

hasil = {
    "dikemaskini_pada": MASA_SEMAK,
    "dikemaskini_iso": NOW.isoformat(),
    "sumber_aktif": "InfoBanjir JPS Selangor",
    "water_level": data_lama.get("water_level", {}),
    "rainfall": data_lama.get("rainfall", {}),
    "siren": {"jumlah": 24, "aktif": []},
    "ramalan_cuaca": data_lama.get("ramalan_cuaca", []),
    "status_rumah": data_lama.get("status_rumah", {}),
    "cctv": data_lama.get("cctv", {})
}

def format_tempoh(mula_iso, tamat_iso):
    try:
        t1 = datetime.fromisoformat(mula_iso)
        t2 = datetime.fromisoformat(tamat_iso)
        minit = int((t2 - t1).total_seconds() // 60)
        if minit < 5:
            return "< 5 minit"
        jam, baki = divmod(minit, 60)
        if jam > 0:
            return f"{jam} jam {baki} minit" if baki else f"{jam} jam"
        return f"{baki} minit"
    except Exception:
        return "-"

def simpan_wl(t, aras, masa_jps, normal=21.227, alert=22.7, warning=23.2, danger=23.7):
    if not (18.0 <= aras <= 30.0):
        return
    if not (18.0 <= normal <= 30.0):
        normal, alert, warning, danger = 21.227, 22.7, 23.2, 23.7

    lama = data_lama.get("water_level", {}).get(t["key"], {})
    aras_lama = lama.get("aras", aras)
    if not (18.0 <= aras_lama <= 30.0):
        aras_lama = aras
    beza_semasa = round(aras - aras_lama, 3)

    if beza_semasa != 0:
        beza_papar = beza_semasa
        rekod_sebelum = aras_lama
        masa_sebelum = lama.get("masa_jps", "-")
    else:
        beza_papar = lama.get("beza", 0.0)
        rekod_sebel
