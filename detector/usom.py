# USOM dedektoru ve listeyi guncelleyen thread - Batuhan
import os
import re
import threading

from detector.base import Detector
from detector.decorators import cache, log_call, logger
from detector.models import RiskReport
from scraper import usom_fetcher

usom_lock = threading.Lock()  # updater listeyi degistirirken okuma yapmayalim
GUNCELLEME_DAKIKA = 60

# message.links sadece http/www ile baslayanlari buluyor.
# dolandirici SMS'lerde "ptt-odeme.net/abc" gibi ciplak linkler de oluyor.
LINK_DESENI = re.compile(
    r"(?<![@\w.-])(?:https?://)?"
    r"(?:(?:[\w-]+\.)+[a-z]{2,}|(?:\d{1,3}\.){3}\d{1,3})"
    r"(?::\d+)?(?:/\S*)?",
    re.IGNORECASE)


def linkleri_bul(message):
    bulunan = list(message.links) + LINK_DESENI.findall(message.text)
    temiz = [link.rstrip(".,;:!?)]}'\"") for link in bulunan]
    return list(dict.fromkeys(temiz))  # tekrarlari sil, sirayi koru


@cache
def adaylar(link):
    # listede aranacak halleri: tam adres, domain ve ust domainler
    adres = usom_fetcher.normalize(link)
    sorgusuz = adres.split("?")[0].split("#")[0].rstrip("/")
    domain = sorgusuz.split("/")[0]
    sonuc = [adres, sorgusuz, domain]
    parcalar = domain.split(".")
    if not domain.replace(".", "").isdigit():  # IP adresi parcalanmaz
        # a.b.kotu.com -> b.kotu.com, kotu.com
        for i in range(1, len(parcalar) - 1):
            sonuc.append(".".join(parcalar[i:]))
    return tuple(sonuc)


class UsomDetector(Detector):
    name = "usom"

    def __init__(self, cache_yolu=usom_fetcher.CACHE_PATH, guncelle=True):
        self.cache_yolu = cache_yolu
        # set icinde arama O(1)
        self.adresler, self.tarih = usom_fetcher.load_cache(cache_yolu)
        logger.info("USOM listesi: %d kayit", len(self.adresler))
        self.dur = threading.Event()
        # toplu taramada her process indirme baslatmasin diye kapatilabiliyor
        if guncelle and os.environ.get("USOM_GUNCELLEME") != "0":
            threading.Thread(target=self.guncelleme_dongusu, daemon=True).start()

    def guncelleme_dongusu(self):
        while not self.dur.is_set():
            self.guncelle()
            self.dur.wait(GUNCELLEME_DAKIKA * 60)

    @log_call
    def guncelle(self):
        with usom_lock:
            mevcut, tarih = self.adresler, self.tarih
        try:
            # indirme lock DISINDA yapiliyor, client'lar beklemiyor
            yeni, bugun = usom_fetcher.sync(mevcut, tarih)
        except Exception as e:
            logger.warning("USOM guncellenemedi, eski liste kullaniliyor: %s", e)
            return False
        if not yeni:
            return False
        with usom_lock:
            self.adresler, self.tarih = yeni, bugun
        try:
            usom_fetcher.save_cache(yeni, bugun, self.cache_yolu)
        except OSError as e:
            logger.warning("yedek dosya yazilamadi: %s", e)
        logger.info("USOM listesi guncellendi: %d kayit", len(yeni))
        return True

    def analyze(self, message):
        bulunanlar = []
        with usom_lock:
            if not self.adresler:
                return RiskReport(self.name, 0, ["USOM listesi henüz yüklenmedi"])
            for link in linkleri_bul(message):
                if any(a in self.adresler for a in adaylar(link)):
                    bulunanlar.append(link)
        if bulunanlar:
            return RiskReport(self.name, 100,
                              ["USOM listesinde var: " + ", ".join(bulunanlar)])
        return RiskReport(self.name, 0, [])
