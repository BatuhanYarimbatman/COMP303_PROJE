# web sayfalarini acan ve telefondan gelen SMS'leri alan kucuk HTTP sunucusu - Veysel
# Flask kullanmadik, HTTP de aslinda TCP uzerinden giden duz yazi.
# tarayici GET ile web klasorundeki dosyalari aliyor, mesaji POST /kontrol ile yolluyor.
# iPhone Kestirmeler de POST /sms atiyor.
import socket
import threading
import json
import os
from urllib.parse import parse_qs

import oda
import web_veri

MAX_BODY = 1000000  # toplu taramada dosya geliyor

# telefonun gonderdigi json'da mesaj hangi isimle gelirse gelsin bulalim diye
METIN_ANAHTARLARI = ["text", "message", "msg", "body", "sms", "content"]
GONDEREN_ANAHTARLARI = ["from", "sender", "phone", "number"]

WEB_KLASORU = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
SAYFALAR = {"/": "index.html", "/toplu": "toplu.html", "/istatistik": "istatistik.html", "/nasil": "nasil.html",
            "/canli": "canli.html", "/katil": "katil.html", "/oyun": "oyun.html"}
TIPLER = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
          ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
          ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2"}
JSON = TIPLER[".json"]


def bul(sozluk, anahtarlar):
    for a in anahtarlar:
        if a in sozluk:
            deger = sozluk[a]
            if isinstance(deger, list):  # parse_qs liste donduruyor
                deger = deger[0]
            return str(deger)
    return ""


def body_coz(body, content_type):
    # gelen veriden sms metnini ve gondereni cikariyoruz
    yazi = body.decode("utf-8", errors="replace")
    if "json" in content_type:
        try:
            veri = json.loads(yazi)
            if isinstance(veri, dict):
                return bul(veri, METIN_ANAHTARLARI), bul(veri, GONDEREN_ANAHTARLARI)
            return str(veri), ""
        except Exception:
            return yazi, ""  # json bozuksa hepsini metin say
    if "x-www-form-urlencoded" in content_type:
        veri = parse_qs(yazi)
        return bul(veri, METIN_ANAHTARLARI), bul(veri, GONDEREN_ANAHTARLARI)
    return yazi, ""  # duz yazi geldiyse


def cevap_gonder(conn, durum, icerik, tip, sadece_baslik=False):
    govde = icerik
    if isinstance(icerik, str):
        govde = icerik.encode("utf-8")
    basliklar = "HTTP/1.1 " + durum + "\r\n"
    basliklar += "Content-Type: " + tip + "\r\n"
    basliklar += "Content-Length: " + str(len(govde)) + "\r\n"
    basliklar += "Cache-Control: " + ("max-age=604800" if tip == "font/woff2" else "no-cache") + "\r\n"
    basliklar += "Connection: close\r\n\r\n"
    if sadece_baslik:  # HEAD isteginde govde gonderilmiyor
        govde = b""
    conn.sendall(basliklar.encode("utf-8") + govde)


def json_gonder(conn, sozluk, durum="200 OK"):
    cevap_gonder(conn, durum, json.dumps(sozluk, ensure_ascii=False), JSON)


def dosya_bul(yol):
    # sadece web klasorundeki dosyalar. /../data/history.db gibi istekler disari cikamasin
    ad = SAYFALAR.get(yol, yol.lstrip("/"))
    tam = os.path.realpath(os.path.join(WEB_KLASORU, ad))
    if not tam.startswith(os.path.realpath(WEB_KLASORU) + os.sep) or not os.path.isfile(tam):
        return None, None
    return tam, TIPLER.get(os.path.splitext(tam)[1])


def istek_oku(conn):
    # once basliklari oku (\r\n\r\n gelene kadar)
    veri = b""
    while b"\r\n\r\n" not in veri:
        parca = conn.recv(4096)
        if not parca or len(veri) > 20000:
            return None
        veri += parca
    bas, body = veri.split(b"\r\n\r\n", 1)
    satirlar = bas.decode("utf-8", errors="replace").split("\r\n")
    ilk = satirlar[0].split(" ")  # orn: POST /sms HTTP/1.1
    yol = ilk[1].split("?")[0] if len(ilk) > 1 else "/"

    basliklar = {}
    for s in satirlar[1:]:
        if ":" in s:
            k, v = s.split(":", 1)
            basliklar[k.strip().lower()] = v.strip()

    # body'nin tamamini oku
    uzunluk = int(basliklar.get("content-length", "0"))
    if uzunluk > MAX_BODY:
        json_gonder(conn, {"error": "dosya çok büyük (en fazla 1 MB)"}, "413 Too Large")
        return None
    while len(body) < uzunluk:
        parca = conn.recv(65536)
        if not parca:
            break
        body += parca
    return ilk[0], yol, basliklar, body


def get_isle(conn, yol, durum, head):
    if yol == "/durum":
        cevap_gonder(conn, "200 OK", json.dumps(durum()), JSON, head)
    elif yol == "/veri":
        cevap_gonder(conn, "200 OK", json.dumps(web_veri.istatistik(), ensure_ascii=False), JSON, head)
    elif yol == "/ornek":
        cevap_gonder(conn, "200 OK", json.dumps(web_veri.ornek_liste(), ensure_ascii=False), JSON, head)
    else:
        dosya, tip = dosya_bul(yol)
        if tip is None:
            cevap_gonder(conn, "404 Not Found", '{"error": "böyle bir sayfa yok"}', JSON, head)
            return
        with open(dosya, "rb") as f:
            cevap_gonder(conn, "200 OK", f.read(), tip, head)


def akis_baslat(conn):
    # cevabin uzunlugunu bastan bilmiyoruz, Content-Length yazmadan satir satir yolluyoruz.
    # baglanti kapaninca tarayici bittigini anliyor
    conn.settimeout(30)
    conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson; charset=utf-8\r\n"
                 b"Cache-Control: no-cache\r\nX-Accel-Buffering: no\r\nConnection: close\r\n\r\n")


def toplu_isle(conn, body, skor_hesapla):
    istek = json.loads(body.decode("utf-8"))
    mesajlar = web_veri.listeyi_coz(str(istek.get("name", "")), str(istek.get("content", "")))
    if not mesajlar:
        json_gonder(conn, {"error": "listede mesaj bulamadım"})
        return
    if len(mesajlar) > web_veri.MAX_LISTE:
        json_gonder(conn, {"error": "en fazla " + str(web_veri.MAX_LISTE) + " mesaj taranabilir, burada "
                           + str(len(mesajlar)) + " tane var"})
        return
    akis_baslat(conn)
    conn.sendall((json.dumps({"messages": mesajlar}, ensure_ascii=False) + "\n").encode("utf-8"))
    for satir in web_veri.json_satirlari(web_veri.toplu_tara(mesajlar, skor_hesapla)):
        conn.sendall(satir)


def istek_isle(conn, addr, sms_isle, durum, skor_hesapla):
    try:
        conn.settimeout(10)  # telefon yarim birakirsa sonsuza kadar beklemeyelim
        istek = istek_oku(conn)
        if istek is not None:
            metod, yol, basliklar, body = istek
            if metod in ("GET", "HEAD"):  # hosting sitesi ayakta miyiz diye HEAD atiyor
                get_isle(conn, yol, durum, metod == "HEAD")
            elif metod == "POST" and yol == "/toplu":
                toplu_isle(conn, body, skor_hesapla)
            elif metod == "POST" and yol == "/yaris":
                akis_baslat(conn)
                for satir in web_veri.yaris(skor_hesapla):
                    conn.sendall((json.dumps(satir, ensure_ascii=False) + "\n").encode("utf-8"))
            elif metod == "POST" and yol.startswith("/canli/"):
                cevap = oda.isle(yol, json.loads(body.decode("utf-8")), skor_hesapla)
                if yol == "/canli/ac" and not web_veri.INTERNETTE:
                    cevap["ip"] = yerel_ip()  # telefon 127.0.0.1'e baglanamaz
                json_gonder(conn, cevap)
            elif metod == "POST":
                metin, gonderen = body_coz(body, basliklar.get("content-type", ""))
                metin = metin.strip()
                if yol == "/kontrol":
                    sonuc = web_veri.ayrinti_ekle(metin, sms_isle(metin, gonderen, "web"))
                else:
                    sonuc = sms_isle(metin, gonderen, "telefon")
                json_gonder(conn, sonuc)
            else:
                json_gonder(conn, {"error": "sadece GET/POST"}, "405 Method Not Allowed")
    except (ConnectionError, socket.timeout):
        pass  # sayfa kapanmis
    except Exception as e:
        print("[!] web istegi hatasi:", addr, e)
    conn.close()


def http_dongusu(port, sms_isle, durum, skor_hesapla):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("0.0.0.0", port))
    except OSError:
        print("[!] Web portu", port, "kullanımda, web sayfası açılmadı")
        return
    s.listen()
    while True:
        conn, addr = s.accept()
        # her istek icin yine ayri thread
        t = threading.Thread(target=istek_isle, args=(conn, addr, sms_isle, durum, skor_hesapla))
        t.daemon = True
        t.start()


def baslat(port, sms_isle, durum, skor_hesapla):
    # bunlar server.py'deki fonksiyonlar, parametre olarak veriyoruz (birbirini import etmesinler diye)
    t = threading.Thread(target=http_dongusu, args=(port, sms_isle, durum, skor_hesapla))
    t.daemon = True
    t.start()


def yerel_ip():
    # bilgisayarin wifi'deki ip'sini buluyoruz, telefona bu yazilacak
    # udp'de connect aslinda paket gondermiyor, sadece hangi ag kartini kullanacagini seciyor
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"
