import json, os, re, requests, urllib3
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

urllib3.disable_warnings()

TZ_MY = timezone(timedelta(hours=8))
NOW = datetime.now(TZ_MY)
MASA_SEMAK = NOW.strftime("%d/%m/%Y %H:%M:%S")
MASA_PENDEK = NOW.strftime("%d/%m %I:%M %p")

data_lama = {"water_level": {}, "rainfall": {}, "siren": {}}
if os.path.exists("data.json"):
    try:
        with open("data.json", "r", encoding="utf-8") as f:
            data_lama = json.load(f)
    except Exception:
        pass

WL_TARGETS = [
    {"key": "kundang", "id": "3215400", "nama": "KG. MELAYU SERI KUNDANG", "utama": True, "keywords": ["3215400", "SERI KUNDANG", "SRI KUNDANG"]},
    {"key": "desa_kundang", "id": "GMB-TDK", "nama": "TAMAN DESA KUNDANG", "utama": False, "keywords": ["DESA KUNDANG"]},
    {"key": "setia_kuang", "id": "GMB-KSK", "nama": "KG. SETIA KUANG", "utama": False, "keywords": ["SETIA KUANG"]}
]

RF_TARGETS = [
    {"key": "rf_desa_kundang", "nama": "Taman Desa Kundang", "keywords": ["DESA KUNDANG"]},
    {"key": "rf_batu_arang", "nama": "Batu Arang", "keywords": ["BATU ARANG"]},
    {"key": "rf_sri_kundang", "nama": "Kg. Melayu Sri Kundang", "keywords": ["SERI KUNDANG", "SRI KUNDANG"]},
    {"key": "rf_setia_kuang", "nama": "Kg. Setia Kuang", "keywords": ["SETIA KUANG"]}
]

WL_URLS = [
    "https://infobanjirjps.selangor.gov.my/water-level.php?d=8",
    "https://www.infobanjirselangor.cloud/water-level.php?d=8",
    "https://infobanjirjps.selangor.gov.my/"
]

RF_URLS = [
    "https://infobanjirjps.selangor.gov.my/rainfall.php?d=8",
    "https://www.infobanjirselangor.cloud/rainfall.php?d=8"
]

SIREN_URLS = [
    "https://infobanjirjps.selangor.gov.my/siren-data.html?districtId=8",
    "https://www.infobanjirselangor.cloud/siren-data.html?districtId=8"
]

headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

hasil = {
    "dikemaskini_pada": MASA_SEMAK,
    "sumber_aktif": "Sandaran Tempatan",
    "water_level": data_lama.get("water_level", {}),
    "rainfall": data_lama.get("rainfall", {}),
    "siren": data_lama.get("siren", {"jumlah": 0, "aktif": []}),
    "ramalan_cuaca": data_lama.get("ramalan_cuaca", {})
}

def fetch_soup(url_list):
    for u in url_list:
        try:
            r = requests.get(u, headers=headers, timeout=20, verify=False)
            if r.status_code == 200 and len(r.text) > 400:
                sumber = "JPS Selangor (.gov.my)" if "gov.my" in u else "JPS Cloud (.cloud)"
                return BeautifulSoup(r.text, "html.parser"), sumber
        except Exception:
            continue
    return None, None

def format_tempoh(mula_iso, tamat_iso):
    try:
        t1 = datetime.fromisoformat(mula_iso)
        t2 = datetime.fromisoformat(tamat_iso)
        minit = int((t2 - t1).total_seconds() // 60)
        if minit < 15:
            return "< 15 minit"
        jam, baki = divmod(minit, 60)
        if jam > 0:
            return f"{jam} jam {baki} minit" if baki else f"{jam} jam"
        return f"{baki} minit"
    except Exception:
        return "-"

soup_wl, sumber_wl = fetch_soup(WL_URLS)
if soup_wl:
    hasil["sumber_aktif"] = sumber_wl
    for tr in soup_wl.find_all("tr"):
        cols = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        teks_baris = " ".join(cols).upper()
        if len(cols) < 4:
            continue
        for t in WL_TARGETS:
            if any(k in teks_baris for k in t["keywords"]):
                masa_jps = "-"
                stesen_id = t["id"]
                angka = []
                for c in cols:
                    if re.match(r"^\d{7}$", c.strip()):
                        stesen_id = c.strip()
                    if re.search(r"\d{2}/\d{2}/\d{4}", c):
                        masa_jps = c
                    try:
                        val = float(c)
                        if 5.0 <= val <= 120.0:
                            angka.append(val)
                    except ValueError:
                        pass
                if len(angka) >= 1:
                    aras = angka[0]
                    normal = angka[1] if len(angka) >= 5 else (20.6 if t["key"] == "kundang" else 0.0)
                    alert = angka[2] if len(angka) >= 5 else (22.7 if t["key"] == "kundang" else 0.0)
                    warning = angka[3] if len(angka) >= 5 else (23.2 if t["key"] == "kundang" else 0.0)
                    danger = angka[4] if len(angka) >= 5 else (23.7 if t["key"] == "kundang" else 0.0)

                    lama = data_lama.get("water_level", {}).get(t["key"], {})
                    aras_lama = lama.get("aras", aras)
                    beza_semasa = round(aras - aras_lama, 2)

                    if beza_semasa != 0:
                        beza_papar = beza_semasa
                        rekod_sebelum = aras_lama
                        masa_sebelum = lama.get("masa_jps", "-")
                    else:
                        beza_papar = lama.get("beza", 0.0)
                        rekod_sebelum = lama.get("aras_sebelum", aras)
                        masa_sebelum = lama.get("masa_sebelum", masa_jps)

                    hasil["water_level"][t["key"]] = {
                        "key": t["key"],
                        "id": stesen_id,
                        "nama": t["nama"],
                        "utama": t["utama"],
                        "aras": aras,
                        "beza": beza_papar,
                        "aras_sebelum": rekod_sebelum,
                        "masa_sebelum": masa_sebelum,
                        "masa_jps": masa_jps,
                        "normal": normal,
                        "alert": alert,
                        "warning": warning,
                        "danger": danger
                    }

soup_rf, _ = fetch_soup(RF_URLS)
if soup_rf:
    for tr in soup_rf.find_all("tr"):
        cols = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        teks_baris = " ".join(cols).upper()
        if len(cols) < 4:
            continue
        for rf in RF_TARGETS:
            if any(k in teks_baris for k in rf["keywords"]):
                masa_jps = "-"
                stesen_id = "-"
                angka_hujan = []
                for c in cols:
                    if re.match(r"^\d{7}$", c.strip()):
                        stesen_id = c.strip()
                    if re.search(r"\d{2}/\d{2}/\d{4}", c):
                        masa_jps = c
                    try:
                        val = float(c)
                        if 0.0 <= val <= 500.0:
                            angka_hujan.append(val)
                    except ValueError:
                        pass
                if len(angka_hujan) >= 1:
                    hujan_1jam = angka_hujan[-2] if len(angka_hujan) >= 2 else angka_hujan[-1]
                    hujan_harian = angka_hujan[-1]

                    lama_rf = data_lama.get("rainfall", {}).get(rf["key"], {})
                    sedang_hujan_lama = lama_rf.get("sedang_hujan", False)
                    harian_lama = lama_rf.get("hujan_harian", 0.0)

                    sedang_hujan = (hujan_1jam > 0) or (hujan_harian > harian_lama)

                    mula_teks = lama_rf.get("mula_teks", "-")
                    mula_iso = lama_rf.get("mula_iso", "")
                    tamat_teks = lama_rf.get("tamat_teks", "-")
                    tempoh = lama_rf.get("tempoh", "-")

                    if sedang_hujan and not sedang_hujan_lama:
                        mula_teks = MASA_PENDEK
                        mula_iso = NOW.isoformat()
                        tamat_teks = "Sedang Hujan"
                        tempoh = format_tempoh(mula_iso, NOW.isoformat())
                    elif sedang_hujan and sedang_hujan_lama:
                        if not mula_iso:
                            mula_teks = MASA_PENDEK
                            mula_iso = NOW.isoformat()
                        tamat_teks = "Sedang Hujan"
                        tempoh = format_tempoh(mula_iso, NOW.isoformat())
                    elif not sedang_hujan and sedang_hujan_lama:
                        tamat_teks = MASA_PENDEK
                        tempoh = format_tempoh(mula_iso, NOW.isoformat())

                    hasil["rainfall"][rf["key"]] = {
                        "key": rf["key"],
                        "id": stesen_id,
                        "nama": rf["nama"],
                        "hujan_1jam": hujan_1jam,
                        "hujan_harian": hujan_harian,
                        "masa_jps": masa_jps,
                        "sedang_hujan": sedang_hujan,
                        "mula_teks": mula_teks,
                        "mula_iso": mula_iso,
                        "tamat_teks": tamat_teks,
                        "tempoh": tempoh
                    }

soup_sr, _ = fetch_soup(SIREN_URLS)
if soup_sr:
    siren_aktif = []
    jumlah_siren = 0
    for tr in soup_sr.find_all("tr"):
        cols = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
        if len(cols) >= 3:
            jumlah_siren += 1
            teks = " ".join(cols).upper()
            if any(w in teks for w in ["WARNING", "DANGER", "BAHAYA", "AMARAN", "ACTIVE", "ON"]):
                siren_aktif.append(cols[1] if len(cols) > 1 else cols[0])
    if jumlah_siren > 0:
        hasil["siren"] = {"jumlah": jumlah_siren, "aktif": siren_aktif}

try:
    om_url = "https://api.open-meteo.com/v1/forecast?latitude=3.279&longitude=101.517&hourly=precipitation,precipitation_probability&timezone=Asia%2FKuala_Lumpur&forecast_days=1"
    r_om = requests.get(om_url, timeout=15)
    if r_om.status_code == 200:
        om_data = r_om.json().get("hourly", {})
        times = om_data.get("time", [])
        precips = om_data.get("precipitation", [])
        probs = om_data.get("precipitation_probability", [])
        jam_semasa = NOW.strftime("%Y-%m-%dT%H:00")
        slot = []
        for i, t_str in enumerate(times):
            if t_str >= jam_semasa and len(slot) < 4:
                slot.append({
                    "jam": t_str.split("T")[1],
                    "mm": precips[i] if i < len(precips) else 0,
                    "kebarangkalian": probs[i] if i < len(probs) else 0
                })
        hasil["ramalan_cuaca"] = slot
except Exception:
    pass

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(hasil, f, indent=2, ensure_ascii=False)
