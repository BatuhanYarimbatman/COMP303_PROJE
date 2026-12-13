# list ve set ile arama suresi karsilastirmasi - Batuhan (rapor: veri yapilari ve performans)
# kullanim (proje klasorunde): python batch/liste_set_olcum.py
# data/usom_cache.txt varsa gercek USOM listesi kullanilir, yoksa rastgele adres uretilir.
import os
import random
import string
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(KOK)
from scraper import usom_fetcher

GRAFIK = os.path.join(KOK, "analysis", "figures", "list_set_karsilastirma.png")
ARANAN = 200  # her olcumde aranan adres sayisi (hepsi listede YOK: liste icin en kotu durum)


def rastgele_adres():
    kelime = "".join(random.choices(string.ascii_lowercase, k=12))
    return kelime + random.choice([".com", ".xyz", ".top", ".net"])


def adresleri_al():
    adresler, _ = usom_fetcher.load_cache()
    if adresler:
        return sorted(adresler), "gerçek USOM listesi"
    random.seed(1)
    return [rastgele_adres() for _ in range(500_000)], "rastgele üretilmiş adresler"


def sure_olc(kaynak, aranan):
    # aranan adreslerin hepsini kaynakta ariyoruz, adres basina ortalama sureyi donduruyoruz
    t0 = time.perf_counter()
    for a in aranan:
        a in kaynak
    return (time.perf_counter() - t0) / len(aranan)


def main():
    adresler, kaynak_adi = adresleri_al()
    print(f"{len(adresler)} kayıt ({kaynak_adi})")
    random.seed(2)
    # listede olmayan adresler: ".invalid" uzantisi gercek listede olamaz
    aranan = [rastgele_adres() + ".invalid" for _ in range(ARANAN)]

    boyutlar = [n for n in (1_000, 10_000, 100_000, 500_000) if n < len(adresler)] + [len(adresler)]
    liste_sure, set_sure = [], []
    print(f"{'kayit':>9} | {'list (us/arama)':>16} | {'set (us/arama)':>15} | kat")
    for n in boyutlar:
        liste = adresler[:n]
        kume = set(liste)
        l = sure_olc(liste, aranan)
        s = sure_olc(kume, aranan * 100)  # set cok hizli, daha cok tekrarla
        liste_sure.append(l * 1e6)
        set_sure.append(s * 1e6)
        print(f"{n:>9} | {l * 1e6:>16.1f} | {s * 1e6:>15.3f} | {l / s:,.0f}x")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sekil, eksen = plt.subplots(figsize=(7, 4))
    eksen.plot(boyutlar, liste_sure, "o-", color="#e69f00", label="list  (O(n))")
    eksen.plot(boyutlar, set_sure, "o-", color="#2a9d8f", label="set  (O(1))")
    eksen.set_xscale("log")
    eksen.set_yscale("log")
    eksen.set_xlabel("Listedeki kayıt sayısı")
    eksen.set_ylabel("Bir aramanın süresi (mikrosaniye)")
    eksen.set_title(f"list ve set ile arama süresi ({kaynak_adi})", fontsize=10)
    eksen.legend()
    eksen.spines[["top", "right"]].set_visible(False)
    sekil.tight_layout()
    os.makedirs(os.path.dirname(GRAFIK), exist_ok=True)
    sekil.savefig(GRAFIK, dpi=150)
    print("grafik:", GRAFIK)


if __name__ == "__main__":
    main()
