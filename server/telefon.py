# web sayfasini acan ve telefondan gelen SMS'leri alan kucuk HTTP sunucusu - Veysel
# Flask kullanmadik, HTTP de aslinda TCP uzerinden giden duz yazi.
# tarayici GET / ile sayfayi aliyor, sayfa mesaji POST /kontrol ile yolluyor.
# iPhone Kestirmeler de POST /sms atiyor.
import socket
import threading
import json
import os
from urllib.parse import parse_qs

MAX_BODY = 20000

# telefonun gonderdigi json'da mesaj hangi isimle gelirse gelsin bulalim diye
METIN_ANAHTARLARI = ["text", "message", "msg", "body", "sms", "content"]
GONDEREN_ANAHTARLARI = ["from", "sender", "phone", "number"]

SAYFA_YOLU = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "index.html")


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
    govde = icerik.encode("utf-8")
    basliklar = "HTTP/1.1 " + durum + "\r\n"
    basliklar += "Content-Type: " + tip + "; charset=utf-8\r\n"
    basliklar += "Content-Length: " + str(len(govde)) + "\r\n"
    basliklar += "Connection: close\r\n\r\n"
    if sadece_baslik:  # HEAD isteginde govde gonderilmiyor
        govde = b""
    conn.sendall(basliklar.encode("utf-8") + govde)


def istek_isle(conn, addr, sms_isle, durum):
    try:
        conn.settimeout(10)  # telefon yarim birakirsa sonsuza kadar beklemeyelim
        # once basliklari oku (\r\n\r\n gelene kadar)
        veri = b""
        while b"\r\n\r\n" not in veri:
            parca = conn.recv(1024)
            if not parca or len(veri) > MAX_BODY:
                conn.close()
                return
            veri += parca
        bas, body = veri.split(b"\r\n\r\n", 1)
        satirlar = bas.decode("utf-8", errors="replace").split("\r\n")
        ilk = satirlar[0].split(" ")  # orn: POST /sms HTTP/1.1
        metod = ilk[0]
        yol = ilk[1] if len(ilk) > 1 else "/"

        basliklar = {}
        for s in satirlar[1:]:
            if ":" in s:
                k, v = s.split(":", 1)
                basliklar[k.strip().lower()] = v.strip()

        # body'nin tamamini oku
        uzunluk = int(basliklar.get("content-length", "0"))
        if uzunluk > MAX_BODY:
            cevap_gonder(conn, "413 Too Large", '{"error": "çok uzun"}', "application/json")
            conn.close()
            return
        while len(body) < uzunluk:
            parca = conn.recv(1024)
            if not parca:
                break
            body += parca

        yol = yol.split("?")[0]
        if metod in ("GET", "HEAD"):  # hosting sitesi ayakta miyiz diye HEAD atiyor
            head = metod == "HEAD"
            if yol == "/":
                with open(SAYFA_YOLU, encoding="utf-8") as f:
                    cevap_gonder(conn, "200 OK", f.read(), "text/html", head)
            elif yol == "/durum":
                cevap_gonder(conn, "200 OK", json.dumps(durum()), "application/json", head)
            else:
                cevap_gonder(conn, "404 Not Found", '{"error": "böyle bir sayfa yok"}', "application/json", head)
        elif metod == "POST":
            metin, gonderen = body_coz(body, basliklar.get("content-type", ""))
            kaynak = "web" if yol == "/kontrol" else "telefon"
            sonuc = sms_isle(metin.strip(), gonderen, kaynak)
            cevap_gonder(conn, "200 OK", json.dumps(sonuc, ensure_ascii=False), "application/json")
        else:
            cevap_gonder(conn, "405 Method Not Allowed", '{"error": "sadece GET/POST"}', "application/json")
    except Exception as e:
        print("[!] web istegi hatasi:", addr, e)
    conn.close()


def http_dongusu(port, sms_isle, durum):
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
        t = threading.Thread(target=istek_isle, args=(conn, addr, sms_isle, durum))
        t.daemon = True
        t.start()


def baslat(port, sms_isle, durum):
    # sms_isle ve durum: server.py'deki fonksiyonlar, parametre olarak veriyoruz (birbirini import etmesinler diye)
    t = threading.Thread(target=http_dongusu, args=(port, sms_isle, durum))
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
