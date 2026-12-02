import json, os, re, requests
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

TZ_MY = timezone(timedelta(hours=8))
NOW = datetime.now(TZ_MY)
MASA_SEMAK = NOW.strftime("%d/%m/%Y %H:%M:%S")
MASA_PENDEK = NOW.strftime("%d/%m %I:%M %p")

data_lama = {"water_level": {}, "rainfall": {}, "siren": {"jumlah": 24, "aktif": []}}
if os.path.exists("data.json"):
    try:
        with open("data.json", "r", encoding="utf-8") as f:
            data_lama = json.load(f)
    except Exception:
        pass

for k in list(data_lama.get("water_level", {}).keys()):
    if data_lama["water_level"][k].get("aras", 0) > 50:
        del data_lama["water_level"][k]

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

CAM_TARGETS = [
    {"file": "cam1.jpg", "keywords": ["RAHMAT JAYA", "SG. KUANG", "SUNGAI KUANG", "KUANG"]},
    {"file": "cam2.jpg", "keywords": ["SRI KUNDANG", "SERI KUNDANG", "SG. BULOH", "SUNGAI BULOH"]},
    {"file": "cam3.jpg", "keywords": ["B27", "RAWANG", "SG. GONG", "SUNGAI GONG"]}
]

hasil = {
    "dikemaskini_pada": MASA_SEMAK,
    "sumber_aktif": "Public InfoBanjir JPS Malaysia",
    "water_level": data_lama.get("water_level", {}),
    "rainfall": data_lama.get("rainfall", {}),
    "siren": {"jumlah": 24, "aktif": []},
    "ramalan_cuaca": data_lama.get("ramalan_cuaca", []),
    "cctv": data_lama.get("cctv", {})
}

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

def simpan_wl(t, stesen_id, aras, masa_jps, normal=0.0, alert=0.0, warning=0.0, danger=0.0):
    if normal == 0.0 and t["key"] == "kundang":
        normal, alert, warning, danger = 20.6, 22.7, 23.2, 23.7

    lama = data_lama.get("water_level", {}).get(t["key"], {})
    aras_lama = lama.get("aras", aras)
    if aras_lama > 50:
        aras_lama = aras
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

def simpan_rf(rf, stesen_id, hujan_1jam, hujan_harian, masa_jps):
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

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        ignore_https_errors=True,
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    page = context.new_page()

    # 1. WATER LEVEL
    sumber_berjaya = False
    for url_pub in [
        "https://publicinfobanjir.water.gov.my/aras-air/data-paras-air/?state=SEL&district=Gombak&lang=bm",
        "https://publicinfobanjir.water.gov.my/aras-air/?state=SEL&lang=bm"
    ]:
        try:
            page.goto(url_pub, timeout=35000, wait_until="domcontentloaded")
            page.wait_for_timeout(6000)
            rows = page.evaluate("""() => {
                return Array.from(document.querySelectorAll('tr')).map(tr =>
                    Array.from(tr.querySelectorAll('td, th')).map(td => td.innerText.trim())
                );
            }""")
            for cols in rows:
                teks = " ".join(cols).upper()
                if len(cols) < 5:
                    continue
                for t in WL_TARGETS:
                    if any(k in teks for k in t["keywords"]):
                        masa_jps = "-"
                        stesen_id = t["id"]
                        jumpa_tarikh = False
                        angka_selepas_tarikh = []
                        for c in cols:
                            if re.match(r"^\d{7}$", c.strip()):
                                stesen_id = c.strip()
                            if re.search(r"\d{2}/\d{2}/\d{4}", c):
                                masa_jps = c
                                jumpa_tarikh = True
                                continue
                            if jumpa_tarikh:
                                m = re.search(r"(\d+\.\d+)", c)
                                if m:
                                    val = float(m.group(1))
                                    if 1.0 <= val <= 45.0:
                                        angka_selepas_tarikh.append(val)
                        if len(angka_selepas_tarikh) >= 1:
                            sumber_berjaya = True
                            aras = angka_selepas_tarikh[0]
                            n = angka_selepas_tarikh[1] if len(angka_selepas_tarikh) >= 5 else 0.0
                            al = angka_selepas_tarikh[2] if len(angka_selepas_tarikh) >= 5 else 0.0
                            wa = angka_selepas_tarikh[3] if len(angka_selepas_tarikh) >= 5 else 0.0
                            da = angka_selepas_tarikh[4] if len(angka_selepas_tarikh) >= 5 else 0.0
                            simpan_wl(t, stesen_id, aras, masa_jps, n, al, wa, da)
            if sumber_berjaya:
                break
        except Exception:
            continue

    # 2. RAINFALL
    for url_rf in [
        "https://publicinfobanjir.water.gov.my/hujan/data-taburan-hujan/?state=SEL&district=Gombak&lang=bm",
        "https://publicinfobanjir.water.gov.my/hujan/?state=SEL&lang=bm"
    ]:
        try:
            page.goto(url_rf, timeout=35000, wait_until="domcontentloaded")
            page.wait_for_timeout(6000)
            rows = page.evaluate("""() => {
                return Array.from(document.querySelectorAll('tr')).map(tr =>
                    Array.from(tr.querySelectorAll('td, th')).map(td => td.innerText.trim())
                );
            }""")
            jumpa_rf = False
            for cols in rows:
                teks = " ".join(cols).upper()
                if len(cols) < 5:
                    continue
                for rf in RF_TARGETS:
                    if any(k in teks for k in rf["keywords"]):
                        masa_jps = "-"
                        stesen_id = "-"
                        jumpa_tarikh = False
                        angka_hujan = []
                        for c in cols:
                            if re.match(r"^\d{7}$", c.strip()):
                                stesen_id = c.strip()
                            if re.search(r"\d{2}/\d{2}/\d{4}", c):
                                masa_jps = c
                                jumpa_tarikh = True
                                continue
                            if jumpa_tarikh:
                                m = re.search(r"(\d+(?:\.\d+)?)", c)
                                if m:
                                    val = float(m.group(1))
                                    if 0.0 <= val <= 500.0:
                                        angka_hujan.append(val)
                        if len(angka_hujan) >= 1:
                            jumpa_rf = True
                            h1 = angka_hujan[-2] if len(angka_hujan) >= 2 else angka_hujan[-1]
                            hd = angka_hujan[-1]
                            simpan_rf(rf, stesen_id, h1, hd, masa_jps)
            if jumpa_rf:
                break
        except Exception:
            continue

    # 3. GAMBAR KAMERA CCTV RASMI DARI PUBLIC INFOBANJIR JPS
    for url_cam in [
        "https://publicinfobanjir.water.gov.my/kamera/?state=SEL&district=Gombak&lang=bm",
        "https://publicinfobanjir.water.gov.my/kamera/?state=SEL&lang=bm"
    ]:
        try:
            page.goto(url_cam, timeout=35000, wait_until="domcontentloaded")
            page.wait_for_timeout(6000)
            cards_data = page.evaluate("""() => {
                const results = [];
                document.querySelectorAll('img').forEach(img => {
                    const src = img.src || '';
                    if (!src || src.includes('logo') || src.includes('icon')) return;
                    let parent = img.parentElement;
                    let teks = '';
                    for (let i = 0; i < 4 && parent; i++) {
                        teks += ' ' + (parent.innerText || '');
                        parent = parent.parentElement;
                    }
                    results.push({ src: src, teks: teks.toUpperCase() });
                });
                return results;
            }""")
            saved_count = 0
            for cam in CAM_TARGETS:
                for item in cards_data:
                    if any(k in item["teks"] for k in cam["keywords"]):
                        try:
                            resp = context.request.get(item["src"], timeout=15000)
                            if resp.ok and len(resp.body()) > 2000:
                                with open(cam["file"], "wb") as f_img:
                                    f_img.write(resp.body())
                                hasil["cctv"][cam["file"]] = MASA_PENDEK
                                saved_count += 1
                                break
                        except Exception:
                            pass
            if saved_count > 0:
                break
        except Exception:
            continue

    browser.close()

# 4. RAMALAN CUACA & SANDARAN HUJAN OPEN-METEO
try:
    om_url = "https://api.open-meteo.com/v1/forecast?latitude=3.279&longitude=101.517&current=precipitation,rain&hourly=precipitation,precipitation_probability&timezone=Asia%2FKuala_Lumpur&forecast_days=1"
    r_om = requests.get(om_url, timeout=15)
    if r_om.status_code == 200:
        j_om = r_om.json()
        om_data = j_om.get("hourly", {})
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

        if not hasil["rainfall"]:
            hasil["sumber_aktif"] = "Public InfoBanjir + Open-Meteo Live"
            cur_mm = j_om.get("current", {}).get("precipitation", 0.0)
            for rf in RF_TARGETS:
                simpan_rf(rf, "SAT-GOMBAK", cur_mm, cur_mm, MASA_PENDEK)
except Exception:
    pass

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(hasil, f, indent=2, ensure_ascii=False)
