# Kural tabanlı dedektör | Şule
# Dolandırıcı SMS'lerin tipik "parmak izlerini" (aciliyet, tehdit, taklit alan adı, kısaltılmış
# link...) tek tek arar. Her bulgunun 0-1 arası bir ağırlığı (şüphe puanı) var ve bulgular
# "noisy-OR" ile birleşir:
#
#     skor = 100 * (1 - (1-w1) * (1-w2) * ... * (1-wn))
#
# Toplama yerine bunu seçtik: skor 100'ü aşmaz, tek zayıf ipucu (w=0.1) skoru şişirmez,
# her yeni ipucu skoru biraz daha artırır. Örnek: 0.25 ve 0.5 -> 1 - 0.75*0.5 = 0.625 -> 62.5
# Ağırlıkları ayarlamak için yalnızca aşağıdaki W_* sabitlerine bakmak yeter.
import re

from detector.base import Detector
from detector.models import RiskReport, kucuk_harf

# ------------------------------------------------------------------ AĞIRLIKLAR
W_URGENCY = 0.25          # "hemen", "son gün"
W_URGENCY_MANY = 0.40     # 3 veya daha fazla aciliyet ifadesi
W_THREAT = 0.30           # "bloke", "icra", "yasal işlem"
W_PRIZE = 0.35            # "ödül", "kazandınız", "çekiliş"
W_PRIZE_WEAK = 0.10       # "hediye", "ücretsiz": meşru operatör mesajlarında da geçiyor
W_MONEY = 0.15            # "borç", "ödeme", "iade"
W_PARCEL = 0.15           # "kargo", "gönderi"
W_CREDENTIAL = 0.40       # "şifre", "kart bilgisi", "doğrulama kodunu iletin"
W_CTA = 0.12              # "tıklayın", "giriş yapın"
W_HAS_LINK = 0.10         # mesajda link var
W_SHORTENER = 0.40        # bit.ly gibi kısaltılmış link
W_BAD_TLD = 0.25          # .xyz .top gibi uzantılar
W_IP_URL = 0.45           # alan adı yerine IP adresi
W_PUNYCODE = 0.35         # xn-- (aslında sahte harfli alan adı)
W_AT_SIGN = 0.30          # http://ziraat.com@kotu.xyz
W_SUBDOMAINS = 0.20       # a.b.c.d.example.com
W_HYPHENS = 0.15          # cok-tireli-alan-adi.com
W_LURE_IN_DOMAIN = 0.35   # alan adında "odeme", "giris", "dogrula" gibi tuzak kelime
W_BRAND_SPOOF = 0.55      # alan adı bir kurumu taklit ediyor (ptt-odeme.net)
W_BRAND_TEXT_BAD_LINK = 0.40   # metinde kurum adı var ama link o kurumun resmi adresi değil
W_PRESSURE_LINK = 0.25    # aciliyet/tehdit + link birlikte
W_GAMBLING = 0.55         # "casino", "freespin": yasa dışı bahis mesajı
W_MONEY_BAD_TLD = 0.35    # "1000 TL tanımladım" + .vip gibi link
W_SHOUTING = 0.08         # BÜYÜK HARFLE yazılmış

# ------------------------------------------------------- ANAHTAR KELİMELER
# Hepsi "katla" ile sadeleştirilmiş yazım: küçük harf, Türkçe karakter yok (ö->o, ş->s).
# Eşleşme kelimenin BAŞINDAN yapılır: "odeme" -> "odemenizi" de yakalanır.
URGENCY = ["hemen", "acil", "derhal", "son gun", "son saat", "son dakika", "suresi doluyor",
           "sure bitiyor", "suresi bitiyor", "aksi halde", "aksi takdirde", "24 saat",
           "48 saat", "bugun icinde", "gecikmeden", "kacirmayin", "sinirli sure", "son firsat"]
THREAT = ["bloke", "askiya", "iptal edil", "kapatil", "haciz", "icra", "yasal islem",
          "cezai islem", "ek ucret", "faiz isle", "hesabiniz kisitla", "erisim kisitla",
          "hesabiniz donduru", "ceza uygulan", "kullanima kapatil",
          "kartiniz kapat", "hesabiniz kapat", "kartiniz bloke"]
PRIZE = ["odul", "kazandiniz", "cekilis", "talihli", "tebrikler", "ikramiye", "cekilisle"]
PRIZE_WEAK = ["hediye", "bedava", "ucretsiz", "bonus", "kupon"]
MONEY = ["borc", "odeme", "odeyin", "odeyiniz", "ceza", "gecikme", "fatura", "bakiye", "iade",
         "para iadesi", "vergi", "harc", "gecis ucreti"]
PARCEL = ["kargo", "gonderi", "teslim edilemedi", "teslimat", "adres bilgi", "dagitim"]
CREDENTIAL = ["sifre", "kart numara", "kart bilgi", "cvv", "son kullanma", "tc kimlik", "tckn",
              "hesap bilgi", "kimlik bilgi", "bilgilerinizi guncelle", "bilgilerinizi dogrula",
              "internet sube"]
# Doğrulama kodu ifadeleri tek başına şüpheli DEĞİL: bankaların gerçek SMS'i "kodunuz: 1234,
# kimseyle paylaşmayın" der. Yalnızca link varsa ya da kod İSTENİYORSA sayılır.
CODE_WORDS = ["dogrulama kodu", "onay kodu", "sms kodu", "tek kullanimlik sifre"]
CODE_REQUEST = r"(paylas(?!may)|iletin|gonderin|bildirin|soyleyin|girin)"
GAMBLING = ["bahis", "casino", "slot", "freespin", "freespn", "free spin", "freebet", "freechip",
            "deneme bonusu", "cevrimsiz", "rakeback", "rulet", "poker", "jackpot"]
CTA = ["tikla", "tiklayin", "linke gir", "linki", "baglanti", "giris yap", "goruntule",
       "sorgula", "odeme yap", "guncelleyin", "dogrulayin", "dogrulamak icin", "onaylayin"]

# Taklit edilen kurumlar: anahtar = alan adında/metinde aranan kelime,
# değer = o kurumun RESMİ alan adları (bunlar sahte sayılmaz). Liste elle yazıldı, genişletilebilir.
BRANDS = {
    "ptt": {"ptt.gov.tr", "pttavm.com", "ptt.com.tr"}, "hgs": {"hgs.com.tr", "ptt.gov.tr"},
    "ogs": set(), "edevlet": {"turkiye.gov.tr"}, "turkiye": {"turkiye.gov.tr"},
    "sgk": {"sgk.gov.tr"}, "ziraat": {"ziraatbank.com.tr"}, "garanti": {"garantibbva.com.tr", "garanti.com.tr"},
    "isbank": {"isbank.com.tr"}, "akbank": {"akbank.com"}, "yapikredi": {"yapikredi.com.tr"},
    "vakifbank": {"vakifbank.com.tr"}, "halkbank": {"halkbank.com.tr"}, "qnb": {"qnb.com.tr"},
    "denizbank": {"denizbank.com"}, "turkcell": {"turkcell.com.tr"},
    "vodafone": {"vodafone.com.tr"}, "turktelekom": {"turktelekom.com.tr"},
    "yurtici": {"yurticikargo.com"}, "aras": {"araskargo.com.tr"}, "mng": {"mngkargo.com.tr"},
    "ups": {"ups.com"}, "dhl": {"dhl.com"}, "trendyol": {"trendyol.com"},
    "hepsiburada": {"hepsiburada.com"}, "n11": {"n11.com"}, "gib": {"gib.gov.tr"},
    "migros": {"migros.com.tr"},
    # magazalar: gercek reklamlari kendi adresinden, sahteleri rossmann-hediye.xyz gibi geliyor
    "rossmann": {"rossmann.com.tr"}, "gratis": {"gratis.com"}, "watsons": {"watsons.com.tr"},
    "a101": {"a101.com.tr"}, "bim": {"bim.com.tr"}, "sok": {"sokmarket.com.tr"},
    "carrefour": {"carrefoursa.com"}, "boyner": {"boyner.com.tr"}, "lcw": {"lcw.com"},
    "defacto": {"defacto.com.tr"}, "koton": {"koton.com"}, "teknosa": {"teknosa.com"},
    "mediamarkt": {"mediamarkt.com.tr"}, "arcelik": {"arcelik.com.tr"},
    "vestel": {"vestel.com.tr"}, "ciceksepeti": {"ciceksepeti.com"}, "getir": {"getir.com"},
    "yemeksepeti": {"yemeksepeti.com"}, "opet": {"opet.com.tr"},
    "shell": {"shell.com.tr", "shell.com"}, "netflix": {"netflix.com"},
    "amazon": {"amazon.com.tr", "amazon.com"},
}
# Kısa kelimeler başka kelimelerin içinde de geçer ("ups" -> "groups"): yalnızca TAM kelime aranır
EXACT_ONLY = {"ups", "gib", "mng", "ogs", "n11", "aras", "bim", "sok", "getir"}
# Metinde kurum adı farklı yazılabiliyor
BRAND_TEXT_ALIASES = {"e-devlet": "edevlet", "e devlet": "edevlet", "turkiye.gov": "turkiye",
                      "yurtici kargo": "yurtici", "aras kargo": "aras", "mng kargo": "mng",
                      "is bankasi": "isbank", "yapi kredi": "yapikredi",
                      "turk telekom": "turktelekom"}

# models.py'deki KISALTICILAR listesine ek olarak bunlara da bakıyoruz
EK_KISALTICILAR = {"ow.ly", "goo.gl", "s.id", "tiny.cc", "rebrand.ly", "v.gd", "kisa.link", "go.link"}
BAD_TLDS = {"xyz", "top", "icu", "click", "live", "site", "online", "shop", "vip", "cc", "buzz",
            "cfd", "sbs", "link", "work", "life", "club", "store", "rest", "fun", "monster",
            "cyou", "today", "tk", "ml", "ga", "cf", "gq", "pw", "bond", "support", "help"}
LURE_DOMAIN_WORDS = ["odeme", "borc", "ceza", "giris", "dogrula", "guvenli", "hediye", "odul",
                     "kampanya", "takip", "guncelle", "sorgula", "iade", "fatura", "kargo"]
IKINCI_SEVIYE = {"com", "net", "org", "gov", "edu", "gen", "web", "k12", "av", "biz", "info"}

_KATLA = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def katla(yazi):
    # küçük harf + Türkçe karakterleri ASCII'ye indir (ödeme -> odeme). Dolandırıcı SMS'lerin
    # çoğu Türkçe karaktersiz yazıldığı için ikisini de aynı şekilde yakalıyoruz.
    return kucuk_harf(yazi).translate(_KATLA)


# ------------------------------------------------------------------ YARDIMCILAR
def kelime_bul(metin, kelimeler):
    return [k for k in kelimeler if re.search(r"(?<![a-z0-9])" + re.escape(k), metin)]


def kayitli_alan_adi(host):
    # "odeme.kotu.com" -> "kotu.com", "x.kotu.com.tr" -> "kotu.com.tr"
    parcalar = host.split(".")
    if len(parcalar) >= 3 and parcalar[-1] == "tr" and parcalar[-2] in IKINCI_SEVIYE:
        return ".".join(parcalar[-3:])
    return ".".join(parcalar[-2:]) if len(parcalar) >= 2 else host


def resmi_mi(host):
    kayitli = kayitli_alan_adi(host)
    return any(
        kayitli == alan_adi
        for alan_adlari in BRANDS.values()
        for alan_adi in alan_adlari
    )

def taklit_edilen_kurum(host):
    parcalar = re.split(r"[.\-_]", host)

    for kurum in BRANDS:
        if kurum in parcalar:
            return kurum

    return None

def birlestir(agirliklar):
    # noisy-OR -> 0..100
    kalan = 1.0
    for w in agirliklar:
        kalan = kalan * (1.0 - w)
    return 100.0 * (1.0 - kalan)


# ------------------------------------------------------------------ DEĞERLENDİRME
def degerlendir(mesaj):
    """(skor, [(ağırlık, gerekçe), ...]) döndürür. Gerekçeler Türkçe."""
    bulgular = []
    metin = katla(mesaj.text)
    linkler = list(mesaj.links)  # models.py'deki Link nesneleri (domain, uzanti, ip_mi, kisaltilmis)
    # BUTUN linkler resmi adresse True. Yanina bir tane sahte link konduysa resmi link kurtarmaz
    hepsi_resmi = bool(linkler) and all(resmi_mi(link.domain) for link in linkler)

    # ---- 1) metin kuralları
    acil = kelime_bul(metin, URGENCY)
    if acil:
        w = W_URGENCY_MANY if len(acil) >= 3 else W_URGENCY
        bulgular.append((w, "Aciliyet/baskı ifadeleri: " + ", ".join(acil[:4])))
    tehdit = kelime_bul(metin, THREAT)
    if tehdit:
        bulgular.append((W_THREAT, "Tehdit içeren ifadeler: " + ", ".join(tehdit[:3])))
    odul = kelime_bul(metin, PRIZE)
    if odul:
        bulgular.append((W_PRIZE, "Ödül/çekiliş vaadi: " + ", ".join(odul[:3])))
    zayif_odul = kelime_bul(metin, PRIZE_WEAK)
    if zayif_odul and not odul:
        # "hediye internet tanımlandı" gibi meşru mesajlar da var: link yoksa hafif sayılır
        w = W_PRIZE if linkler and not hepsi_resmi else W_PRIZE_WEAK
        bulgular.append((w, "Hediye/ücretsiz vaadi: " + ", ".join(zayif_odul[:3])))
    para = kelime_bul(metin, MONEY)
    if para:
        bulgular.append((W_MONEY, "Borç/ödeme konusu: " + ", ".join(para[:3])))
    kargo = kelime_bul(metin, PARCEL)
    if kargo:
        bulgular.append((W_PARCEL, "Kargo/gönderi konusu: " + ", ".join(kargo[:3])))
    gizli = kelime_bul(metin, CREDENTIAL)
    kod = kelime_bul(metin, CODE_WORDS)
    if kod and (linkler or re.search(CODE_REQUEST, metin)):
        gizli = gizli + kod
    if gizli:
        bulgular.append((W_CREDENTIAL, "Kişisel/finansal bilgi isteniyor: " + ", ".join(gizli[:3])))
    bahis = kelime_bul(metin, GAMBLING)
    if bahis:
        bulgular.append((W_GAMBLING, "Bahis/casino ifadeleri: " + ", ".join(bahis[:3])))
    tikla = kelime_bul(metin, CTA)
    if tikla:
        bulgular.append((W_CTA, "Tıklamaya yönlendirme: " + ", ".join(tikla[:3])))
    harfler = [c for c in mesaj.text if c.isalpha()]
    if len(harfler) >= 25 and sum(c.isupper() for c in harfler) / len(harfler) > 0.6:
        bulgular.append((W_SHOUTING, "Mesajın büyük kısmı BÜYÜK HARFLE yazılmış"))

    # ---- 2) link kuralları
    taklit_var = False
    if linkler and not hepsi_resmi:
        bulgular.append((W_HAS_LINK, "Mesajda bağlantı var (" + str(len(linkler)) + " adet)"))
    for link in linkler:
        host = link.domain
        if "@" in host:
            bulgular.append((W_AT_SIGN, "Linkte '@' işareti var: gerçek adres @ işaretinden sonrasıdır"))
            host = host.rsplit("@", 1)[1]
        if not host:
            continue
        if resmi_mi(host):
            continue
        kayitli = kayitli_alan_adi(host)
        uzanti = host.rsplit(".", 1)[-1]

        if link.kisaltilmis or kayitli in EK_KISALTICILAR:
            bulgular.append((W_SHORTENER, "Kısaltılmış link (" + kayitli + ") gerçek adresi gizliyor"))
        if link.ip_mi:
            bulgular.append((W_IP_URL, "Alan adı yerine IP adresi kullanılmış (" + host + ")"))
        elif uzanti in BAD_TLDS and kayitli not in EK_KISALTICILAR:
            if re.search(r"\d ?(tl|₺|lira)|₺ ?\d", metin):
                bulgular.append((W_MONEY_BAD_TLD, "Para vaadi/tutarı ve şüpheli uzantılı link birlikte"))
            bulgular.append((W_BAD_TLD, "Şüpheli uzantı: ." + uzanti + " (" + host + ")"))
        if "xn--" in host:
            bulgular.append((W_PUNYCODE, "Sahte harfli (punycode) alan adı: " + host))
        if host.count(".") >= 4:
            bulgular.append((W_SUBDOMAINS, "Aşırı alt alan adı: " + host))
        etiket = kayitli.split(".")[0]
        if etiket.count("-") >= 2:
            bulgular.append((W_HYPHENS, "Çok tireli alan adı: " + kayitli))

        kurum = taklit_edilen_kurum(host)
        if kurum and kayitli not in BRANDS[kurum]:
            bulgular.append((W_BRAND_SPOOF, "'" + kayitli + "' alan adı '" + kurum +
                             "' kurumunu taklit ediyor, resmi adres değil"))
            taklit_var = True
        tuzak = [k for k in LURE_DOMAIN_WORDS if k in etiket]
        if tuzak and not kurum:
            bulgular.append((W_LURE_IN_DOMAIN, "Alan adında tuzak kelime: " + ", ".join(tuzak[:2]) +
                             " (" + kayitli + ")"))

    # metinde kurum adı geçiyor ama hiçbir link o kurumun resmi adresi değil
    if linkler and not hepsi_resmi and not taklit_var:
        kurumlar = {k for k in BRANDS if k not in EXACT_ONLY and re.search(r"(?<![a-z0-9])" + k, metin)}
        kurumlar |= {v for ad, v in BRAND_TEXT_ALIASES.items() if ad in metin}
        kurumlar |= {k for k in EXACT_ONLY if re.search(r"(?<![a-z0-9])" + k + r"(?![a-z0-9])", metin)}
        if kurumlar:
            resmi = set().union(*(BRANDS.get(k, set()) for k in kurumlar))
            kayitlilar = {kayitli_alan_adi(link.domain.rsplit("@", 1)[-1]) for link in linkler}
            if not (kayitlilar & resmi) and not any(resmi_mi(link.domain) for link in linkler):
                bulgular.append((W_BRAND_TEXT_BAD_LINK, "Mesaj '" + ", ".join(sorted(kurumlar)) +
                                 "' adına yazılmış ama link resmi adres değil"))

    # ---- 3) kombinasyon: baskı + link klasik oltalama kalıbı
    if linkler and not hepsi_resmi and (acil or tehdit):
        bulgular.append((W_PRESSURE_LINK, "Baskı/tehdit ve bağlantı birlikte: klasik oltalama kalıbı"))

    skor = birlestir(w for w, _ in bulgular)
    bulgular.sort(key=lambda b: b[0], reverse=True)
    return round(skor, 1), bulgular


class RuleDetector(Detector):
    name = "rules"

    def analyze(self, message):
        skor, bulgular = degerlendir(message)
        gerekceler = [neden for _, neden in bulgular[:6]]
        if not gerekceler:
            gerekceler = ["Şüpheli bir kural ipucu bulunmadı"]
        rapor = RiskReport(self.name, skor, gerekceler)
        # reklama benzeyen dolandırıcılıklarda model yanılabiliyor, bu bulgular tek başına yetsin
        nedenler = " ".join(neden for _, neden in bulgular)
        if "taklit ediyor" in nedenler or "Bahis/casino" in nedenler:
            rapor.en_az = 70
        elif "şüpheli uzantılı link birlikte" in nedenler:
            rapor.en_az = 40
        return rapor