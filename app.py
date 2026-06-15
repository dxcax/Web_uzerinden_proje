from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
VERI_DIR = BASE_DIR / "veriler"
GORSel_DIR = BASE_DIR / "gorseller"

st.set_page_config(
    page_title="TheSkyLive Uzay Verileri Analizi",
    page_icon="☄️",
    layout="wide",
)

st.markdown(
    """
    <style>
        .stApp {background: radial-gradient(circle at top left, #15213d 0%, #050713 45%, #02030a 100%); color: #f5f7ff;}
        .hero {padding: 26px 28px; border-radius: 22px; background: linear-gradient(135deg, rgba(25,43,85,.95), rgba(7,10,24,.95)); border: 1px solid rgba(95,180,255,.25); box-shadow: 0 0 30px rgba(58,139,255,.18);}
        .hero h1 {font-size: 42px; margin: 0; color: #fff;}
        .hero p {font-size: 17px; color: #cfd8ff; margin-top: 10px;}
        .metric-card {background: rgba(18,25,45,.88); border: 1px solid rgba(255,181,65,.22); border-radius: 18px; padding: 18px;}
        .section-title {font-size: 28px; font-weight: 800; color: #ffbd4a; margin-top: 36px; margin-bottom: 10px;}
        .source-box {background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.12); border-radius: 16px; padding: 14px;}
        .note-box {background: rgba(255, 189, 74, .10); border-left: 4px solid #ffbd4a; border-radius: 12px; padding: 12px 14px; color: #fff3d2; margin: 10px 0 18px 0;}
        .small-muted {color:#aeb8d6; font-size: 14px;}
        div[data-testid="stMetricValue"] {font-size: 30px; color: #57e3ff;}
        div[data-testid="stMetricLabel"] {color: #f7c866;}
    </style>
    """,
    unsafe_allow_html=True,
)

COLOR_MAP = {
    "Kuyruklu Yıldızlar": "#22d3ee",
    "Asteroidler ve Cüce Gezegenler": "#f59e0b",
    "Yakın Dünya Cisimleri": "#ef4444",
    "Gezegenler ve Büyük Gök Cisimleri": "#8b5cf6",
    "HTML kart": "#10b981",
    "HTML tablo": "#f97316",
}


PLOT_BG = "#0d1117"
PAPER_BG = "#0d1117"
FONT_COLOR = "#f5f7ff"
GRID_COLOR = "rgba(255,255,255,.14)"


def apply_plot_style(fig, height: int = 480, xangle: int | None = None):
    """Grafikleri okunabilir ve karanlık temaya uyumlu hale getirir."""
    fig.update_layout(
        height=height,
        plot_bgcolor=PLOT_BG,
        paper_bgcolor=PAPER_BG,
        font=dict(color=FONT_COLOR, size=13),
        title_font=dict(color="#ffffff", size=18),
        legend=dict(font=dict(color=FONT_COLOR), bgcolor="rgba(0,0,0,0)"),
        margin=dict(l=40, r=30, t=70, b=90),
    )
    fig.update_xaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR, tickfont=dict(color=FONT_COLOR))
    fig.update_yaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR, tickfont=dict(color=FONT_COLOR))
    if xangle is not None:
        fig.update_xaxes(tickangle=xangle)
    return fig


def add_source_page_columns(data: pd.DataFrame) -> pd.DataFrame:
    """Kaynak URL'den sayfa numarası ve ana sayfa bilgisini çıkarır."""
    out = data.copy()
    if "kaynak_url" not in out.columns:
        return out
    out["kaynak_sayfasi"] = out["kaynak_url"].astype(str).str.replace("https://theskylive.com/", "", regex=False)
    out["sayfa_no"] = out["kaynak_url"].astype(str).str.extract(r"[?&]p=(\d+)")[0].fillna("1")
    return out


def load_csv(name: str) -> pd.DataFrame:
    path = VERI_DIR / name
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


@st.cache_data
def load_data():
    clean = load_csv("temiz_veri.csv")
    kaynak = load_csv("kaynak_sayfalari.csv")
    kaynak_haritasi = load_csv("kaynak_haritasi.csv")
    ham_kartlar = load_csv("ham_kartlar.csv")
    ham_tablolar = load_csv("ham_tablolar.csv")
    analiz = load_csv("analiz_ozeti.csv")
    if not clean.empty:
        numeric_cols = [
            "magnitude", "coma_diameter_arcmin", "tail_length_arcmin",
            "close_approach_distance_km", "lunar_distance_ld",
            "astronomical_units_au", "approach_relative_speed_kms",
        ]
        for col in numeric_cols:
            if col in clean.columns:
                clean[col] = pd.to_numeric(clean[col], errors="coerce")
    return clean, kaynak, kaynak_haritasi, ham_kartlar, ham_tablolar, analiz


df, kaynak_df, kaynak_haritasi, ham_kartlar, ham_tablolar, analiz_df = load_data()

st.markdown(
    """
    <div class="hero">
        <h1>☄️ TheSkyLive Uzay Verileri Web Scraping Dashboard</h1>
        <p>Comets, asteroids, near-earth objects ve planets sekmelerinden Python ile çekilen verilerin temizlenmesi, saklanması, analizi ve görselleştirilmesi.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if df.empty:
    st.error("Temiz veri bulunamadı veya veri boş. Önce terminalde `python main.py` çalıştır.")
    st.info("Bu proje random veri üretmez. Site veri döndürmezse kaynak raporunda HTTP durumları görünür.")
    if not kaynak_df.empty:
        st.dataframe(kaynak_df, use_container_width=True)
    st.stop()

with st.sidebar:
    st.header("🔎 Filtreler")
    st.caption(" Filtrelemek istersen aşağıdan seçim yap.")

    kategoriler = sorted(df["kategori"].dropna().unique().tolist())
    secili_kategoriler = st.multiselect("Kategori", kategoriler, default=[], placeholder="Filtrelemek için kategori seç")

    veri_tipleri = sorted(df["veri_tipi"].dropna().unique().tolist()) if "veri_tipi" in df.columns else []
    secili_tipler = st.multiselect("Veri tipi", veri_tipleri, default=[], placeholder="Filtrelemek için veri tipi seç")

    kaynaklar = sorted(df["kaynak_url"].dropna().unique().tolist())
    secili_kaynaklar = st.multiselect("Kaynak URL", kaynaklar, default=[], placeholder="Filtrelemek için kaynak URL seç")

    arama = st.text_input("Nesne adı ara", "")

    mag_range = None
    magnitude_filtre_aktif = st.checkbox("Magnitude aralığı ile filtrele", value=False)
    if magnitude_filtre_aktif:
        mag_min = float(df["magnitude"].min()) if df["magnitude"].notna().any() else 0.0
        mag_max = float(df["magnitude"].max()) if df["magnitude"].notna().any() else 1.0
        if mag_min < mag_max:
            mag_range = st.slider("Magnitude aralığı", mag_min, mag_max, (mag_min, mag_max))

filtered = df.copy()
if secili_kategoriler:
    filtered = filtered[filtered["kategori"].isin(secili_kategoriler)]
if secili_tipler and "veri_tipi" in filtered.columns:
    filtered = filtered[filtered["veri_tipi"].isin(secili_tipler)]
if secili_kaynaklar:
    filtered = filtered[filtered["kaynak_url"].isin(secili_kaynaklar)]
if arama.strip():
    filtered = filtered[filtered["nesne_adi"].astype(str).str.contains(arama.strip(), case=False, na=False)]
if mag_range is not None and filtered["magnitude"].notna().any():
    filtered = filtered[(filtered["magnitude"].isna()) | ((filtered["magnitude"] >= mag_range[0]) & (filtered["magnitude"] <= mag_range[1]))]

filtered = add_source_page_columns(filtered)
st.markdown(
    f"""<div class="note-box">
    Şu an grafiklerde <b>{len(filtered):,}</b> kayıt kullanılıyor. Bazı özel alanlar
    (örnek: coma çapı / kuyruk uzunluğu) TheSkyLive'da sadece belirli kuyruklu yıldız kartlarında bulunduğu için
    o grafiklerde kayıt sayısı doğal olarak daha az olabilir. Genel grafikler ise tüm temiz veriyi kullanır.
    </div>""",
    unsafe_allow_html=True,
)

st.markdown('<div class="section-title">1. Genel Özet</div>', unsafe_allow_html=True)
col1, col2, col3, col4 = st.columns(4)
col1.metric("Toplam Kayıt", f"{len(filtered):,}")
col2.metric("Kategori", filtered["kategori"].nunique())
col3.metric("Kaynak URL", filtered["kaynak_url"].nunique())
col4.metric("Magnitude Olan Kayıt", int(filtered["magnitude"].notna().sum()))

st.markdown('<div class="section-title">2. Hangi Sekmeden Hangi Veri Çekildi?</div>', unsafe_allow_html=True)
st.write("Aşağıdaki tablo, hocaya veya kendine kontrol için hangi TheSkyLive sekmesinden hangi alanların toplandığını gösterir.")
if not kaynak_haritasi.empty:
    st.dataframe(kaynak_haritasi, use_container_width=True, hide_index=True)
else:
    st.warning("kaynak_haritasi.csv bulunamadı.")

st.markdown('<div class="section-title">3. Kaynak URL Kontrol Raporu</div>', unsafe_allow_html=True)
st.write("Bu bölümde her URL'nin HTTP durumu, kaç HTML kart ve kaç HTML tablo verdiği görülür. Kontrol etmek için URL'leri tarayıcıda açabilirsin.")
if not kaynak_df.empty:
    st.dataframe(kaynak_df, use_container_width=True, hide_index=True)
else:
    st.warning("kaynak_sayfalari.csv bulunamadı.")

st.markdown('<div class="section-title">4. Kategori, Veri Tipi ve Kaynak Dağılımı</div>', unsafe_allow_html=True)
st.write("Bu bölüm tüm kayıtları kullanır; sadece ilk 20 satırla sınırlı değildir.")
c1, c2 = st.columns(2)
with c1:
    cat_counts = filtered["kategori"].value_counts().reset_index()
    cat_counts.columns = ["kategori", "kayit"]
    fig = px.bar(cat_counts, x="kategori", y="kayit", color="kategori", color_discrete_map=COLOR_MAP, title="Tüm Kayıtların Kategori Dağılımı")
    fig.update_layout(xaxis_title="Kategori", yaxis_title="Kayıt", showlegend=False)
    st.plotly_chart(apply_plot_style(fig, height=470, xangle=-20), use_container_width=True)
with c2:
    if "veri_tipi" in filtered.columns:
        type_counts = filtered["veri_tipi"].value_counts().reset_index()
        type_counts.columns = ["veri_tipi", "kayit"]
        fig = px.bar(type_counts, x="veri_tipi", y="kayit", color="veri_tipi", color_discrete_map=COLOR_MAP, title="HTML Kart / HTML Tablo Kayıt Sayısı")
        fig.update_layout(xaxis_title="Veri tipi", yaxis_title="Kayıt", showlegend=False)
        st.plotly_chart(apply_plot_style(fig, height=470), use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    if "kaynak_sayfasi" in filtered.columns:
        source_counts = filtered["kaynak_sayfasi"].value_counts().reset_index().head(25)
        source_counts.columns = ["kaynak_sayfasi", "kayit"]
        fig = px.bar(source_counts, x="kayit", y="kaynak_sayfasi", orientation="h", title="Kaynak Sayfaya Göre Kayıt Sayısı")
        fig.update_layout(xaxis_title="Kayıt", yaxis_title="Kaynak sayfa")
        fig.update_yaxes(categoryorder="total ascending")
        st.plotly_chart(apply_plot_style(fig, height=560), use_container_width=True)
with c4:
    page_counts = filtered.groupby(["kategori", "sayfa_no"], dropna=False).size().reset_index(name="kayit") if "sayfa_no" in filtered.columns else pd.DataFrame()
    if not page_counts.empty:
        fig = px.bar(page_counts, x="sayfa_no", y="kayit", color="kategori", color_discrete_map=COLOR_MAP, barmode="group", title="Sayfa Numarasına Göre Kayıt Sayısı")
        fig.update_layout(xaxis_title="Sayfa", yaxis_title="Kayıt")
        st.plotly_chart(apply_plot_style(fig, height=560), use_container_width=True)

st.markdown('<div class="section-title">5. Parlaklık / Magnitude Analizi</div>', unsafe_allow_html=True)
st.caption("Astronomide magnitude değeri düşük olan nesne daha parlak görünür. Burada dağılım grafikleri tüm sayısal magnitude kayıtlarını kullanır.")
mag_df = filtered.dropna(subset=["magnitude"]).copy()
if mag_df.empty:
    st.warning("Bu filtrede sayısal magnitude verisi yok.")
else:
    c1, c2 = st.columns(2)
    with c1:
        top_bright = mag_df.sort_values("magnitude").head(60)
        fig = px.bar(top_bright, x="nesne_adi", y="magnitude", color="kategori", color_discrete_map=COLOR_MAP, title="En Parlak 60 Gök Cismi")
        fig.update_layout(xaxis_title="Nesne", yaxis_title="Magnitude")
        st.plotly_chart(apply_plot_style(fig, height=620, xangle=-75), use_container_width=True)
    with c2:
        fig = px.histogram(mag_df, x="magnitude", color="kategori", color_discrete_map=COLOR_MAP, nbins=45, title="Magnitude Dağılımı - Tüm Kayıtlar")
        fig.update_layout(xaxis_title="Magnitude", yaxis_title="Frekans", bargap=0.04)
        st.plotly_chart(apply_plot_style(fig, height=620), use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        fig = px.box(mag_df, x="kategori", y="magnitude", color="kategori", color_discrete_map=COLOR_MAP, points="all", title="Kategoriye Göre Magnitude Yayılımı")
        fig.update_layout(xaxis_title="Kategori", yaxis_title="Magnitude", showlegend=False)
        st.plotly_chart(apply_plot_style(fig, height=540, xangle=-20), use_container_width=True)
    with c4:
        mag_by_source = mag_df.groupby(["kategori", "sayfa_no"], dropna=False)["magnitude"].agg(["count", "mean"]).reset_index()
        if not mag_by_source.empty:
            fig = px.scatter(
                mag_by_source, x="sayfa_no", y="mean", size="count", color="kategori",
                color_discrete_map=COLOR_MAP, title="Sayfa Bazında Ortalama Magnitude",
                hover_data={"count": True, "mean": ':.2f'}
            )
            fig.update_layout(xaxis_title="Sayfa", yaxis_title="Ortalama magnitude")
            st.plotly_chart(apply_plot_style(fig, height=540), use_container_width=True)

st.markdown('<div class="section-title">6. Yakın Dünya Cisimleri / Close Approach Analizi</div>', unsafe_allow_html=True)
neo_df = filtered[filtered["kategori"].astype(str).str.contains("Yakın Dünya|Near Earth", case=False, na=False)].copy()
if neo_df.empty:
    st.info("Bu filtrede Yakın Dünya Cismi kaydı yok.")
else:
    mesafe_sayisi = int(neo_df.get("close_approach_distance_km", pd.Series(dtype=float)).notna().sum())
    hiz_sayisi = int(neo_df.get("approach_relative_speed_kms", pd.Series(dtype=float)).notna().sum())
    tarih_sayisi = int(neo_df.get("close_approach_date_raw", pd.Series(dtype=str)).astype(str).replace("nan", "").str.len().gt(0).sum())
    st.markdown(
        f"""<div class="small-muted">
        Yakın Dünya Cismi kayıt sayısı: <b>{len(neo_df):,}</b>.
        Yakın geçiş tarihi dolu kayıt: <b>{tarih_sayisi}</b>,
        mesafe (km) dolu kayıt: <b>{mesafe_sayisi}</b>,
        hız (km/s) dolu kayıt: <b>{hiz_sayisi}</b>.
        Bu alanlar TheSkyLive <b>Objects > Near Earth Objects</b> tablosundan alınır.
        </div>""",
        unsafe_allow_html=True,
    )

    n1, n2 = st.columns(2)
    with n1:
        nearest = neo_df.dropna(subset=["close_approach_distance_km"]).sort_values("close_approach_distance_km").head(50)
        if not nearest.empty:
            fig = px.bar(
                nearest, x="nesne_adi", y="close_approach_distance_km",
                hover_data=[c for c in ["close_approach_date_raw", "lunar_distance_ld", "astronomical_units_au"] if c in nearest.columns],
                title="Dünya'ya En Yakın Geçen 50 Cisim - Mesafe (km)",
            )
            fig.update_layout(xaxis_title="Asteroid / NEO", yaxis_title="Yakın geçiş mesafesi (km)")
            st.plotly_chart(apply_plot_style(fig, height=620, xangle=-75), use_container_width=True)
        else:
            st.warning("Yakın Dünya Cisimleri tablosundan mesafe (km) alanı yakalanmadı. Ham Tablolar bölümünde kolon adlarını kontrol et.")
    with n2:
        fastest = neo_df.dropna(subset=["approach_relative_speed_kms"]).sort_values("approach_relative_speed_kms", ascending=False).head(50)
        if not fastest.empty:
            fig = px.bar(
                fastest, x="nesne_adi", y="approach_relative_speed_kms",
                hover_data=[c for c in ["close_approach_date_raw", "close_approach_distance_km", "lunar_distance_ld"] if c in fastest.columns],
                title="En Hızlı Yakın Geçişler - Relative Speed (km/s)",
            )
            fig.update_layout(xaxis_title="Asteroid / NEO", yaxis_title="Yaklaşım hızı (km/s)")
            st.plotly_chart(apply_plot_style(fig, height=620, xangle=-75), use_container_width=True)
        else:
            st.warning("Yakın Dünya Cisimleri tablosundan hız (km/s) alanı yakalanmadı. Ham Tablolar bölümünde kolon adlarını kontrol et.")

    n3, n4 = st.columns(2)
    with n3:
        scatter = neo_df.dropna(subset=["lunar_distance_ld", "approach_relative_speed_kms"])
        if not scatter.empty:
            fig = px.scatter(
                scatter, x="lunar_distance_ld", y="approach_relative_speed_kms",
                size="close_approach_distance_km" if "close_approach_distance_km" in scatter.columns else None,
                hover_name="nesne_adi",
                hover_data=[c for c in ["close_approach_date_raw", "astronomical_units_au"] if c in scatter.columns],
                title="Lunar Distance - Yaklaşım Hızı İlişkisi",
            )
            fig.update_layout(xaxis_title="Ay uzaklığı (LD)", yaxis_title="Yaklaşım hızı (km/s)")
            st.plotly_chart(apply_plot_style(fig, height=540), use_container_width=True)
    with n4:
        page_neo = neo_df.groupby("sayfa_no").size().reset_index(name="kayit") if "sayfa_no" in neo_df.columns else pd.DataFrame()
        if not page_neo.empty:
            fig = px.bar(page_neo, x="sayfa_no", y="kayit", title="Yakın Dünya Cisimleri - Sayfa Bazında Kayıt")
            fig.update_layout(xaxis_title="Sayfa", yaxis_title="Kayıt")
            st.plotly_chart(apply_plot_style(fig, height=540), use_container_width=True)

    neo_cols = [
        "nesne_adi", "close_approach_date_raw", "close_approach_distance_km",
        "lunar_distance_ld", "astronomical_units_au", "approach_relative_speed_kms",
        "kaynak_url", "kaynak_detayi"
    ]
    neo_cols = [c for c in neo_cols if c in neo_df.columns]
    st.dataframe(neo_df[neo_cols], use_container_width=True, height=360)

st.markdown('<div class="section-title">7. Kuyruklu Yıldız ve Özel Alan Analizleri</div>', unsafe_allow_html=True)
comet_df = filtered[filtered["kategori"].astype(str).str.contains("Kuyruk", case=False, na=False)].copy()
if comet_df.empty:
    st.info("Bu filtrede kuyruklu yıldız kaydı yok.")
else:
    st.markdown(
        f"""<div class="small-muted">
        Kuyruklu yıldız kayıt sayısı: <b>{len(comet_df):,}</b>.
        Coma çapı sayısal olan: <b>{int(comet_df.get('coma_diameter_arcmin', pd.Series(dtype=float)).notna().sum())}</b>,
        kuyruk uzunluğu sayısal olan: <b>{int(comet_df.get('tail_length_arcmin', pd.Series(dtype=float)).notna().sum())}</b>.
        TheSkyLive her kuyruklu yıldız için bu iki özel alanı vermediği için aşağıdaki özel grafiklerde veri sayısı daha az olabilir.
        </div>""",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        comet_mag = comet_df.dropna(subset=["magnitude"]).sort_values("magnitude").head(80)
        if not comet_mag.empty:
            fig = px.bar(comet_mag, x="nesne_adi", y="magnitude", color="sayfa_no", title="Kuyruklu Yıldızlar - İlk 80 Magnitude Kaydı")
            fig.update_layout(xaxis_title="Kuyruklu yıldız", yaxis_title="Magnitude")
            st.plotly_chart(apply_plot_style(fig, height=620, xangle=-75), use_container_width=True)
        else:
            st.info("Kuyruklu yıldızlarda sayısal magnitude yakalanmadı.")
    with c2:
        comet_page = comet_df.groupby("sayfa_no").size().reset_index(name="kayit") if "sayfa_no" in comet_df.columns else pd.DataFrame()
        if not comet_page.empty:
            fig = px.bar(comet_page, x="sayfa_no", y="kayit", title="Kuyruklu Yıldızlarda Sayfa Bazında Kayıt Sayısı")
            fig.update_layout(xaxis_title="Sayfa", yaxis_title="Kayıt")
            st.plotly_chart(apply_plot_style(fig, height=620), use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        coma = comet_df.dropna(subset=["coma_diameter_arcmin"]).sort_values("coma_diameter_arcmin", ascending=False).head(40)
        if not coma.empty:
            fig = px.bar(coma, x="nesne_adi", y="coma_diameter_arcmin", color="magnitude", title="Coma Çapı Olan Kuyruklu Yıldızlar")
            fig.update_layout(xaxis_title="Kuyruklu Yıldız", yaxis_title="Coma çapı (arcmin)")
            st.plotly_chart(apply_plot_style(fig, height=520, xangle=-70), use_container_width=True)
        else:
            st.info("Coma çapı sayısal veri olarak yakalanmadı.")
    with c4:
        tail = comet_df.dropna(subset=["tail_length_arcmin"]).sort_values("tail_length_arcmin", ascending=False).head(40)
        if not tail.empty:
            fig = px.bar(tail, x="nesne_adi", y="tail_length_arcmin", color="magnitude", title="Kuyruk Uzunluğu Olan Kuyruklu Yıldızlar")
            fig.update_layout(xaxis_title="Kuyruklu Yıldız", yaxis_title="Kuyruk uzunluğu (arcmin)")
            st.plotly_chart(apply_plot_style(fig, height=520, xangle=-70), use_container_width=True)
        else:
            st.info("Kuyruk uzunluğu sayısal veri olarak yakalanmadı.")

st.markdown('<div class="section-title">8. Kategoriye Özel Temiz Veri Tabloları</div>', unsafe_allow_html=True)
st.write(
    "Bu bölümde tek bir karma tablo yerine her TheSkyLive sekmesinin kendi alanlarına göre tablo gösterilir. "
    "Böylece Yakın Dünya Cisimleri için yakın geçiş mesafesi/hızı, Kuyruklu Yıldızlar için coma/kuyruk bilgileri, "
    "Gezegenler için koordinat/parlaklık bilgileri ayrı ayrı ve daha okunabilir görünür."
)

def present_cols(data: pd.DataFrame, cols: list[str]) -> list[str]:
    """Sadece tabloda gerçekten bulunan ve en az bir dolu değeri olan kolonları döndürür."""
    available = []
    for col in cols:
        if col not in data.columns:
            continue
        series = data[col]
        if series.dropna().astype(str).str.strip().replace({"": pd.NA, "None": pd.NA, "nan": pd.NA}).dropna().empty:
            continue
        available.append(col)
    return available


def category_frame(data: pd.DataFrame, pattern: str) -> pd.DataFrame:
    if "kategori" not in data.columns:
        return pd.DataFrame()
    return data[data["kategori"].astype(str).str.contains(pattern, case=False, na=False)].copy()


def show_clean_category_table(title: str, data: pd.DataFrame, cols: list[str], info: str) -> None:
    st.markdown(f"#### {title}")
    st.caption(info)
    if data.empty:
        st.info("Bu filtrede bu kategoriye ait kayıt yok.")
        return
    table_cols = present_cols(data, cols)
    if not table_cols:
        st.warning("Bu kategori için gösterilecek dolu kolon bulunamadı. Ham veri kontrolünden kaynak satırını inceleyebilirsin.")
        return
    display_df = data[table_cols].copy()
    st.caption(f"Gösterilen kayıt: {len(display_df):,} | Gösterilen kolon: {len(table_cols)}")
    st.dataframe(display_df, use_container_width=True, height=420)

comets_clean = category_frame(filtered, "Kuyruk")
asteroids_clean = category_frame(filtered, "Asteroid|Cüce|Dwarf")
neo_clean = category_frame(filtered, "Yakın Dünya|Near Earth")
planets_clean = category_frame(filtered, "Gezegenler ve Büyük|Planets")

tab_comet, tab_asteroid, tab_neo, tab_planet, tab_all = st.tabs([
    "Kuyruklu Yıldızlar",
    "Asteroidler ve Cüce Gezegenler",
    "Yakın Dünya Cisimleri",
    "Gezegenler ve Büyük Gök Cisimleri",
    "Genel Kontrol",
])

with tab_comet:
    show_clean_category_table(
        "Kuyruklu Yıldızlar - Comets Sekmesi",
        comets_clean,
        [
            "nesne_adi", "magnitude", "magnitude_raw", "coma_diameter_arcmin",
            "tail_length_arcmin", "observation_date_raw", "apparent_coordinates",
            "j2000_coordinates", "constellation", "kaynak_url", "kaynak_detayi"
        ],
        "Sitedeki comet kartlarından alınan alanlar: ad, magnitude, coma diameter, tail length, observation date, apparent/J2000 koordinatları ve takımyıldız."
    )

with tab_asteroid:
    show_clean_category_table(
        "Asteroidler ve Cüce Gezegenler - Asteroids and Dwarf Planets Sekmesi",
        asteroids_clean,
        [
            "nesne_adi", "magnitude", "magnitude_raw", "distance_raw",
            "apparent_coordinates", "j2000_coordinates", "constellation",
            "kaynak_url", "kaynak_detayi"
        ],
        "Bu sekmede site kartlarından ad, magnitude/parlaklık, varsa uzaklık metni, apparent/J2000 koordinatları ve takımyıldız bilgisi alınır."
    )

with tab_neo:
    show_clean_category_table(
        "Yakın Dünya Cisimleri - Near Earth Objects Tablosu",
        neo_clean,
        [
            "nesne_adi", "close_approach_date_raw", "close_approach_distance_km",
            "lunar_distance_ld", "astronomical_units_au", "approach_relative_speed_kms",
            "kaynak_url", "kaynak_detayi"
        ],
        "Bu sekme kart değil HTML tablo mantığıyla gelir: Asteroid Name, Date and Time of Closest Approach, Kilometers, LD, AU ve Relative Speed km/s alanları gösterilir."
    )

with tab_planet:
    show_clean_category_table(
        "Gezegenler ve Büyük Gök Cisimleri - Planets Sekmesi",
        planets_clean,
        [
            "nesne_adi", "magnitude", "magnitude_raw",
            "apparent_coordinates", "j2000_coordinates", "constellation",
            "kaynak_url", "kaynak_detayi"
        ],
        "Planets sekmesinde Sun, Moon ve gezegen kartlarından ad, magnitude ve gökyüzü koordinatları alınır."
    )

with tab_all:
    st.caption("Genel kontrol tablosu sadece temel alanları gösterir. Kategoriye özel ayrıntılar için yukarıdaki sekmeleri kullan.")
    show_cols = [
        "kategori", "nesne_adi", "tur", "magnitude",
        "close_approach_date_raw", "close_approach_distance_km", "lunar_distance_ld",
        "astronomical_units_au", "approach_relative_speed_kms",
        "kaynak_url", "veri_tipi"
    ]
    show_cols = present_cols(filtered, show_cols)
    if show_cols:
        st.dataframe(filtered[show_cols], use_container_width=True, height=420)
    else:
        st.info("Bu filtrede gösterilecek kayıt yok.")

st.markdown('<div class="section-title">9. Ham Veri Kontrolü</div>', unsafe_allow_html=True)
t1, t2 = st.tabs(["Ham Kartlar", "Ham Tablolar"])
with t1:
    st.write("Sitedeki kart yapılarından yakalanan ham metinler. Buradan ekran görüntüsüyle birebir kontrol yapabilirsin.")
    if not ham_kartlar.empty:
        st.dataframe(ham_kartlar, use_container_width=True, height=420)
    else:
        st.warning("Ham kart verisi yok.")
with t2:
    st.write("Sitede HTML tablo varsa, pandas.read_html ile yakalanan satırlar burada tutulur.")
    if not ham_tablolar.empty:
        st.dataframe(ham_tablolar, use_container_width=True, height=420)
    else:
        st.warning("Ham tablo verisi yok.")

st.markdown('<div class="section-title">10. Kolon / Tag Açıklamaları</div>', unsafe_allow_html=True)
aciklama = pd.DataFrame([
    ["kategori", "Verinin geldiği ana TheSkyLive bölümü: Comets, Asteroids, Near Earth Objects veya Planets."],
    ["sekme", "Sitede menüden izlenen yol. Örneğin Objects > Comets."],
    ["kaynak_url", "Verinin çekildiği gerçek URL. Kontrol için tarayıcıda açılabilir."],
    ["nesne_adi", "Gök cisminin adı. Örneğin C/2025 R3 (PANSTARRS)."],
    ["magnitude", "Sayısal parlaklık değeri. Düşük magnitude daha parlak demektir."],
    ["magnitude_raw", "Sitedeki orijinal magnitude metni. Örneğin '8.2 (Observed - COBS)'."],
    ["coma_diameter_arcmin", "Kuyruklu yıldızın coma çapı. Birim: arcminute/dakika."],
    ["tail_length_arcmin", "Kuyruk uzunluğu. Birim: arcminute/dakika."],
    ["observation_date_raw", "Sitede görünen gözlem tarihi."],
    ["apparent_coordinates", "Gökyüzündeki görünen sağ açıklık/deklinasyon koordinatı."],
    ["j2000_coordinates", "J2000 referans sistemine göre koordinat."],
    ["distance_raw", "Sitede yakalanırsa uzaklık bilgisi. Sayfanın yapısına göre metin olarak tutulur."],
    ["close_approach_raw", "Yakın Dünya Cisimleri sayfasında yakalanırsa yakın geçiş tarihi/metni."],
    ["close_approach_date_raw", "Near Earth Objects tablosundaki Date and Time of Closest Approach alanı."],
    ["close_approach_distance_km", "Near Earth Objects tablosundaki Close Approach Distance - Kilometers (km) değeri."],
    ["lunar_distance_ld", "Yakın geçiş mesafesinin Ay uzaklığı cinsinden değeri. Birim: LD."],
    ["astronomical_units_au", "Yakın geçiş mesafesinin astronomik birim cinsinden değeri. Birim: AU."],
    ["approach_relative_speed_kms", "Yakın Dünya Cisminin yaklaşım bağıl hızı. Birim: km/s."],
    ["kaynak_detayi", "Bu satırın HTML karttan mı tablodan mı geldiğini ve hangi sekmede yakalandığını açıklar."],
    ["ham_metin", "Temizleme öncesi ham kaynak metni. Doğrulama için en önemli alandır."],
], columns=["Kolon", "Açıklama"])
st.dataframe(aciklama, use_container_width=True, hide_index=True)

st.markdown('<div class="section-title">11. Proje Notu</div>', unsafe_allow_html=True)
st.success("Bu projede rastgele veri üretilmez. Dashboarddaki satırlar, TheSkyLive HTML kartları veya HTML tablolarından çekilen ham verinin temizlenmiş halidir. Bir satırı kontrol etmek için kaynak_url alanını açıp ham_metin içindeki ifadelerle karşılaştırabilirsin.")
