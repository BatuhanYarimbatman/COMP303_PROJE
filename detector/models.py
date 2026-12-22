# ortak siniflar, herkes bunlari kullaniyor: Message, Link, RiskReport
import re

# mesajdaki linkleri bulan desen:
#  - http(s):// ya da www. ile baslayanlar
#  - "ptt-odeme.net/abc" gibi basinda hicbir sey olmayan ciplak linkler
#  - 185.12.3.4 gibi IP adresleri
LINK_DESENI = re.compile(
    r"(?:https?://|www\.)[^\s<>\"']+"
    r"|(?<![@\w.-])(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?:/[^\s<>\"']*)?"
    r"|(?<![@\w.-])(?:[a-z0-9-]+\.)+[a-z]{2,}\b(?:/[^\s<>\"']*)?",
    re.IGNORECASE)

# link kisaltma servisleri: gercek adresi gizledikleri icin dolandiricilar seviyor
KISALTICILAR = {"bit.ly", "tinyurl.com", "t.co", "cutt.ly", "is.gd", "rb.gy", "shorturl.at", "t.ly"}

# ciplak linklerde (basinda http/www yoksa) "a.m." gibi seyler link sanilmasin diye
# uzantinin bilinen bir uzanti olmasini istiyoruz
UZANTILAR = {
    "com", "net", "org", "info", "biz", "edu", "gov", "tr", "xyz", "top", "icu", "click", "live",
    "site", "online", "shop", "vip", "cc", "buzz", "cfd", "sbs", "link", "work", "life", "club",
    "store", "app", "pro", "co", "me", "io", "ly", "gl", "to", "ws", "tk", "ml", "ga", "cf", "gq",
    "pw", "rest", "fun", "monster", "cyou", "today", "world", "website", "space", "tech",
    "support", "help", "bond", "at", "de", "uk", "ru", "cn",
}


def kucuk_harf(yazi):
    # python'un lower()'i turkce I ve İ'yi yanlis ceviriyor ("İADE" -> "i̇ade"), once onlari elle degistiriyoruz
    return yazi.replace("I", "ı").replace("İ", "i").lower()


class Link(str):
    # str'den turuyor: yani bir Link her yerde normal yazi gibi kullanilabiliyor
    # (eski kodlar message.links'i string listesi gibi kullaniyordu, onlar bozulmasin diye)
    # ustune domain, uzanti gibi ozellikler ekliyoruz

    @property
    def adres(self):
        # basindaki http://, https://, www. kisimlarini atiyoruz
        a = self.lower()
        for bas in ("https://", "http://"):
            if a.startswith(bas):
                a = a[len(bas):]
        if a.startswith("www."):
            a = a[4:]
        return a

    @property
    def domain(self):
        # "ptt-odeme.net/abc?x=1" -> "ptt-odeme.net"
        d = self.adres.split("/")[0].split("?")[0].split("#")[0]
        return d.split(":")[0]  # port varsa at

    @property
    def uzanti(self):
        # "ptt-odeme.net" -> "net" (IP adresinin uzantisi olmaz)
        if self.ip_mi:
            return ""
        return self.domain.rsplit(".", 1)[-1]

    @property
    def ip_mi(self):
        return self.domain.replace(".", "").isdigit()

    @property
    def kisaltilmis(self):
        return self.domain in KISALTICILAR

    def to_dict(self):
        return {"link": str(self), "domain": self.domain, "uzanti": self.uzanti,
                "ip": self.ip_mi, "kisaltilmis": self.kisaltilmis}


def linkleri_bul(text):
    # mesajin icindeki linkleri Link nesnesi olarak donduruyoruz (tekrarsiz, sirasi bozulmadan)
    linkler = []
    for bulunan in LINK_DESENI.findall(text):
        bulunan = bulunan.rstrip(".,;:!?)]}'\"")  # cumlenin sonundaki noktalama linke dahil degil
        link = Link(bulunan)
        ciplak = not kucuk_harf(bulunan).startswith(("http://", "https://", "www."))
        if ciplak and not link.ip_mi and link.uzanti not in UZANTILAR:
            continue  # basinda http/www olmayanlarda "1.5" ya da "a.m." gibi seyleri ele
        if link not in linkler:
            linkler.append(link)
    return linkler


class Message:
    def __init__(self, text):
        self.text = text
        self.lower_text = kucuk_harf(text)  # dedektorler kelime ararken bunu kullansin
        self.links = linkleri_bul(text)  # Link listesi (Link de bir str oldugu icin eski kodlar calisiyor)

    def __str__(self):
        return "Message(" + self.text[:30] + "...)"


class RiskReport:
    def __init__(self, detector_name, score, reasons=None):
        self.detector_name = detector_name
        self.score = score  # 0-100 arasi
        if reasons is None:
            reasons = []
        self.reasons = reasons
        self.reklam = False       # ml dolduruyor: mesaj reklama benziyor
        self.en_az = 0            # rules dolduruyor: toplam skor bunun altina inmesin

    def to_dict(self):
        # json'a cevirmek icin dict lazim
        return {"detector": self.detector_name, "score": self.score, "reasons": self.reasons}

    def __str__(self):
        return self.detector_name + ": " + str(self.score)
