"""TheSkyLive - Veri Temizleme ve Saklama Aşaması."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Optional

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
VERI_DIR = BASE_DIR / "veriler"
VERI_DIR.mkdir(exist_ok=True)

CLEAN_COLUMNS = [
    "kategori", "sekme", "kaynak_url", "nesne_adi", "tur",
    "magnitude", "magnitude_raw",
    "coma_diameter_arcmin", "tail_length_arcmin", "observation_date_raw",
    "apparent_coordinates", "j2000_coordinates", "distance_raw", "constellation",
    "close_approach_raw", "velocity_raw", "diameter_raw",
    "close_approach_date_raw", "close_approach_distance_km", "lunar_distance_ld",
    "astronomical_units_au", "approach_relative_speed_kms",
    "veri_tipi", "kaynak_detayi", "ham_metin",
]


def safe_float(value) -> Optional[float]:
    """Metin içindeki ilk sayıyı float'a çevirir. 1,070,905 gibi binlik virgülleri de destekler."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none"}:
        return None
    match = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?|[-+]?\d+(?:,\d+)", text)
    if not match:
        return None
    num = match.group(0)
    # 1,070,905 -> 1070905 ; 0,88 -> 0.88
    if num.count(",") > 1:
        num = num.replace(",", "")
    elif "," in num and "." not in num:
        left, right = num.split(",", 1)
        if len(right) == 3 and len(left) >= 1:
            num = left + right
        else:
            num = left + "." + right
    else:
        num = num.replace(",", "")
    try:
        return float(num)
    except ValueError:
        return None


def detect_object_type(kategori: str, name: str) -> str:
    text = f"{kategori} {name}".lower()
    if "kuyruk" in text or "comet" in text or re.search(r"\b[cp]/\d", text):
        return "Kuyruklu yıldız"
    if "near earth" in text or "yakın dünya" in text:
        return "Yakın Dünya cismi"
    if "asteroid" in text or "cüce" in text or "dwarf" in text:
        return "Asteroid / Cüce gezegen"
    if "gezegen" in text or "planet" in text:
        return "Gezegen / büyük cisim"
    return kategori


def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def norm_key(key: str) -> str:
    key = str(key).lower()
    key = re.sub(r"[^a-z0-9]+", " ", key)
    return re.sub(r"\s+", " ", key).strip()


def get_by_patterns(data: dict, patterns: list[str]) -> str:
    """JSON tablo satırında kolon adlarını esnek eşleştirir."""
    normalized = [(norm_key(k), v) for k, v in data.items()]
    for pattern in patterns:
        rgx = re.compile(pattern, re.I)
        for key, value in normalized:
            if rgx.search(key) and value not in [None, "", "nan"]:
                return str(value)
    return ""




JUNK_NAMES = {
    "date", "object", "tz", "time", "previous", "< previous", "next", "details", "star map", "orbit", "tracker",
    "find it", "home", "search", "none", "nan", "", "objects", "charts", "tools", "content"
}
PLANET_NAMES = {"sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"}


def is_pagination_text(value: str) -> bool:
    text = str(value or "").strip()
    return bool(re.fullmatch(r"(?:<?\s*previous\s*)?(?:\d+\s*){3,}(?:next\s*>?)?", text, flags=re.I))


def looks_like_comet_name(value: str) -> bool:
    text = str(value or "").strip()
    return bool(re.search(r"^(?:[CPDAXI]/\d{4}|\d+[A-Z]?P/|\d+I/|P/|C/)", text, flags=re.I))


def looks_like_neo_name(value: str) -> bool:
    text = str(value or "").strip()
    return bool(re.search(r"^(?:\d{4}\s+[A-Z0-9]{1,8}|\d{4}\s+[A-Z]{1,3}\d{0,4})$", text, flags=re.I))


def clean_coord_value(value) -> str:
    text = "" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value)
    text = re.sub(r"\s+", " ", text).strip()
    if text.lower() in {"none", "nan", ""}:
        return ""
    text = re.split(r"\s+In\s*:\s*|\s+Details\b|\s+Star Map\b|\s+Orbit\b|\s+Tracker\b", text, maxsplit=1, flags=re.I)[0]
    return text.strip()


def clean_name_value(value) -> str:
    text = "" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+(Details|Star Map|Orbit|Tracker).*$", "", text, flags=re.I).strip()
    text = re.sub(r"\s+Magnitude\s*:.*$", "", text, flags=re.I).strip()
    text = re.sub(r"\s+Distance\s*:.*$", "", text, flags=re.I).strip()
    if text.lower() in JUNK_NAMES or is_pagination_text(text):
        return ""
    return text


def is_valid_clean_row(row) -> bool:
    name = str(row.get("nesne_adi", "")).strip()
    low = name.lower()
    kategori = str(row.get("kategori", ""))
    sekme = str(row.get("sekme", ""))

    if not name or low in JUNK_NAMES or is_pagination_text(name):
        return False
    if any(bad.lower() in low for bad in ["legend of symbols", "choose an object", "set your observing location"]):
        return False

    is_comet = "Kuyruklu" in kategori or "Comets" in sekme
    is_neo = "Yakın Dünya" in kategori or "Near Earth" in sekme
    is_asteroid = "Asteroid" in kategori or "Dwarf" in sekme
    # DİKKAT: "Asteroidler ve Cüce Gezegenler" kategorisinin içinde de "Gezegen" kelimesi var.
    # Bu yüzden gezegen kontrolünü genel "Gezegen" aramasıyla değil, sadece Planets sekmesiyle yapıyoruz.
    is_planet = "Planets" in sekme or kategori.strip() == "Gezegenler ve Büyük Gök Cisimleri"

    if is_comet:
        # Kuyruklu yıldız satırı gerçek isim formatında değilse almayız.
        return looks_like_comet_name(name)

    if is_neo:
        has_neo_metric = any(pd.notna(row.get(c)) and str(row.get(c)).strip() not in {"", "None", "nan"} for c in [
            "close_approach_date_raw", "close_approach_distance_km", "lunar_distance_ld", "astronomical_units_au", "approach_relative_speed_kms"
        ])
        return has_neo_metric and (looks_like_neo_name(name) or len(name) >= 3)

    if is_asteroid:
        # Asteroid ve cüce gezegenlerde isimler çok çeşitli olabilir; form/sayfalama atıldıktan sonra
        # en az bir astronomik ölçüm varsa satır tutulur.
        has_metric = any(pd.notna(row.get(c)) and str(row.get(c)).strip() not in {"", "None", "nan"} for c in [
            "magnitude", "magnitude_raw", "distance_raw", "apparent_coordinates", "j2000_coordinates", "diameter_raw"
        ])
        return has_metric and len(name) >= 2

    if is_planet:
        return low in PLANET_NAMES

    return True


def tablo_satirlarini_unified(tablo_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    if tablo_df.empty:
        return pd.DataFrame(rows)

    for _, row in tablo_df.iterrows():
        raw_json = row.get("tablo_verisi_json", "{}")
        try:
            data = json.loads(raw_json) if isinstance(raw_json, str) else {}
        except json.JSONDecodeError:
            data = {}

        kategori = str(row.get("kategori", ""))
        sekme = str(row.get("sekme", ""))

        # Yakın Dünya Cisimleri tablosu için özel alanlar:
        # Asteroid Name, Date and Time of Closest Approach, Kilometers, LD, AU, Approach Relative Speed.
        table_name = get_by_patterns(data, [
            r"asteroid.*name", r"object.*name", r"body.*name", r"name$", r"comet.*name", r"planet.*name"
        ])
        if not table_name:
            table_name = str(row.get("nesne_adi", ""))

        close_date = get_by_patterns(data, [
            r"date.*time.*closest", r"date.*closest", r"closest.*approach.*date", r"date.*time"
        ])
        distance_km_raw = get_by_patterns(data, [
            r"close.*approach.*distance.*kilometers", r"kilometers.*km", r"\bkm\b"
        ])
        lunar_distance_raw = get_by_patterns(data, [
            r"lunar.*distance", r"\bld\b"
        ])
        au_raw = get_by_patterns(data, [
            r"astronomical.*units", r"\bau\b"
        ])
        speed_raw = get_by_patterns(data, [
            r"approach.*relative.*speed", r"relative.*speed", r"speed.*km", r"km/s"
        ])

        mag_raw = get_by_patterns(data, [r"mag", r"magnitude", r"v mag"])
        diameter_raw = get_by_patterns(data, [r"diameter", r"estimated.*diameter"])

        flat_text = " | ".join(f"{k}: {v}" for k, v in data.items() if v not in [None, "", "nan"])
        is_neo = "Yakın Dünya" in kategori or "Near Earth" in sekme

        rows.append({
            "kategori": kategori,
            "sekme": sekme,
            "kaynak_url": row.get("kaynak_url", ""),
            "nesne_adi": table_name,
            "tur": detect_object_type(kategori, table_name),
            "magnitude": safe_float(mag_raw),
            "magnitude_raw": mag_raw,
            "coma_diameter_arcmin": None,
            "tail_length_arcmin": None,
            "observation_date_raw": "",
            "apparent_coordinates": "",
            "j2000_coordinates": "",
            "distance_raw": distance_km_raw if is_neo else "",
            "constellation": "",
            "close_approach_raw": close_date,
            "velocity_raw": speed_raw,
            "diameter_raw": diameter_raw,
            "close_approach_date_raw": close_date,
            "close_approach_distance_km": safe_float(distance_km_raw),
            "lunar_distance_ld": safe_float(lunar_distance_raw),
            "astronomical_units_au": safe_float(au_raw),
            "approach_relative_speed_kms": safe_float(speed_raw),
            "veri_tipi": "HTML tablo",
            "kaynak_detayi": f"{sekme} sekmesindeki {row.get('tablo_no', '')}. tablo, {row.get('satir_no', '')}. satır",
            "ham_metin": flat_text,
        })
    return pd.DataFrame(rows)


def temizle_ve_kaydet() -> None:
    print("=== VERİ TEMİZLEME VE SAKLAMA AŞAMASI ===")
    kart_df = load_csv(VERI_DIR / "ham_kartlar.csv")
    tablo_df = load_csv(VERI_DIR / "ham_tablolar.csv")

    clean_parts = []
    if not kart_df.empty:
        kart_df = kart_df.copy()
        for col in ["magnitude", "coma_diameter_arcmin", "tail_length_arcmin"]:
            if col in kart_df.columns:
                kart_df[col] = kart_df[col].apply(safe_float)
        kart_df["tur"] = kart_df.apply(lambda r: detect_object_type(str(r.get("kategori", "")), str(r.get("nesne_adi", ""))), axis=1)
        kart_df["kaynak_detayi"] = kart_df["sekme"].astype(str) + " sekmesindeki HTML kart alanı"
        for col in CLEAN_COLUMNS:
            if col not in kart_df.columns:
                kart_df[col] = None if col in {
                    "close_approach_distance_km", "lunar_distance_ld", "astronomical_units_au", "approach_relative_speed_kms"
                } else ""
        clean_parts.append(kart_df[CLEAN_COLUMNS])

    table_unified = tablo_satirlarini_unified(tablo_df)
    if not table_unified.empty:
        for col in CLEAN_COLUMNS:
            if col not in table_unified.columns:
                table_unified[col] = ""
        clean_parts.append(table_unified[CLEAN_COLUMNS])

    if clean_parts:
        clean_parts = [part for part in clean_parts if not part.empty]
        temiz_df = pd.concat(clean_parts, ignore_index=True) if clean_parts else pd.DataFrame(columns=CLEAN_COLUMNS)
    else:
        temiz_df = pd.DataFrame(columns=CLEAN_COLUMNS)

    temiz_df["nesne_adi"] = temiz_df["nesne_adi"].fillna("").astype(str).apply(clean_name_value)
    temiz_df = temiz_df[temiz_df["nesne_adi"].str.len() >= 2].copy()

    # Koordinat alanlarına TheSkyLive'daki "In: ... Details • Star Map • Orbit • Tracker" link metinleri karışabiliyordu.
    # Bu alanları sadece koordinat değeri kalacak şekilde kırpıyoruz.
    for coord_col in ["apparent_coordinates", "j2000_coordinates"]:
        if coord_col in temiz_df.columns:
            temiz_df[coord_col] = temiz_df[coord_col].apply(clean_coord_value)

    # Her kategori kendi sayfa yapısına göre doğrulanır. Böylece Date/Object/TZ/Time,
    # sayfalama ve arama formu gibi satırlar temiz veriye girmez.
    if not temiz_df.empty:
        temiz_df = temiz_df[temiz_df.apply(is_valid_clean_row, axis=1)].copy()

    for col in ["magnitude", "coma_diameter_arcmin", "tail_length_arcmin", "close_approach_distance_km", "lunar_distance_ld", "astronomical_units_au", "approach_relative_speed_kms"]:
        if col in temiz_df.columns:
            temiz_df[col] = pd.to_numeric(temiz_df[col], errors="coerce")

    temiz_df = temiz_df.drop_duplicates(subset=["kategori", "kaynak_url", "nesne_adi", "ham_metin"], keep="first")
    temiz_df = temiz_df.sort_values(["kategori", "magnitude", "nesne_adi"], na_position="last").reset_index(drop=True)

    temiz_df.to_csv(VERI_DIR / "temiz_veri.csv", index=False, encoding="utf-8-sig")

    conn = sqlite3.connect(VERI_DIR / "theskylive.db")
    temiz_df.to_sql("temiz_gok_cisimleri", conn, if_exists="replace", index=False)
    if not kart_df.empty:
        kart_df.to_sql("ham_kartlar", conn, if_exists="replace", index=False)
    if not tablo_df.empty:
        tablo_df.to_sql("ham_tablolar", conn, if_exists="replace", index=False)
    conn.close()

    print(f"[OK] Temiz veri kaydedildi: veriler/temiz_veri.csv | kayıt: {len(temiz_df)}")
    print("[OK] SQLite veritabanı kaydedildi: veriler/theskylive.db")


if __name__ == "__main__":
    temizle_ve_kaydet()
