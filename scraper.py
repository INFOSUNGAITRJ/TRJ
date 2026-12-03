import hashlib, json, os, re, shutil, requests
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

TZ_MY = timezone(timedelta(hours=8))
NOW = datetime.now(TZ_MY)
MASA_SEMAK = NOW.strftime("%d/%m/%Y %H:%M:%S")
MASA_PENDEK = NOW.strftime("%d/%m %I:%M %p")
MASA_JAM = NOW.strftime("%H:%M")

data_lama = {"water_level": {}, "rainfall": {}, "siren": {"jumlah": 24, "aktif": []}, "cctv": {}}
if os.path.exists("data.json"):
    try:
        with open("data.json", "r", encoding="utf-8") as f:
            data_lama = json.load(f)
    except Exception:
        pass

# Bersihkan rekod lama jika tersimpan nilai palsu luar julat 18m - 30m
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
        "id": "BGBK0034",
        "nama": "KG. MELAYU SERI KUNDANG (F2)",
        "utama": True,
        "keywords": ["BGBK0034", "(F2)", "SERI KUNDANG (F2)", "SRI KUNDANG (F2)"]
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
        rekod_sebelum = lama.get("aras_sebelum", aras)
        masa_sebelum = lama.get("masa_sebelum", masa_jps)

    sejarah = list(lama.get("sejarah", []))
    if not sejarah and lama.get("masa_jps") and lama.get("masa_jps") != masa_jps:
        sejarah.append({
            "aras": round(aras_lama, 3),
            "masa_jps": lama.get("masa_jps"),
            "beza": round(lama.get("beza", 0.0), 3)
        })

    if not sejarah or sejarah[0].get("masa_jps") != masa_jps:
        aras_rujuk = sejarah[0]["aras"] if sejarah else aras
        beza_baru = round(aras - aras_rujuk, 3)
        sejarah.insert(0, {
            "aras": round(aras, 3),
            "masa_jps": masa_jps,
            "beza": beza_baru
        })
    else:
        aras_rujuk = sejarah[1]["aras"] if len(sejarah) > 1 else aras
        sejarah[0]["aras"] = round(aras, 3)
        sejarah[0]["beza"] = round(aras - aras_rujuk, 3)

    sejarah = sejarah[:5]

    hasil["water_level"][t["key"]] = {
        "key": t["key"],
        "id": "BGBK0034",
        "nama": t["nama"],
        "utama": t["utama"],
        "aras": round(aras, 3),
        "beza": round(beza_papar, 3),
        "aras_sebelum": round(rekod_sebelum, 3),
        "masa_sebelum": masa_sebelum,
        "masa_jps": masa_jps,
        "normal": round(normal, 3),
        "alert": alert,
        "warning": warning,
        "danger": danger,
        "sejarah": sejarah
    }

def simpan_rf(rf, stesen_id, hujan_1jam, hujan_harian, masa_jps):
    lama_rf = data_lama.get("rainfall", {}).get(rf["key"], {})
    sedang_hujan_lama = lama_rf.get("sedang_hujan", False)
    hujan_1jam_lama = lama_rf.get("hujan_1jam", 0.0)
    hujan_harian_lama = lama_rf.get("hujan_harian", 0.0)
    pegun_sejak = lama_rf.get("pegun_sejak", "")

    sedang_hujan = hujan_1jam > 0

    # Kesan jika bacaan JPS pegun terlalu lama (> 2 jam) tanpa pertambahan hujan
    if sedang_hujan:
        if hujan_1jam == hujan_1jam_lama and hujan_harian == hujan_harian_lama:
            if not pegun_sejak:
                pegun_sejak = NOW.isoformat()
            else:
                try:
                    t_pegun = datetime.fromisoformat(pegun_sejak)
                    if (NOW - t_pegun).total_seconds() > 7200:
                        sedang_hujan = False
                        hujan_1jam = 0.0
                except Exception:
                    pass
        else:
            pegun_sejak = NOW.isoformat()
    else:
        pegun_sejak = ""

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
        tempoh = format_tempoh(mula_iso, NOW.isoformat()) if mula_iso else "-"

    hasil["rainfall"][rf["key"]] = {
        "key": rf["key"],
        "id": stesen_id,
        "nama": rf["nama"],
        "hujan_1jam": round(hujan_1jam, 1),
        "hujan_harian": round(hujan_harian, 1),
        "masa_jps": masa_jps,
        "sedang_hujan": sedang_hujan,
        "mula_teks": mula_teks,
        "mula_iso": mula_iso,
        "tamat_teks": tamat_teks,
        "tempoh": tempoh,
        "pegun_sejak": pegun_sejak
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
    sumber_list = [
        ("InfoBanjir JPS Selangor", "https://infobanjirjps.selangor.gov.my/water-level-data.html?districtId=8&lang=en"),
        ("InfoBanjir JPS Selangor (Sandaran)", "https://publicinfobanjir.water.gov.my/aras-air/data-paras-air/?state=SEL&district=Gombak&lang=bm")
    ]
    for nama_sumber, url_wl in sumber_list:
        try:
            page.goto(url_wl, timeout=35000, wait_until="domcontentloaded")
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
                        jumpa_tarikh = False
                        angka_selepas_tarikh = []
                        for c in cols:
                            if re.search(r"\d{2}/\d{2}/\d{4}", c):
                                masa_jps = c
                                jumpa_tarikh = True
                                continue
                            if jumpa_tarikh:
                                m = re.search(r"(\d+\.\d+)", c)
                                if m:
                                    val = float(m.group(1))
                                    if 18.0 <= val <= 30.0:
                                        angka_selepas_tarikh.append(val)
                        if len(angka_selepas_tarikh) >= 1:
                            sumber_berjaya = True
                            hasil["sumber_aktif"] = nama_sumber
                            aras = angka_selepas_tarikh[0]
                            n = angka_selepas_tarikh[1] if len(angka_selepas_tarikh) >= 5 else 21.227
                            al = angka_selepas_tarikh[2] if len(angka_selepas_tarikh) >= 5 else 22.7
                            wa = angka_selepas_tarikh[3] if len(angka_selepas_tarikh) >= 5 else 23.2
                            da = angka_selepas_tarikh[4] if len(angka_selepas_tarikh) >= 5 else 23.7
                            simpan_wl(t, aras, masa_jps, n, al, wa, da)
            if sumber_berjaya:
                break
        except Exception:
            continue

    # 2. RAINFALL
    jumpa_rf = False
    for url_rf in [
        "https://infobanjirjps.selangor.gov.my/rainfall-data.html?districtId=8&lang=en",
        "https://publicinfobanjir.water.gov.my/hujan/data-taburan-hujan/?state=SEL&district=Gombak&lang=bm"
    ]:
        try:
            page.goto(url_rf, timeout=35000, wait_until="domcontentloaded")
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
                for rf in RF_TARGETS:
                    if any(k in teks for k in rf["keywords"]):
                        masa_jps = "-"
                        stesen_id = "-"
                        jumpa_tarikh = False
                        angka_hujan = []
                        for c in cols:
                            if re.match(r"^[A-Z0-9]{7,9}$", c.strip()):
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

    browser.close()

# 3. RAMALAN CUACA & SANDARAN HUJAN OPEN-METEO (24 JAM KE HADAPAN)
try:
    om_url = "https://api.open-meteo.com/v1/forecast?latitude=3.279&longitude=101.517&current=precipitation,rain&hourly=precipitation,precipitation_probability&timezone=Asia%2FKuala_Lumpur&forecast_days=2"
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
            if t_str >= jam_semasa and len(slot) < 24:
                slot.append({
                    "jam": t_str.split("T")[1],
                    "mm": precips[i] if i < len(precips) else 0,
                    "kebarangkalian": probs[i] if i < len(probs) else 0
                })
        hasil["ramalan_cuaca"] = slot

        if not jumpa_rf:
            cur_mm = j_om.get("current", {}).get("precipitation", 0.0)
            for rf in RF_TARGETS:
                simpan_rf(rf, "SAT-GOMBAK", cur_mm, cur_mm, MASA_PENDEK)
except Exception:
    pass

# 4. SNAPSHOT CCTV JPS (TERKINI & SEBELUM)
os.makedirs("cctv", exist_ok=True)
for cam in CCTV_TARGETS:
    key = cam["key"]
    cid = cam["id"]
    url_img = f"https://infobanjirjps.selangor.gov.my/InfoBanjir.WebAdmin/CCTV_Image/{cid}.jpg"
    path_terkini = f"cctv/{key}_terkini.jpg"
    path_sebelum = f"cctv/{key}_sebelum.jpg"

    lama_cam = hasil["cctv"].get(key, {})
    hash_lama = lama_cam.get("hash", "")
    masa_terkini_lama = lama_cam.get("masa_terkini", MASA_JAM)
    masa_sebelum_lama = lama_cam.get("masa_sebelum", "-")

    try:
        r_img = requests.get(url_img, timeout=15, verify=False)
        if r_img.status_code == 200 and len(r_img.content) > 2000:
            hash_baru = hashlib.md5(r_img.content).hexdigest()
            if hash_baru != hash_lama:
                if os.path.exists(path_terkini):
                    shutil.copyfile(path_terkini, path_sebelum)
                    masa_sebelum_baru = masa_terkini_lama
                else:
                    with open(path_sebelum, "wb") as fb:
                        fb.write(r_img.content)
                    masa_sebelum_baru = MASA_JAM

                with open(path_terkini, "wb") as ft:
                    ft.write(r_img.content)

                hasil["cctv"][key] = {
                    "hash": hash_baru,
                    "masa_terkini": MASA_JAM,
                    "masa_sebelum": masa_sebelum_baru
                }
            else:
                if not os.path.exists(path_terkini):
                    with open(path_terkini, "wb") as ft:
                        ft.write(r_img.content)
                if not os.path.exists(path_sebelum):
                    shutil.copyfile(path_terkini, path_sebelum)
                hasil["cctv"][key] = {
                    "hash": hash_lama or hash_baru,
                    "masa_terkini": masa_terkini_lama,
                    "masa_sebelum": masa_sebelum_lama
                }
    except Exception:
        pass

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(hasil, f, indent=2, ensure_ascii=False)
