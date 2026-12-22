# SMS dedektor sunucusu - Veysel
# her client icin ayri thread aciyoruz, ortak verilerde Lock kullaniyoruz
import socket
import threading
import json
import sys
import os
import importlib
import subprocess
from contextlib import closing

# proje klasorunu path'e ekliyoruz ki detector klasorunu bulsun
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # telefon.py ayni klasorde, onu da bulsun

from detector.models import Message, RiskReport
from detector.base import kayitli_dedektorler
import telefon  # web sayfasi ve telefondan gelen sms'ler (ayni klasorde)
import gecmis_db
from web_veri import INTERNETTE, kelimeleri_al

HOST = "0.0.0.0"   # baska bilgisayardan da baglanilabilsin diye
PORT = 5050
# web sayfasi ve telefon bu portta. internete koyunca portu hosting sitesi PORT ile veriyor
WEB_PORT = int(os.environ.get("PORT", 8080))
MAX_SATIR = 20000  # bundan uzun mesaj gelirse kabul etmiyoruz (bytes)
MAX_SMS = 2000     # sms metni en fazla bu kadar karakter
DEDEKTOR_SURE = 5  # bir dedektor 5 saniyeden fazla surerse beklemiyoruz

# formuldeki agirliklar
# usom ya 0 ya 100 donuyor: 100 ise skor direkt 100, degilse sadece ml ve kurallara bakiyoruz
# (eskiden usom'a 0.5 veriyorduk, link listede yoksa skor en fazla 50 olabiliyordu)
AGIRLIK = {"ml": 0.7, "rules": 0.3}

# dedektor dosyalari. bu dosyalar import edilince icindeki siniflar
# Detector'dan turedigi icin metaclass sayesinde kendiliginden kaydoluyor (detector/base.py)
# yeni dedektor eklemek icin sadece buraya dosya adini yazmak yetiyor
DEDEKTOR_MODULLERI = ["usom", "ml", "rules"]


def dedektorleri_yukle():
    # birinin dosyasinda hata varsa digerleri yine calissin diye her biri ayri try
    for modul in DEDEKTOR_MODULLERI:
        try:
            importlib.import_module("detector." + modul)
        except Exception as e:
            print("[!]", modul, "dedektoru yuklenemedi:", e)

    hazir = []
    for isim, sinif in kayitli_dedektorler().items():
        try:
            hazir.append(sinif())  # __init__ parametre almiyor (ARAYUZ.md)
        except Exception as e:
            print("[!]", isim, "dedektoru baslatilamadi:", e)
    return hazir


dedektorler = dedektorleri_yukle()

# ortak veriler, butun threadler bunlara yaziyor
sorgu_sayisi = 0
gecmis = []
lock = threading.Lock()

# canli izleme ekranlari (canli_izle.py). bu liste de ortak, kendi lock'u var
izleyiciler = []
izleyici_lock = threading.Lock()


def dedektor_calistir(det, mesaj):
    # dedektoru ayri bir thread'de calistiriyoruz ki takilirsa sunucu takilmasin
    sonuc = []

    def calis():
        try:
            sonuc.append(det.analyze(mesaj))
        except Exception as e:
            sonuc.append(e)

    t = threading.Thread(target=calis)
    t.daemon = True
    t.start()
    t.join(DEDEKTOR_SURE)  # en fazla 5 sn bekle

    if t.is_alive():
        return None, det.name + " çok yavaş kaldı, atlandı"
    r = sonuc[0]
    if isinstance(r, Exception):
        print("[!]", det.name, "hata verdi:", r)
        return None, det.name + " hata verdi, atlandı"
    if not isinstance(r, RiskReport):
        return None, det.name + " RiskReport döndürmedi, atlandı"

    # skor sayi mi, 0-100 arasinda mi kontrol
    try:
        r.score = float(r.score)
    except Exception:
        return None, det.name + " skoru sayı değil, atlandı"
    if r.score < 0:
        r.score = 0
    if r.score > 100:
        r.score = 100
    if not isinstance(r.reasons, list):
        r.reasons = [str(r.reasons)]
    return r, None


def skor_formulu(raporlar):
    # raporlar: {"usom": RiskReport, "ml": RiskReport, ...}
    # usom'da varsa direkt 100
    if "usom" in raporlar and raporlar["usom"].score == 100:
        return 100
    skor = 0
    toplam_agirlik = 0
    for isim in raporlar:
        if isim in AGIRLIK:
            skor = skor + AGIRLIK[isim] * raporlar[isim].score
            toplam_agirlik = toplam_agirlik + AGIRLIK[isim]
    # biri hata verip atlandiysa kalanin agirligi 1'e tamamlansin
    if toplam_agirlik > 0:
        skor = skor / toplam_agirlik
    # sahte marka adresi (rossmann-hediye.xyz) ya da bahis varsa mesaj reklam gibi yazilsa da YUKSEK
    if "rules" in raporlar:
        skor = max(skor, raporlar["rules"].en_az)
    return round(skor)


def seviye_bul(skor):
    if skor >= 70:
        return "YÜKSEK"
    if skor >= 40:
        return "ORTA"
    return "DÜŞÜK"


def skor_hesapla(text):
    mesaj = Message(text)
    raporlar = {}
    gerekceler = []
    uyarilar = []

    for det in dedektorler:
        r, hata = dedektor_calistir(det, mesaj)
        if r is None:
            uyarilar.append(hata)
        else:
            raporlar[det.name] = r
            for g in r.reasons:
                gerekceler.append(str(g))

    skor = skor_formulu(raporlar)
    seviye = seviye_bul(skor)

    detay = []
    for isim in raporlar:
        detay.append(raporlar[isim].to_dict())
    # skor dusukse ve model reklama benzettiyse ekranda "reklam" yazabiliriz
    reklam = seviye == "DÜŞÜK" and "ml" in raporlar and raporlar["ml"].reklam
    return {"score": skor, "level": seviye, "reklam": bool(reklam), "reasons": gerekceler,
            "warnings": uyarilar, "details": detay}


def satir_oku(conn, buffer):
    # mesajlar \n ile bitiyor, \n gelene kadar okuyoruz
    while b"\n" not in buffer:
        if len(buffer) > MAX_SATIR:
            return "cok_uzun", b""
        data = conn.recv(1024)
        if not data:
            return None, buffer
        buffer = buffer + data
    satir, buffer = buffer.split(b"\n", 1)
    return satir, buffer


def gonder(conn, sozluk):
    # ensure_ascii=False yoksa turkce karakterler ç gibi gidiyor
    yazi = json.dumps(sozluk, ensure_ascii=False) + "\n"
    conn.sendall(yazi.encode("utf-8"))


def izleyicilere_gonder(sozluk):
    # canli izleme ekranlarina yeni sonucu yolluyoruz
    # lock'u gonderirken de tutuyoruz ki iki thread ayni ekrana ayni anda yazip satirlari karistirmasin
    with izleyici_lock:
        for c in list(izleyiciler):  # kopya uzerinde donuyoruz cunku icinden silebiliriz
            try:
                gonder(c, sozluk)
            except OSError:
                izleyiciler.remove(c)  # ekran kapanmis, listeden cikar


def sms_isle(text, gonderen, kaynak):
    # client, web sayfasi ve telefon bu fonksiyonu kullaniyor
    global sorgu_sayisi
    if not isinstance(text, str):
        return {"error": "mesaj metin olmalı"}
    if text.strip() == "":
        return {"error": "boş mesaj"}
    if len(text) > MAX_SMS:
        return {"error": "mesaj çok uzun (en fazla " + str(MAX_SMS) + " karakter)"}

    sonuc = skor_hesapla(text)
    if INTERNETTE:
        text = ""  # sitede baskalarinin mesajini ne kaydediyoruz ne ekrana yaziyoruz, sadece skor
    # ortak veriye yazarken lock
    with lock:
        sorgu_sayisi = sorgu_sayisi + 1
        gecmis.append([kaynak, text[:60], sonuc["score"]])
        if len(gecmis) > 100:
            gecmis.pop(0)  # hafiza sismesin
        sonuc["query_no"] = sorgu_sayisi

        
    gecmis_db.kaydet(kaynak, text, sonuc)

    if kaynak == "telefon":
        print("\n========== TELEFONDAN SMS ==========")
        if gonderen != "":
            print("Gönderen:", gonderen)
        print("Mesaj   :", text[:200])
        print("Skor    :", sonuc["score"], "/ 100 ->", sonuc["level"])
        for r in sonuc["reasons"]:
            print("  -", r)
        print("====================================\n")
    else:
        print("   ", kaynak, "->", sonuc["score"], text[:40])

    izleyicilere_gonder({"type": "live", "source": kaynak, "from": gonderen, "text": text, "result": sonuc})
    return sonuc


def istegi_isle(conn, addr, istek):
    # True donerse baglantiyi kapatiyoruz
    tip = istek.get("type")

    if tip == "check":
        sonuc = sms_isle(istek.get("text", ""), "", "client " + str(addr[1]))
        gonder(conn, sonuc)
    elif tip == "watch":
        gonder(conn, {"msg": "canlı izleme açıldı"})
        with izleyici_lock:
            izleyiciler.append(conn)
    elif tip == "stats":
        gonder(conn, istatistik())
    elif tip == "quit":
        gonder(conn, {"msg": "görüşürüz"})
        return True
    else:
        gonder(conn, {"error": "bilinmeyen tip"})
    return False


def istatistik():
    # once bellekteki (bu oturumdaki) sayilar
    with lock:
        cevap = {"total": sorgu_sayisi, "last": gecmis[-5:]}
    # Batuhan'in SQLite gecmisi varsa son sorgulari oradan aliyoruz,
    # boylece sunucu kapanip acilsa da gecmis kaybolmuyor.
    # gecmis_db.py yoksa ya da veritabani hata verirse bellektekiyle devam
    try:
        import gecmis_db
        son = gecmis_db.son_sorgular(5)  # en yeni en basta geliyor
        cevap["last"] = []
        for zaman, kaynak, mesaj, skor, seviye in reversed(son):
            cevap["last"].append([kaynak, mesaj[:60], skor])
        with closing(gecmis_db.baglan(gecmis_db.DB_YOLU)) as db:
            cevap["db_total"] = db.execute("SELECT COUNT(*) FROM sorgular").fetchone()[0]
    except Exception:
        pass
    return cevap


def durum():
    # web sayfasinin altinda yaziyor
    for det in dedektorler:
        if det.name == "usom":
            return {"usom": len(det.adresler)}
    return {"usom": 0}


def client_ile_ilgilen(conn, addr):
    print("[+] baglandi:", addr, "| thread:", threading.current_thread().name)
    buffer = b""
    try:
        while True:
            satir, buffer = satir_oku(conn, buffer)
            if satir is None:
                break  # client kapatti
            if satir == "cok_uzun":
                gonder(conn, {"error": "mesaj çok uzun"})
                break

            try:
                istek = json.loads(satir.decode("utf-8"))
            except Exception:
                gonder(conn, {"error": "json bozuk"})
                continue
            if not isinstance(istek, dict):
                gonder(conn, {"error": "json bozuk"})
                continue

            if istegi_isle(conn, addr, istek):
                break
    except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
        print("[!] baglanti koptu:", addr)
    except Exception as e:
        # beklenmedik bir sey olursa sadece bu client gider, sunucu calismaya devam eder
        print("[!] hata:", addr, e)
    with izleyici_lock:
        if conn in izleyiciler:
            izleyiciler.remove(conn)
    conn.close()
    print("[-] ayrildi:", addr)


def acilis_kontrol():
    # windows'ta model.pkl acilmadi (sklearn 1.10 ile kaydedilmis, orada 1.9 vardi)
    # boyle olursa modeli bir kere yeniden egitiyoruz, birkac saniye suruyor
    kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for det in dedektorler:
        if det.name == "ml" and getattr(det, "model", 1) is None:
            print("ML modeli acilmadi, yeniden egitiliyor...")
            subprocess.run([sys.executable, os.path.join(kok, "detector", "train_model.py")], cwd=kok)
            det.model_yukle()
        if det.name == "usom" and not getattr(det, "adresler", 1):
            print("USOM listesi bos, arka planda indiriliyor (ilk seferde birkac dakika)")
    kelimeleri_al(dedektorler)


def main():
    port = PORT
    if len(sys.argv) > 1:
        port = int(sys.argv[1])  # python server/server.py 5051 gibi

    acilis_kontrol()
    print("Yuklenen dedektorler:", [d.name for d in dedektorler])

    if INTERNETTE:
        # hosting sitesi sadece web portunu disari aciyor, terminal client'lari icin 5050'ye gerek yok
        print("Site aciliyor, port", WEB_PORT)
        telefon.http_dongusu(WEB_PORT, sms_isle, durum, skor_hesapla)
        return

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # tekrar acinca "address in use" demesin
    try:
        s.bind((HOST, port))
    except OSError:
        print("Port", port, "kullanımda. Başka bir sunucu açık mı? Farklı port dene: python server/server.py 5051")
        return
    s.listen()
    s.settimeout(1)  # accept 1 sn'de bir uyaniyor, boylece ctrl+c windows'ta da calisiyor
    print("Sunucu calisiyor, port", port, "(kapatmak icin Ctrl+C)")

    telefon.baslat(WEB_PORT, sms_isle, durum, skor_hesapla)
    print("Web sayfasi: http://127.0.0.1:" + str(WEB_PORT))
    print("Telefon adresi: http://" + telefon.yerel_ip() + ":" + str(WEB_PORT) + "/sms")

    try:
        while True:
            try:
                conn, addr = s.accept()
            except socket.timeout:
                continue
            conn.settimeout(None)  # client soketi normal beklesin
            t = threading.Thread(target=client_ile_ilgilen, args=(conn, addr))
            t.daemon = True  # ctrl+c yapinca threadler de kapansin
            t.start()
    except KeyboardInterrupt:
        print("\nkapatiliyor...")
    s.close()


if __name__ == "__main__":
    main()
