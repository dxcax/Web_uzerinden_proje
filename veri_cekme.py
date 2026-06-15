"""
TheSkyLive Web Scraping - Veri Çekme Aşaması
Bu dosya, TheSkyLive sitesindeki farklı uzay sayfalarından gerçek HTML içeriklerini çeker.
Random/üretilmiş veri oluşturmaz. Site cevap vermezse kaynak durumunu raporlar.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent
VERI_DIR = BASE_DIR / "veriler"
HTML_DIR = VERI_DIR / "html_kaynaklar"
VERI_DIR.mkdir(exist_ok=True)
HTML_DIR.mkdir(exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,tr;q=0.8",
    "Connection": "keep-alive",
}

# Projede hangi sekmeden ne çekildiğini net göstermek için kaynak haritası.
KAYNAK_SAYFALAR = [
    {
        "kategori": "Kuyruklu Yıldızlar",
        "sekme": "Objects > Comets",
        "url": "https://theskylive.com/comets",
        "sayfa_sayisi": 8,
        "cekilecek_veriler": "Kart alanları: kuyruklu yıldız adı, Magnitude, Coma Diameter, Tail Length, Observation Date, Apparent koordinatı, J2000 koordinatı, bulunduğu takımyıldız. Sayfalama: /comets?p=2...p=8",
    },
    {
        "kategori": "Asteroidler ve Cüce Gezegenler",
        "sekme": "Objects > Asteroids and Dwarf Planets",
        "url": "https://theskylive.com/asteroids-and-dwarf-planets",
        "sayfa_sayisi": 8,
        "cekilecek_veriler": "Kart/tablo alanları: asteroid veya cüce gezegen adı, Magnitude, Distance/uzaklık bilgisi, Apparent/J2000 koordinatları, takımyıldız bilgisi. Sayfalama: /asteroids-and-dwarf-planets?p=2...p=8",
    },
    {
        "kategori": "Yakın Dünya Cisimleri",
        "sekme": "Objects > Near Earth Objects",
        "url": "https://theskylive.com/near-earth-objects",
        "sayfa_sayisi": 6,
        "cekilecek_veriler": "HTML tablo alanları: Asteroid Name, Date and Time of Closest Approach, Kilometers (km), Lunar Distance (LD), Astronomical Units (AU), Approach Relative Speed km/s. Sayfalama: /near-earth-objects?p=2...p=6",
    },
    {
        "kategori": "Gezegenler ve Büyük Gök Cisimleri",
        "sekme": "Objects > Planets",
        "url": "https://theskylive.com/planets",
        "sayfa_sayisi": 1,
        "cekilecek_veriler": "Kart alanları: Sun, Moon ve gezegen adları; Magnitude, Apparent koordinatları, J2000 koordinatları ve varsa konum/görünürlük metinleri.",
    },
]

METRIC_LABELS = [
    "Magnitude", "Coma Diameter", "Tail Length", "Observation Date", "Apparent", "J2000",
    "Distance", "Distance from Earth", "Distance from Sun", "Constellation", "Close Approach",
    "In", "Details", "Star Map", "Orbit", "Tracker",
    "Nominal", "Velocity", "Diameter", "Phase", "Rise", "Transit", "Set", "Elongation",
]

SKIP_NAMES = {
    "Home", "Objects", "Charts", "Tools", "Content", "Donate", "Get the App", "Search",
    "Planets Visible Tonight", "What's Visible Now", "The Sky Tonight", "Set your observing location",
}


JUNK_TEXTS = {
    "date", "object", "tz", "time", "find it", "previous", "next", "details", "star map", "orbit", "tracker",
    "home", "search", "objects", "charts", "tools", "content", "none", "nan", ""
}


def is_pagination_text(value: str) -> bool:
    text = temiz_text(value)
    return bool(re.fullmatch(r"(?:<?\s*previous\s*)?(?:\d+\s*){3,}(?:next\s*>?)?", text, flags=re.I))


def looks_like_comet_name(value: str) -> bool:
    text = temiz_text(value)
    # C/2025 R3 (PANSTARRS), 88P/Howell, 3I/ATLAS, P/2024..., D/1993...
    return bool(re.search(r"^(?:[CPDAXI]/\d{4}|\d+[A-Z]?P/|\d+I/|P/|C/)", text, flags=re.I))


def clean_object_name(value: str, kategori: str = "") -> str:
    text = temiz_text(value)
    text = re.sub(r"\s*[☉☾⚠★☆○●]+\s*", " ", text).strip()
    text = re.sub(r"\s+(Details|Star Map|Orbit|Tracker).*$", "", text, flags=re.I).strip()
    text = re.sub(r"\s+Magnitude\s*:.*$", "", text, flags=re.I).strip()
    text = re.sub(r"\s+Distance\s*:.*$", "", text, flags=re.I).strip()
    if text.lower() in JUNK_TEXTS or is_pagination_text(text):
        return ""
    if "Kuyruklu" in kategori and not looks_like_comet_name(text):
        # Kart başlığını kaçırırsak uzun ham metinleri isim diye alma.
        return ""
    return text


def clean_coordinate(value: str) -> str:
    text = temiz_text(value)
    if not text or text.lower() in {"none", "nan"}:
        return ""
    # Koordinat alanından constellation/link metni kırpılır: "... In: Gemini Details..."
    text = re.split(r"\s+In\s*:\s*|\s+Details\b|\s+Star Map\b|\s+Orbit\b|\s+Tracker\b", text, maxsplit=1, flags=re.I)[0]
    return temiz_text(text)


def extract_constellation(text: str) -> str:
    m = re.search(r"\bIn\s*:\s*([A-Za-z][A-Za-z\s\-]+?)(?=\s+(?:Details|Star Map|Orbit|Tracker)\b|$)", text, flags=re.I)
    return temiz_text(m.group(1)) if m else ""

@dataclass
class PageResult:
    kategori: str
    sekme: str
    url: str
    status_code: Optional[int]
    basarili: bool
    hata: str
    html_path: str
    kart_sayisi: int
    tablo_sayisi: int


def sayfali_url(base_url: str, page_no: int) -> str:
    if page_no <= 1:
        return base_url
    ayirac = "&" if "?" in base_url else "?"
    return f"{base_url}{ayirac}p={page_no}"


def fetch_html(url: str, timeout: int = 25) -> Tuple[Optional[str], Optional[int], str]:
    """URL'den HTML çeker. Başarısız olursa hatayı döndürür."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=timeout)
        status = response.status_code
        if status >= 400:
            return None, status, f"HTTP {status}"
        return response.text, status, ""
    except Exception as exc:  # noqa: BLE001
        return None, None, str(exc)


def temiz_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text


def safe_float(value: str) -> Optional[float]:
    if value is None:
        return None
    match = re.search(r"[-+]?\d+(?:[.,]\d+)?", str(value))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def extract_between(text: str, label: str, stop_labels: List[str] | None = None) -> str:
    """Tek satır metinden 'Label: değer' kalıbını yakalar."""
    if stop_labels is None:
        stop_labels = METRIC_LABELS
    label_pattern = re.escape(label)
    stops = [re.escape(s) for s in stop_labels if s.lower() != label.lower()]
    stop_pattern = "|".join(stops)
    pattern = rf"{label_pattern}\s*:?\s*(.*?)(?=\s+(?:{stop_pattern})\s*:|$)"
    match = re.search(pattern, text, flags=re.IGNORECASE)
    return temiz_text(match.group(1)) if match else ""


def find_name(container: BeautifulSoup) -> str:
    # Öncelik başlık/anchor metni. Menü linklerini ele.
    for selector in ["h1", "h2", "h3", "h4", "strong", "a"]:
        for tag in container.find_all(selector):
            name = temiz_text(tag.get_text(" "))
            if not name or name in SKIP_NAMES:
                continue
            if len(name) < 3 or len(name) > 120:
                continue
            if re.search(r"Magnitude|Coma|Tail|Observation|Distance|Apparent|J2000", name, re.I):
                continue
            return name
    return ""


def card_candidates(soup: BeautifulSoup) -> List[BeautifulSoup]:
    """TheSkyLive kart yapıları değişebilirse diye birden çok olası container aranır."""
    selectors = [
        "article", ".card", ".object-card", ".media", ".list-item", ".object-list-item",
        "div[class*='card']", "div[class*='object']", "div[class*='item']", "li",
    ]
    seen = set()
    candidates = []
    for selector in selectors:
        for item in soup.select(selector):
            ident = id(item)
            if ident in seen:
                continue
            seen.add(ident)
            text = temiz_text(item.get_text(" "))
            if len(text) < 50:
                continue
            score = sum(1 for label in METRIC_LABELS if re.search(rf"\b{re.escape(label)}\b", text, re.I))
            if score >= 2:
                candidates.append(item)
    return candidates


def parse_cards(html: str, kategori: str, sekme: str, url: str) -> List[Dict]:
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for card in card_candidates(soup):
        text = temiz_text(card.get_text(" "))
        name = find_name(card)
        if not name:
            # Bazı sayfalarda ilk link yerine metnin başı nesne adıdır.
            before_mag = re.split(r"\bMagnitude\b|\bDistance\b|\bClose Approach\b", text, flags=re.I)[0]
            name = temiz_text(before_mag)[:100]
        name = clean_object_name(name, kategori)
        if not name or name in SKIP_NAMES:
            continue
        apparent = clean_coordinate(extract_between(text, "Apparent"))
        j2000 = clean_coordinate(extract_between(text, "J2000"))
        constellation = extract_constellation(text) or extract_between(text, "Constellation")
        row = {
            "kategori": kategori,
            "sekme": sekme,
            "kaynak_url": url,
            "nesne_adi": name,
            "magnitude_raw": extract_between(text, "Magnitude"),
            "magnitude": safe_float(extract_between(text, "Magnitude")),
            "coma_diameter_raw": extract_between(text, "Coma Diameter"),
            "coma_diameter_arcmin": safe_float(extract_between(text, "Coma Diameter")),
            "tail_length_raw": extract_between(text, "Tail Length"),
            "tail_length_arcmin": safe_float(extract_between(text, "Tail Length")),
            "observation_date_raw": extract_between(text, "Observation Date"),
            "apparent_coordinates": apparent,
            "j2000_coordinates": j2000,
            "distance_raw": extract_between(text, "Distance") or extract_between(text, "Distance from Earth"),
            "constellation": constellation,
            "close_approach_raw": extract_between(text, "Close Approach"),
            "velocity_raw": extract_between(text, "Velocity"),
            "diameter_raw": extract_between(text, "Diameter"),
            "ham_metin": text,
            "veri_tipi": "HTML kart",
        }
        rows.append(row)
    return rows


def parse_tables(html: str, kategori: str, sekme: str, url: str) -> List[Dict]:
    rows = []
    try:
        tables = pd.read_html(StringIO(html))
    except ValueError:
        return rows
    for table_no, df in enumerate(tables, start=1):
        df = df.copy()
        # TheSkyLive bazı tablolarda çok seviyeli başlık kullanıyor.
        # Örneğin Near Earth Objects tablosunda "Close Approach Distance" üst başlığı altında
        # km / LD / AU kolonları var. Bunları okunabilir tek kolon adına çeviriyoruz.
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [
                temiz_text(" ".join(str(part) for part in col if str(part) != "nan" and not str(part).startswith("Unnamed")))
                for col in df.columns
            ]
        else:
            df.columns = [temiz_text(str(c)) for c in df.columns]
        df.columns = [re.sub(r"\s+", " ", c).strip() for c in df.columns]
        for row_no, rec in df.iterrows():
            row_dict = {str(k): (None if pd.isna(v) else str(v)) for k, v in rec.to_dict().items()}
            # Nesne adını en olası kolondan seç.
            possible_name_cols = [c for c in df.columns if re.search(r"name|object|body|asteroid|comet|planet", c, re.I)]
            if possible_name_cols:
                name = temiz_text(str(rec[possible_name_cols[0]]))
            else:
                first_val = next((v for v in row_dict.values() if v not in [None, "nan", ""]), "")
                name = temiz_text(str(first_val))
            rows.append({
                "kategori": kategori,
                "sekme": sekme,
                "kaynak_url": url,
                "tablo_no": table_no,
                "satir_no": int(row_no) + 1,
                "nesne_adi": name,
                "tablo_verisi_json": json.dumps(row_dict, ensure_ascii=False),
                "tablo_kolonlari": ", ".join(df.columns),
                "veri_tipi": "HTML tablo",
            })
    return rows


def veri_cek(bekleme_saniye: float = 0.6) -> None:
    tum_kartlar: List[Dict] = []
    tum_tablolar: List[Dict] = []
    kaynak_raporu: List[Dict] = []

    pd.DataFrame(KAYNAK_SAYFALAR).to_csv(VERI_DIR / "kaynak_haritasi.csv", index=False, encoding="utf-8-sig")

    print("=== TheSkyLive VERİ ÇEKME AŞAMASI ===")
    for kaynak in KAYNAK_SAYFALAR:
        for page_no in range(1, int(kaynak["sayfa_sayisi"]) + 1):
            url = sayfali_url(kaynak["url"], page_no)
            print(f"[BILGI] Çekiliyor: {kaynak['kategori']} | sayfa {page_no} -> {url}")
            html, status, hata = fetch_html(url)
            html_path = ""
            kartlar, tablolar = [], []
            if html:
                safe_name = re.sub(r"[^a-zA-Z0-9]+", "_", f"{kaynak['kategori']}_{page_no}").strip("_")
                html_file = HTML_DIR / f"{safe_name}.html"
                html_file.write_text(html, encoding="utf-8")
                html_path = str(html_file.relative_to(BASE_DIR))
                kartlar = parse_cards(html, kaynak["kategori"], kaynak["sekme"], url)
                tablolar = parse_tables(html, kaynak["kategori"], kaynak["sekme"], url)
                tum_kartlar.extend(kartlar)
                tum_tablolar.extend(tablolar)
            kaynak_raporu.append(PageResult(
                kategori=kaynak["kategori"],
                sekme=kaynak["sekme"],
                url=url,
                status_code=status,
                basarili=bool(html),
                hata=hata,
                html_path=html_path,
                kart_sayisi=len(kartlar),
                tablo_sayisi=len(tablolar),
            ).__dict__)
            time.sleep(bekleme_saniye)

    kart_df = pd.DataFrame(tum_kartlar)
    tablo_df = pd.DataFrame(tum_tablolar)
    kaynak_df = pd.DataFrame(kaynak_raporu)

    kart_df.to_csv(VERI_DIR / "ham_kartlar.csv", index=False, encoding="utf-8-sig")
    tablo_df.to_csv(VERI_DIR / "ham_tablolar.csv", index=False, encoding="utf-8-sig")
    kaynak_df.to_csv(VERI_DIR / "kaynak_sayfalari.csv", index=False, encoding="utf-8-sig")

    print(f"[OK] Ham kart verisi: {len(kart_df)} kayıt -> veriler/ham_kartlar.csv")
    print(f"[OK] Ham tablo verisi: {len(tablo_df)} kayıt -> veriler/ham_tablolar.csv")
    print(f"[OK] Kaynak raporu: {len(kaynak_df)} URL -> veriler/kaynak_sayfalari.csv")
    if len(kart_df) + len(tablo_df) == 0:
        print("[UYARI] Veri yakalanamadı. Site koruma uygulamış olabilir veya HTML yapısı değişmiş olabilir.")
        print("[UYARI] veriler/kaynak_sayfalari.csv dosyasındaki HTTP durumlarını kontrol et.")


if __name__ == "__main__":
    veri_cek()
