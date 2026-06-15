"""TheSkyLive - Analiz ve Görselleştirme Aşaması."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
VERI_DIR = BASE_DIR / "veriler"
GORSel_DIR = BASE_DIR / "gorseller"
GORSel_DIR.mkdir(exist_ok=True)


def read_clean() -> pd.DataFrame:
    path = VERI_DIR / "temiz_veri.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def bar_plot(series: pd.Series, title: str, xlabel: str, ylabel: str, output: str, top_n: int = 15) -> None:
    data = series.dropna().head(top_n)
    if data.empty:
        return
    plt.figure(figsize=(12, 6))
    data.plot(kind="bar")
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.xticks(rotation=35, ha="right")
    plt.tight_layout()
    plt.savefig(GORSel_DIR / output, dpi=180)
    plt.close()


def analiz_yap() -> None:
    print("=== ANALİZ VE GÖRSELLEŞTİRME AŞAMASI ===")
    df = read_clean()
    if df.empty:
        pd.DataFrame([{"uyari": "Temiz veri boş. Önce python main.py ile veri çekmeyi deneyin."}]).to_csv(
            VERI_DIR / "analiz_ozeti.csv", index=False, encoding="utf-8-sig"
        )
        print("[UYARI] Temiz veri boş olduğu için grafik üretilemedi.")
        return

    df["magnitude"] = pd.to_numeric(df.get("magnitude"), errors="coerce")
    ozet = {
        "toplam_kayit": len(df),
        "kategori_sayisi": int(df["kategori"].nunique()),
        "kaynak_url_sayisi": int(df["kaynak_url"].nunique()),
        "magnitude_olan_kayit": int(df["magnitude"].notna().sum()),
        "ortalama_magnitude": round(float(df["magnitude"].mean()), 2) if df["magnitude"].notna().any() else None,
        "en_parlak_nesne": df.sort_values("magnitude").iloc[0]["nesne_adi"] if df["magnitude"].notna().any() else "Yok",
    }
    pd.DataFrame([ozet]).to_csv(VERI_DIR / "analiz_ozeti.csv", index=False, encoding="utf-8-sig")

    bar_plot(df["kategori"].value_counts(), "Kategoriye Göre Kayıt Sayısı", "Kategori", "Kayıt", "kategori_dagilimi.png")
    if df["magnitude"].notna().any():
        top = df.dropna(subset=["magnitude"]).sort_values("magnitude").head(15).set_index("nesne_adi")["magnitude"]
        bar_plot(top, "En Parlak 15 Gök Cismi (Düşük Magnitude Daha Parlak)", "Nesne", "Magnitude", "en_parlak_15.png", top_n=15)
        plt.figure(figsize=(12, 6))
        df["magnitude"].dropna().plot(kind="hist", bins=20)
        plt.title("Magnitude Dağılımı")
        plt.xlabel("Magnitude")
        plt.ylabel("Frekans")
        plt.tight_layout()
        plt.savefig(GORSel_DIR / "magnitude_histogram.png", dpi=180)
        plt.close()
    print("[OK] Analiz özeti ve grafikler üretildi.")


if __name__ == "__main__":
    analiz_yap()
