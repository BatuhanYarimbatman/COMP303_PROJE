# siniftaki canli ekran: projektorde QR kod var, herkes telefonundan mesaj yolluyor,
# ekrana sadece skorlar dusuyor - Veysel
import secrets
import threading
import time

import gecmis_db
import web_veri

HARFLER = "ABCDEFGHJKMNPRSTUVYZ23456789"  # 0-O, 1-I karismasin
MAX_ODA = 20
MAX_MESAJ = 500      # bir telefondan bu kadar uzun SMS gelmez zaten
BEKLEME = 5          # ayni telefon iki mesaj arasinda bu kadar saniye bekliyor
ODA_SINIRI = 60      # bir odaya 10 saniyede en fazla bu kadar mesaj (telefon kimligi degistirene karsi)
EKRANDA = 60         # ekrana son kac skoru yolluyoruz

odalar = {}
odalar_lock = threading.Lock()


class Oda:
    def __init__(self, anahtar):
        self.anahtar = anahtar  # ekrani sadece odayi acan temizleyebilsin
        self.lock = threading.Lock()
        self.sayac = 0  # temizleyince sifirlanmiyor, ekran yeni skoru numarasindan taniyor
        self.son_gonderim = {}
        self.zamanlar = []
        self.son_bakis = time.monotonic()
        self.temizle()

    def temizle(self):
        # hiz siniri kayitlari kaliyor, yoksa temizleyince beklemeden yollarlardi
        with self.lock:
            self.skorlar = []
            self.telefonlar = set()
            self.seviyeler = {"DÜŞÜK": 0, "ORTA": 0, "YÜKSEK": 0, "BELİRSİZ": 0}

    def sira_al(self, telefon):
        # kac saniye beklemesi lazim, 0 ise yollayabilir
        simdi = time.monotonic()
        with self.lock:
            kalan = BEKLEME - (simdi - self.son_gonderim.get(telefon, -BEKLEME))
            if kalan > 0:
                return int(kalan) + 1
            self.zamanlar = [z for z in self.zamanlar if simdi - z < 10]
            if len(self.zamanlar) >= ODA_SINIRI:
                return 3
            self.zamanlar.append(simdi)
            self.son_gonderim = {t: z for t, z in self.son_gonderim.items() if simdi - z < BEKLEME}
            self.son_gonderim[telefon] = simdi
        return 0

    def ekle(self, telefon, skor, seviye):
        with self.lock:
            self.sayac += 1
            self.telefonlar.add(telefon)
            self.seviyeler[seviye] += 1
            self.skorlar.append([self.sayac, skor, seviye])
            self.skorlar = self.skorlar[-EKRANDA:]

    def durum(self):
        with self.lock:
            self.son_bakis = time.monotonic()
            return {"scores": self.skorlar, "levels": dict(self.seviyeler), "phones": len(self.telefonlar)}


def oda_ac(istek):
    # sunucu yeniden baslarsa ekran elindeki kodla ayni odayi tekrar aciyor, QR degismiyor
    kod, anahtar = str(istek.get("room", "")), str(istek.get("key", ""))
    with odalar_lock:
        if len(kod) != 5 or set(kod) - set(HARFLER) or len(anahtar) != 32 or \
                (kod in odalar and odalar[kod].anahtar != anahtar):
            kod = "".join(secrets.choice(HARFLER) for _ in range(5))
            anahtar = secrets.token_hex(16)
        if kod not in odalar:
            if len(odalar) >= MAX_ODA:  # en uzun suredir bakilmayan oda gidiyor
                del odalar[min(odalar, key=lambda k: odalar[k].son_bakis)]
            odalar[kod] = Oda(anahtar)
    return {"room": kod, "key": anahtar}


def mesaj_al(oda, istek, skor_hesapla):
    metin = str(istek.get("text", "")).strip()
    telefon = str(istek.get("phone", ""))[:40]
    if not metin:
        return {"error": "boş mesaj"}
    if len(metin) > MAX_MESAJ:
        return {"error": "mesaj çok uzun (en fazla " + str(MAX_MESAJ) + " karakter)"}
    bekle = oda.sira_al(telefon)
    if bekle:
        return {"error": "çok hızlı, biraz bekle", "wait": bekle}
    sonuc = web_veri.ayrinti_ekle(metin, skor_hesapla(metin))
    oda.ekle(telefon, sonuc["score"], "BELİRSİZ" if sonuc["unsure"] else sonuc["level"])
    gecmis_db.kaydet("sinif", "", sonuc)  # metni hicbir yere yazmiyoruz
    return {"score": sonuc["score"], "level": sonuc["level"], "unsure": sonuc["unsure"],
            "reklam": sonuc["reklam"], "wait": BEKLEME}


def isle(yol, istek, skor_hesapla):
    if yol == "/canli/ac":
        return oda_ac(istek)
    oda = odalar.get(str(istek.get("room", "")).upper())
    if oda is None:
        return {"error": "böyle bir oda yok", "closed": True}
    if yol == "/canli/gonder":
        return mesaj_al(oda, istek, skor_hesapla)
    if yol == "/canli/temizle":
        if istek.get("key") != oda.anahtar:
            return {"error": "ekranı sadece açan temizleyebilir"}
        oda.temizle()
    return oda.durum()
