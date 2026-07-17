# TheSkyLive Üzerinden Güneş Sistemi Cisimlerinin Web Scraping ile Analizi

Bu proje, **Web Üzerinden Bilgiye Erişim** dersi için hazırlanmıştır. Projede TheSkyLive web sitesindeki uzay verileri Python ile çekilir, temizlenir, CSV ve SQLite veritabanına kaydedilir, analiz edilir ve Streamlit web dashboard üzerinde görselleştirilir.

## Proje konusu

**TheSkyLive Üzerinden Güneş Sistemi Cisimlerinin Web Scraping ile Toplanması, Temizlenmesi, Analizi ve Görselleştirilmesi**

## Kullanılan ana site

```text
https://theskylive.com/
```

## Hangi sekmeden hangi veriler çekiliyor?

| Sekme | URL | Çekilen veriler |
|---|---|---|
| Objects > Comets | https://theskylive.com/comets | Kuyruklu yıldız adı, Magnitude, Coma Diameter, Tail Length, Observation Date, Apparent/J2000 koordinatları, takımyıldız |
| Objects > Asteroids and Dwarf Planets | https://theskylive.com/asteroids-and-dwarf-planets | Asteroid/cüce gezegen adı, magnitude, uzaklık/konum bilgisi, Apparent/J2000 koordinatları, takımyıldız |
| Objects > Near Earth Objects | https://theskylive.com/near-earth-objects | Asteroid Name, Date and Time of Closest Approach, Kilometers, Lunar Distance, Astronomical Units, Approach Relative Speed |
| Objects > Planets | https://theskylive.com/planets | Sun, Moon ve gezegen adları; magnitude, Apparent/J2000 koordinatları ve konum/görünürlük metinleri |

Kod, bu URL'lerde sayfalama varsa `?p=2`, `?p=3` şeklinde devam eden sayfaları da denemektedir. Böylece veri miktarı tek sayfayla sınırlı kalmaz.

## Ödev adımlarına uygunluk

### 1. Veri çekme

`veri_cekme.py` dosyası `requests` ve `BeautifulSoup` kullanarak TheSkyLive sayfalarını çeker. HTML kartları ve HTML tabloları ayrıştırılır.

Çıktılar:

```text
veriler/ham_kartlar.csv
veriler/ham_tablolar.csv
veriler/kaynak_sayfalari.csv
veriler/kaynak_haritasi.csv
veriler/html_kaynaklar/*.html
```

### 2. Veri temizleme

`veri_temizleme.py` dosyası gereksiz boşlukları temizler, sayısal değerleri dönüştürür, tekrar eden kayıtları siler ve tek bir temiz veri seti üretir. Ayrıca sayfalama/form kaynaklı `Date`, `Object`, `TZ`, `Time`, `< Previous`, sayfa numarası gibi gerçek gök cismi olmayan satırları temiz veriden ayıklar.

Çıktı:

```text
veriler/temiz_veri.csv
```

### 3. Veri saklama

Temiz veri hem CSV hem de SQLite veritabanı olarak saklanır.

```text
veriler/temiz_veri.csv
veriler/theskylive.db
```

### 4. Analiz ve görselleştirme

`analiz.py` dosyası temel istatistikleri ve grafik görsellerini üretir.

Çıktılar:

```text
veriler/analiz_ozeti.csv
gorseller/kategori_dagilimi.png
gorseller/en_parlak_15.png
gorseller/magnitude_histogram.png
```

### 5. Web dashboard

`app.py` dosyası Streamlit tabanlı dashboard açar. Dashboardda filtreler, kaynak kontrol raporu, ham veri, temiz veri, grafikler ve kolon açıklamaları bulunur.

## Nasıl çalıştırılır?

Önce proje klasöründe sanal ortam oluştur:

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

Sonra veri çekme + temizleme + analiz aşamalarını çalıştır:

```powershell
python main.py
```

Dashboardu aç:

```powershell
streamlit run app.py
```

> Dikkat: Streamlit uygulaması `python app.py` ile değil, `streamlit run app.py` ile açılır.

## Veriyi nasıl kontrol edeceğim?

1. Dashboardda **Kaynak URL Kontrol Raporu** bölümüne bak.
2. İlgili satırdaki `kaynak_url` adresini tarayıcıda aç.
3. Dashboarddaki `ham_metin` alanındaki değerleri site kartındaki değerlerle karşılaştır.
4. Ayrıca `veriler/html_kaynaklar/` klasöründeki HTML dosyaları, çekildiği andaki kaynak sayfa kopyalarını içerir.

## Not

Bu projede rastgele veri üretilmez. Eğer site geçici olarak veri döndürmezse dashboard boş kalabilir; bu durumda `veriler/kaynak_sayfalari.csv` dosyasındaki HTTP durumları kontrol edilmelidir.

<img width="1917" height="1002" alt="image" src="https://github.com/user-attachments/assets/26e3affa-3e1e-429d-bd64-c455f8187d35" />

