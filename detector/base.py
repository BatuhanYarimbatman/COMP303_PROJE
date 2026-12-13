# butun dedektorler bu siniftan turuyor
# kurallar ARAYUZ.md dosyasinda yaziyor
from abc import ABCMeta, abstractmethod


class DetectorMeta(ABCMeta):
    # metaclass: Detector'dan turetilen her sinif TANIMLANDIGI ANDA buraya kaydoluyor.
    # boylece sunucu dedektorleri tek tek elle yazmak zorunda kalmiyor,
    # yeni bir dedektor eklemek icin sadece Detector'dan turetmek yetiyor.
    # ABCMeta'dan turetiyoruz cunku Detector zaten abstract bir sinif (ABC).
    kayitli = {}  # "usom" -> UsomDetector gibi

    def __new__(mcs, ad, ustler, ozellikler):
        sinif = super().__new__(mcs, ad, ustler, ozellikler)
        # Detector'un kendisini ve analyze'i yazilmamis (abstract) siniflari kaydetmiyoruz
        if ustler and not sinif.__abstractmethods__:
            isim = ozellikler.get("name", ad.lower())
            mcs.kayitli[isim] = sinif
        return sinif


class Detector(metaclass=DetectorMeta):
    name = "detector"  # her dedektor kendi adini yazacak: "usom", "ml", "rules"

    @abstractmethod
    def analyze(self, message):
        # Message alip RiskReport dondurmeli
        pass


def kayitli_dedektorler():
    # su ana kadar import edilmis ve kaydolmus dedektor siniflari
    return dict(DetectorMeta.kayitli)
