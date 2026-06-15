from veri_cekme import veri_cek
from veri_temizleme import temizle_ve_kaydet
from analiz import analiz_yap


def main():
    veri_cek()
    temizle_ve_kaydet()
    analiz_yap()
    print("\n[TAMAM] Proje adımları bitti.")
    print("Web dashboard için: streamlit run app.py")


if __name__ == "__main__":
    main()
