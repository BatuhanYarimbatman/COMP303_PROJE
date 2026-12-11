# toplu tarama: sirali, threading ve multiprocessing hiz karsilastirmasi - Batuhan
# kullanim: python batch/bulk_scan.py mesajlar.txt   (her satirda bir SMS)
import csv
import os
import sys
import time
from multiprocessing import Pool
from multiprocessing.pool import ThreadPool

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(KOK)
sys.path.append(os.path.join(KOK, "server"))
os.environ["USOM_GUNCELLEME"] = "0"  # taramada indirme yapma, yedek listeyi kullan
# noinspection PyUnresolvedReferences
from server import skor_hesapla  # sunucuyla ayni formul

ISCI = os.cpu_count() or 4


def sirali(mesajlar):
    return [skor_hesapla(m) for m in mesajlar]


def threadli(mesajlar):
    with ThreadPool(ISCI) as havuz:
        return havuz.map(skor_hesapla, mesajlar)


def processli(mesajlar):
    with Pool(ISCI) as havuz:
        return havuz.map(skor_hesapla, mesajlar, chunksize=100)


def csv_yaz(yol, mesajlar, sonuclar):
    # utf-8-sig: Excel turkce karakterleri dogru gostersin
    with open(yol, "w", newline="", encoding="utf-8-sig") as dosya:
        yazici = csv.writer(dosya)
        yazici.writerow(["mesaj", "skor", "seviye", "gerekceler"])
        for mesaj, s in zip(mesajlar, sonuclar):
            if mesaj.startswith(("=", "+", "-", "@")):
                mesaj = "'" + mesaj  # Excel formul sanmasin
            yazici.writerow([mesaj, s["score"], s["level"], "; ".join(s["reasons"])])


def main():
    if len(sys.argv) < 2:
        print("kullanim: python batch/bulk_scan.py mesajlar.txt [tekrar]")
        return
    with open(sys.argv[1], encoding="utf-8-sig") as dosya:
        mesajlar = [satir.strip() for satir in dosya if satir.strip()]
    if not mesajlar:
        print("dosyada mesaj yok")
        return
    # olcum anlamli olsun diye mesajlar cogaltilabilir
    tekrar = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    cok = mesajlar * tekrar

    print(len(cok), "mesaj,", ISCI, "isci")
    for ad, fonksiyon in [("sirali", sirali), ("threading", threadli),
                          ("multiprocessing", processli)]:
        baslangic = time.perf_counter()
        sonuclar = fonksiyon(cok)
        print(f"{ad:16} {time.perf_counter() - baslangic:.2f} sn")

    csv_yaz("tarama_sonucu.csv", mesajlar, sonuclar[:len(mesajlar)])
    print("sonuclar: tarama_sonucu.csv")


if __name__ == "__main__":  # multiprocessing icin sart (Windows ve Mac)
    main()
