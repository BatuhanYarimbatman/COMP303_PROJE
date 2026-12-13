# toplu tarama: sirali, threading ve multiprocessing hiz karsilastirmasi - Batuhan
# kullanim (proje klasorunde):
#   python batch/bulk_scan.py                       -> data/turkish_sms.csv (850 mesaj)
#   python batch/bulk_scan.py mesajlar.txt 20       -> txt'de her satir bir SMS, 20 kere cogalt
import csv
import importlib.util
import os
import sys
import time
from multiprocessing import Pool
from multiprocessing.pool import ThreadPool

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(KOK)
os.environ["USOM_GUNCELLEME"] = "0"  # taramada indirme yapma, yedek listeyi kullan

ISCI = os.cpu_count() or 4
VARSAYILAN_VERI = os.path.join(KOK, "data", "turkish_sms.csv")
GRAFIK = os.path.join(KOK, "analysis", "figures", "toplu_tarama_sure.png")

_server = None


def _sunucu():
    # server.py'yi dosya yolundan yukluyoruz (ayni formul: skor_hesapla).
    # Ilk cagrida ML modeli ve USOM listesi yuklenir, bu yuzden basta degil burada.
    # Windows/Mac'te her process bunu kendi icinde bir kere yapar.
    global _server
    if _server is None:
        os.environ["USOM_GUNCELLEME"] = "0"
        yol = os.path.join(KOK, "server", "server.py")
        spec = importlib.util.spec_from_file_location("sms_sunucu", yol)
        _server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_server)
    return _server


def skor_hesapla(text):
    return _sunucu().skor_hesapla(text)


def mesajlari_oku(yol):
    # .csv ise "text" sutunu, degilse her satir bir mesaj
    # utf-8-sig: Excel'in koydugu BOM karakterini de siler
    with open(yol, encoding="utf-8-sig", newline="") as dosya:
        if yol.lower().endswith(".csv"):
            return [s["text"].strip() for s in csv.DictReader(dosya) if s.get("text", "").strip()]
        return [satir.strip() for satir in dosya if satir.strip()]


def sirali(mesajlar):
    return [skor_hesapla(m) for m in mesajlar]


def threadli(mesajlar):
    with ThreadPool(ISCI) as havuz:
        return havuz.map(skor_hesapla, mesajlar)


def _isci_hazirla():
    _sunucu()  # her isci process model ve listeyi baslangicta yukler


def _hazir(_):
    return os.getpid()


def processli(mesajlar):
    # iki sure dondurur: havuzun acilmasi (model yukleme dahil) ve asil tarama.
    # Windows/Mac'te process'ler "spawn" ile bastan acildigi icin ilki buyuk olabilir.
    t0 = time.perf_counter()
    with Pool(ISCI, initializer=_isci_hazirla) as havuz:
        havuz.map(_hazir, range(ISCI * 4), chunksize=1)  # tum isciler acilsin
        t1 = time.perf_counter()
        sonuc = havuz.map(skor_hesapla, mesajlar, chunksize=50)
        t2 = time.perf_counter()
    return sonuc, t1 - t0, t2 - t1


def csv_yaz(yol, mesajlar, sonuclar):
    # utf-8-sig: Excel turkce karakterleri dogru gostersin
    with open(yol, "w", newline="", encoding="utf-8-sig") as dosya:
        yazici = csv.writer(dosya)
        yazici.writerow(["mesaj", "skor", "seviye", "gerekceler"])
        for mesaj, s in zip(mesajlar, sonuclar):
            if mesaj.startswith(("=", "+", "-", "@")):
                mesaj = "'" + mesaj  # Excel formul sanmasin
            yazici.writerow([mesaj, s["score"], s["level"], "; ".join(s["reasons"])])


def grafik_ciz(sureler, adet, yol=GRAFIK):
    import matplotlib
    matplotlib.use("Agg")  # ekransiz da calissin
    import matplotlib.pyplot as plt

    isimler = list(sureler)
    degerler = [sureler[i] for i in isimler]
    renkler = ["#888888", "#e69f00", "#2a9d8f", "#bbbbbb"][:len(isimler)]
    sekil, eksen = plt.subplots(figsize=(7, 4))
    cubuklar = eksen.bar(isimler, degerler, color=renkler)
    eksen.bar_label(cubuklar, labels=[f"{d:.2f} sn" for d in degerler])
    eksen.set_ylabel("Süre (saniye)")
    eksen.set_title(f"Toplu tarama süresi: {adet} mesaj, {ISCI} işçi")
    eksen.spines[["top", "right"]].set_visible(False)
    plt.setp(eksen.get_xticklabels(), fontsize=8)
    sekil.tight_layout()
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    sekil.savefig(yol, dpi=150)
    plt.close(sekil)


def main():
    yol = sys.argv[1] if len(sys.argv) > 1 else VARSAYILAN_VERI
    if not os.path.exists(yol):
        print("dosya bulunamadi:", yol)
        return
    mesajlar = mesajlari_oku(yol)
    if not mesajlar:
        print("dosyada mesaj yok")
        return
    tekrar = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    cok = mesajlar * tekrar  # olcum anlamli olsun diye cogaltilabilir

    print(len(cok), "mesaj,", ISCI, "isci")
    _sunucu()  # modeli bir kere yukle ki ilk olcum yuklemeyi icermesin
    sureler = {}
    for ad, fonksiyon in [("sirali", sirali), ("threading", threadli)]:
        baslangic = time.perf_counter()
        sonuclar = fonksiyon(cok)
        sureler[ad] = time.perf_counter() - baslangic
        print(f"{ad:28} {sureler[ad]:.2f} sn")

    sonuclar, acilis, tarama = processli(cok)
    sureler["multiprocessing\n(sadece tarama)"] = tarama
    sureler["multiprocessing\n(açılış dahil)"] = acilis + tarama
    print(f"{'multiprocessing (tarama)':28} {tarama:.2f} sn")
    print(f"{'multiprocessing (acilis)':28} {acilis:.2f} sn  (havuz + her iscide model yukleme)")

    csv_yaz("tarama_sonucu.csv", mesajlar, sonuclar[:len(mesajlar)])
    grafik_ciz(sureler, len(cok))
    print("sonuclar: tarama_sonucu.csv")
    print("grafik  :", GRAFIK)


if __name__ == "__main__":  # multiprocessing icin sart (Windows ve Mac)
    main()
