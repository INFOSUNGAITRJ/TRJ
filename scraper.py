import base64, hashlib, json, os, re, shutil, requests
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
        rekod_sebelum = lama.get("aras_sebelum", aras)
        masa_sebelum = lama.get("masa_sebelum", masa_jps)

    # --- PEAK TRACKER (Paras Air Tertinggi Hari Ini) ---
    puncak_tarikh = lama.get("puncak_tarikh", "")
    puncak_aras = float(lama.get("puncak_aras", 0.0) or 0.0)
    puncak_masa = lama.get("puncak_masa", "-")
    if puncak_tarikh != TARIKH_HARI_INI or aras >= puncak_aras or puncak_aras == 0.0:
        puncak_tarikh = TARIKH_HARI_INI
        puncak_aras = round(aras, 3)
        puncak_masa = masa_jps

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
        "id": t["id"],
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
        "puncak_tarikh": puncak_tarikh,
        "puncak_aras": puncak_aras,
        "puncak_masa": puncak_masa,
        "sejarah": sejarah
    }

def simpan_rf(rf, stesen_id, hujan_1jam, hujan_harian, masa_jps):
    lama_rf = data_lama.get("rainfall", {}).get(rf["key"], {})
    if lama_rf.get("tarikh", "") != TARIKH_HARI_INI:
        lama_rf = {}

    sedang_hujan_lama = bool(lama_rf.get("sedang_hujan", False))
    hujan_1jam_lama = float(lama_rf.get("hujan_1jam", 0.0) or 0.0)
    hujan_harian_lama = float(lama_rf.get("hujan_harian", 0.0) or 0.0)
    pegun_sejak = lama_rf.get("pegun_sejak", "")

    naik_harian = (hujan_harian > hujan_harian_lama) and (hujan_harian > 0)
    sedang_hujan = (hujan_1jam > 0) or naik_harian

    if sedang_hujan:
        if hujan_1jam == hujan_1jam_lama and hujan_harian == hujan_harian_lama:
            if not pegun_sejak:
                pegun_sejak = NOW.isoformat()
            else:
                try:
                    t_pegun = datetime.fromisoformat(pegun_sejak)
                    if (NOW - t_pegun).total_seconds() > 2700:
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
        mula_teks = MASA_JAM_12
        mula_iso = NOW.isoformat()
        tamat_teks = "Sedang Hujan"
        tempoh = format_tempoh(mula_iso, NOW.isoformat())
    elif sedang_hujan and sedang_hujan_lama:
        if not mula_iso:
            mula_teks = MASA_JAM_12
            mula_iso = NOW.isoformat()
        tamat_teks = "Sedang Hujan"
        tempoh = format_tempoh(mula_iso, NOW.isoformat())
    elif not sedang_hujan and sedang_hujan_lama:
        tamat_teks = MASA_JAM_12
        tempoh = format_tempoh(mula_iso, NOW.isoformat()) if mula_iso else "-"

    hasil["rainfall"][rf["key"]] = {
        "key": rf["key"],
        "id": stesen_id,
        "nama": rf["nama"],
        "tarikh": TARIKH_HARI_INI,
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

    # 1. WATER LEVEL (AUTO PILIH TARIKH PALING BAHARU: 3215480 vs BGBK0034)
    sumber_berjaya = False
    sumber_list = [
        ("InfoBanjir JPS Selangor", "https://infobanjirjps.selangor.gov.my/water-level-data.html?districtId=8&lang=en"),
        ("InfoBanjir JPS Selangor (Sandaran)", "https://publicinfobanjir.water.gov.my/aras-air/data-paras-air/?state=SEL&district=Gombak&lang=bm")
    ]
    def parse_dt_jps(s):
        for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
            try:
                return datetime.strptime(s.strip(), fmt)
            except Exception:
                pass
        return datetime.min

    for nama_sumber, url_wl in sumber_list:
        try:
            page.goto(url_wl, timeout=35000, wait_until="domcontentloaded")
            page.wait_for_timeout(6000)
            rows = page.evaluate("""() => {
                return Array.from(document.querySelectorAll('tr')).map(tr =>
                    Array.from(tr.querySelectorAll('td, th')).map(td => td.innerText.trim())
                );
            }""")
            calon_wl = []
            for cols in rows:
                teks = " ".join(cols).upper()
                if len(cols) < 5:
                    continue
                if any(k in teks for k in WL_TARGETS[0]["keywords"]):
                    masa_jps = "-"
                    st_id = "3215480" if "3215480" in teks else "BGBK0034"
                    st_nama = "KG. MELAYU SERI KUNDANG (F2)" if st_id == "BGBK0034" else "KG. MELAYU SERI KUNDANG"
                    jumpa_tarikh = False
                    angka_selepas_tarikh = []
                    for c in cols:
                        if re.search(r"\d{2}/\d{2}/\d{4}", c):
                            masa_jps = c
                            jumpa_tarikh = True
                            continue
                        if jumpa_tarikh:
                            m = re.search(r"(\d+(?:\.\d+)?)", c)
                            if m:
                                val = float(m.group(1))
                                if 18.0 <= val <= 30.0:
                                    angka_selepas_tarikh.append(val)
                    if len(angka_selepas_tarikh) >= 1 and masa_jps != "-":
                        calon_wl.append({
                            "dt": parse_dt_jps(masa_jps),
                            "id": st_id,
                            "nama": st_nama,
                            "masa_jps": masa_jps,
                            "angka": angka_selepas_tarikh
                        })
            if calon_wl:
                terbaik = max(calon_wl, key=lambda x: x["dt"])
                sumber_berjaya = True
                hasil["sumber_aktif"] = f"{nama_sumber} ({terbaik['id']})"
                a = terbaik["angka"]
                aras = a[0]
                n = a[1] if len(a) >= 5 else 21.227
                al = a[2] if len(a) >= 5 else 22.7
                wa = a[3] if len(a) >= 5 else 23.2
                da = a[4] if len(a) >= 5 else 23.7
                t_dinamik = {
                    "key": "kundang_f2",
                    "id": terbaik["id"],
                    "nama": terbaik["nama"],
                    "utama": True
                }
                simpan_wl(t_dinamik, aras, terbaik["masa_jps"], n, al, wa, da)
                break
        except Exception:
            continue

    # 2. RAINFALL JPS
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

# 3. OPEN-METEO (RAMALAN 24 JAM + PENGESAN 15-MINIT KAWASAN RUMAH)
om_15min_mm = 0.0
try:
    om_url = (
        "https://api.open-meteo.com/v1/forecast?"
        "latitude=3.279&longitude=101.517"
        "&current=precipitation,rain"
        "&minutely_15=precipitation"
        "&hourly=precipitation,precipitation_probability"
        "&timezone=Asia%2FKuala_Lumpur&past_minutely_15=2&forecast_days=2"
    )
    r_om = requests.get(om_url, timeout=15)
    if r_om.status_code == 200:
        j_om = r_om.json()
        om_15min_mm = float(j_om.get("current", {}).get("precipitation", 0.0) or 0.0)

        m15 = j_om.get("minutely_15", {}).get("precipitation", [])
        if m15:
            vals = [float(x or 0.0) for x in m15[-2:]]
            om_15min_mm = max(om_15min_mm, max(vals))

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
            for rf in RF_TARGETS:
                simpan_rf(rf, "SAT-GOMBAK", om_15min_mm, om_15min_mm, MASA_PENDEK)
except Exception:
    pass

# 4. METMALAYSIA RASMI (HANYA AMARAN RIBUT PETIR / HUJAN LEBAT DARAT)
met_amaran = ""
try:
    r_met = requests.get("https://api.data.gov.my/weather/warning?limit=15", timeout=10)
    if r_met.status_code == 200:
        senarai_warn = r_met.json()
        if isinstance(senarai_warn, list):
            for w in senarai_warn:
                teks_w = json.dumps(w, ensure_ascii=False).upper()
                if "LAUT BERGELORA" in teks_w or "ANGIN KENCANG" in teks_w:
                    continue
                if ("RIBUT PETIR" in teks_w or "HUJAN LEBAT" in teks_w) and ("GOMBAK" in teks_w or "SELANGOR" in teks_w):
                    met_amaran = w.get("heading_bm") or w.get("title_bm") or "Amaran Ribut Petir METMalaysia"
                    break
except Exception:
    pass

# 5. GABUNGAN STATUS HUJAN KAWASAN RUMAH (SESI HUJAN TERKINI SAHAJA)
rf_rumah_1 = hasil["rainfall"].get("rf_sri_kundang", {})
rf_rumah_2 = hasil["rainfall"].get("rf_desa_kundang", {})

jps_aktif = bool(rf_rumah_1.get("sedang_hujan") or rf_rumah_2.get("sedang_hujan"))
jps_harian_max = max(
    float(rf_rumah_1.get("hujan_harian", 0.0) or 0.0),
    float(rf_rumah_2.get("hujan_harian", 0.0) or 0.0)
)
jps_1jam_max = max(
    float(rf_rumah_1.get("hujan_1jam", 0.0) or 0.0),
    float(rf_rumah_2.get("hujan_1jam", 0.0) or 0.0)
)
satelit_aktif = om_15min_mm >= 0.4

sr_lama = data_lama.get("status_rumah", {})
if sr_lama.get("tarikh") != TARIKH_HARI_INI:
    sr_lama = {}

sedang_hujan_lama = bool(sr_lama.get("sedang_hujan", False))
sedang_hujan_rumah = jps_aktif or satelit_aktif
pernah_hujan_hari_ini = bool(sr_lama.get("pernah_hujan", False)) or sedang_hujan_rumah or (jps_harian_max > 0)

mula_rumah_teks = sr_lama.get("mula_teks", "-")
mula_rumah_iso = sr_lama.get("mula_iso", "")
tamat_rumah_teks = sr_lama.get("tamat_teks", "-")
tamat_rumah_iso = sr_lama.get("tamat_iso", "")
tempoh_rumah = sr_lama.get("tempoh", "-")

if sedang_hujan_rumah and not sedang_hujan_lama:
    calon_mula = []
    for c in (rf_rumah_1, rf_rumah_2):
        if c.get("sedang_hujan") and c.get("mula_iso"):
            calon_mula.append((c["mula_iso"], c.get("mula_teks", MASA_JAM_12)))
    if calon_mula:
        calon_mula.sort(key=lambda x: x[0])
        mula_rumah_iso, mula_rumah_teks = calon_mula[0]
    else:
        mula_rumah_iso = NOW.isoformat()
        mula_rumah_teks = MASA_JAM_12
    tamat_rumah_teks = "Sedang Hujan"
    tamat_rumah_iso = ""
    tempoh_rumah = format_tempoh(mula_rumah_iso, NOW.isoformat())

elif sedang_hujan_rumah and sedang_hujan_lama:
    if not mula_rumah_iso:
        mula_rumah_iso = NOW.isoformat()
        mula_rumah_teks = MASA_JAM_12
    tamat_rumah_teks = "Sedang Hujan"
    tamat_rumah_iso = ""
    tempoh_rumah = format_tempoh(mula_rumah_iso, NOW.isoformat())

elif not sedang_hujan_rumah and sedang_hujan_lama:
    tamat_rumah_teks = MASA_JAM_12
    tamat_rumah_iso = NOW.isoformat()
    if mula_rumah_iso:
        tempoh_rumah = format_tempoh(mula_rumah_iso, tamat_rumah_iso)

elif pernah_hujan_hari_ini:
    if not mula_rumah_iso or tempoh_rumah in ("-", ""):
        mula_rumah_teks = "Direkodkan Hari Ini"
        tamat_rumah_teks = "Sudah Berhenti"
        tempoh_rumah = "Sesi Terdahulu"
    elif mula_rumah_iso and tamat_rumah_iso:
        tempoh_rumah = format_tempoh(mula_rumah_iso, tamat_rumah_iso)

sumber_senarai = []
if jps_aktif or jps_harian_max > 0:
    sumber_senarai.append("Tolok Fizikal JPS")
if satelit_aktif:
    sumber_senarai.append(f"Satelit 15m ({om_15min_mm} mm)")
if met_amaran:
    sumber_senarai.append("METMalaysia")
if not sumber_senarai:
    sumber_senarai.append("Tolok JPS + METMalaysia + Satelit")

hasil["status_rumah"] = {
    "tarikh": TARIKH_HARI_INI,
    "sedang_hujan": sedang_hujan_rumah,
    "pernah_hujan": pernah_hujan_hari_ini,
    "mula_teks": mula_rumah_teks,
    "mula_iso": mula_rumah_iso,
    "tamat_teks": tamat_rumah_teks,
    "tamat_iso": tamat_rumah_iso,
    "tempoh": tempoh_rumah,
    "hujan_1jam": round(max(jps_1jam_max, om_15min_mm), 1),
    "hujan_harian": round(max(jps_harian_max, om_15min_mm), 1),
    "met_amaran": met_amaran,
    "sumber": " • ".join(sumber_senarai)
}

# 6. GALERI 5 GAMBAR UNIK CCTV JPS (+ MASA_ISO UNTUK KESAN GAMBAR PEGUN)
os.makedirs("cctv", exist_ok=True)
for cam in CCTV_TARGETS:
    key = cam["key"]
    cid = cam["id"]
    url_img = f"https://infobanjirjps.selangor.gov.my/InfoBanjir.WebAdmin/CCTV_Image/{cid}.jpg"

    lama_cam = hasil["cctv"].get(key, {})
    sejarah_cam = list(lama_cam.get("sejarah", []))
    masa_iso_terkini = lama_cam.get("masa_iso", NOW.isoformat())

    try:
        r_img = requests.get(url_img, timeout=15, verify=False)
        if r_img.status_code == 200 and len(r_img.content) > 2000:
            hash_baru = hashlib.md5(r_img.content).hexdigest()
            hash_terkini = sejarah_cam[0]["hash"] if sejarah_cam else ""

            if hash_baru != hash_terkini:
                for idx in range(4, 0, -1):
                    src_f = f"cctv/{key}_{idx}.jpg"
                    dst_f = f"cctv/{key}_{idx + 1}.jpg"
                    if os.path.exists(src_f):
                        shutil.copyfile(src_f, dst_f)

                with open(f"cctv/{key}_1.jpg", "wb") as ft:
                    ft.write(r_img.content)

                masa_iso_terkini = NOW.isoformat()
                sejarah_cam.insert(0, {
                    "hash": hash_baru,
                    "masa": MASA_PENDEK,
                    "masa_iso": masa_iso_terkini
                })
                sejarah_cam = sejarah_cam[:5]
            else:
                if not os.path.exists(f"cctv/{key}_1.jpg"):
                    with open(f"cctv/{key}_1.jpg", "wb") as ft:
                        ft.write(r_img.content)

            hasil["cctv"][key] = {
                "nama": cam["nama"],
                "hash": hash_baru,
                "masa_iso": masa_iso_terkini,
                "sejarah": sejarah_cam
            }
    except Exception:
        pass

# 7. ANALISIS VISUAL CCTV GUNA GEMINI AI (SIANG & MALAM - SEMUA LOKASI)
def analisis_visual_cctv(cam_key):
    p1 = f"cctv/{cam_key}_1.jpg"
    p2 = f"cctv/{cam_key}_2.jpg"
    if not (os.path.exists(p1) and os.path.exists(p2)):
        return None

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {
            "status": "🌙 Mod Malam (Tiada API Key)",
            "warna": "#94a3b8",
            "nota": "Tambah GEMINI_API_KEY di GitHub Secrets"
        }

    try:
        with open(p1, "rb") as f1, open(p2, "rb") as f2:
            b64_baru = base64.b64encode(f1.read()).decode("utf-8")
            b64_lama = base64.b64encode(f2.read()).decode("utf-8")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent?key={api_key}"
        prompt = (
            "Anda adalah sistem pemantauan banjir CCTV sungai. "
            "Gambar pertama ialah gambar LAMA, gambar kedua ialah gambar TERKINI. "
            "Fokus pada paras air pada tiang sensor dan garisan tebing sungai (abaikan perubahan cahaya lampu atau bayang-bayang). "
            "Jawab HANYA dalam format satu baris JSON tepat seperti ini tanpa markdown: "
            '{"arah": "NAIK" atau "SURUT" atau "STABIL", "nota": "penjelasan ringkas maksimum 8 patah perkataan dalam Bahasa Malaysia"}'
        )

        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": "image/jpeg", "data": b64_lama}},
                    {"inline_data": {"mime_type": "image/jpeg", "data": b64_baru}}
                ]
            }]
        }

        res = requests.post(url, json=payload, timeout=25)
        if res.status_code != 200:
            return {
                "status": "Ralat API Gemini",
                "warna": "#f59e0b",
                "nota": res.text[:100]
            }

        teks = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        teks_bersih = re.sub(r"```json|```", "", teks).strip()
        data_ai = json.loads(teks_bersih)
        arah = data_ai.get("arah", "STABIL").upper()
        nota = data_ai.get("nota", "Tiada perubahan ketara")

        if arah == "NAIK":
            return {"status": "▲ Air Naik (AI Vision)", "warna": "#ef4444", "nota": nota}
        elif arah == "SURUT":
            return {"status": "▼ Air Surut (AI Vision)", "warna": "#22c55e", "nota": nota}
        else:
            return {"status": "▬ Air Stabil (AI Vision)", "warna": "#38bdf8", "nota": nota}

    except Exception:
        return {
            "status": "Analisis AI Tertunda",
            "warna": "#94a3b8",
            "nota": "Akan cuba semula pusingan seterusnya"
        }

for cam_key in ("cam1", "cam2", "cam3"):
    if cam_key in hasil["cctv"]:
        analisis_cam = analisis_visual_cctv(cam_key)
        if analisis_cam:
            hasil["cctv"][cam_key]["analisis"] = analisis_cam

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(hasil, f, indent=2, ensure_ascii=False)
