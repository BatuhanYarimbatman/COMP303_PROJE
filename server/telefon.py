# telefondan gelen SMS'leri alan kucuk HTTP sunucusu - Veysel
# Flask kullanmadik, HTTP de aslinda TCP uzerinden giden duz yazi.
# iPhone Kestirmeler ya da telefonun tarayicisi buraya POST atiyor.
import socket
import threading
import json
from urllib.parse import parse_qs

MAX_BODY = 20000

# telefonun gonderdigi json'da mesaj hangi isimle gelirse gelsin bulalim diye
METIN_ANAHTARLARI = ["text", "message", "msg", "body", "sms", "content"]
GONDEREN_ANAHTARLARI = ["from", "sender", "phone", "number"]

FORM_SAYFASI = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>SMS Dedektör</title></head>
<body style="font-family:sans-serif;max-width:500px;margin:20px auto;padding:10px">
<h2>Red Foxes SMS Dedektör</h2>
<form method="POST" action="/sms">
<textarea name="text" rows="6" style="width:100%" placeholder="Şüpheli SMS'i buraya yapıştır"></textarea><br><br>
<button type="submit" style="font-size:18px;padding:10px 20px">Kontrol et</button>
</form>
SONUC
</body></html>"""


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


def cevap_gonder(conn, durum, icerik, tip):
    govde = icerik.encode("utf-8")
    basliklar = "HTTP/1.1 " + durum + "\r\n"
    basliklar += "Content-Type: " + tip + "; charset=utf-8\r\n"
    basliklar += "Content-Length: " + str(len(govde)) + "\r\n"
    basliklar += "Connection: close\r\n\r\n"
    conn.sendall(basliklar.encode("utf-8") + govde)


def sonuc_html(sonuc):
    if "error" in sonuc:
        return "<p style='color:red'>" + sonuc["error"] + "</p>"
    renk = "green"
    if sonuc["level"] == "ORTA":
        renk = "orange"
    if sonuc["level"] == "YÜKSEK":
        renk = "red"
    h = "<h1 style='color:" + renk + "'>" + str(sonuc["score"]) + " / 100 - " + sonuc["level"] + "</h1><ul>"
    for r in sonuc["reasons"]:
        h += "<li>" + r.replace("<", "&lt;") + "</li>"
    return h + "</ul>"


def istek_isle(conn, addr, sms_isle):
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

        if metod == "GET":
            # telefonun tarayicisindan acinca form cikiyor
            cevap_gonder(conn, "200 OK", FORM_SAYFASI.replace("SONUC", ""), "text/html")
        elif metod == "POST":
            tip = basliklar.get("content-type", "")
            metin, gonderen = body_coz(body, tip)
            sonuc = sms_isle(metin.strip(), gonderen, "telefon")
            if "x-www-form-urlencoded" in tip and "json" not in yol:
                # tarayicidan geldiyse sayfa olarak goster
                cevap_gonder(conn, "200 OK", FORM_SAYFASI.replace("SONUC", sonuc_html(sonuc)), "text/html")
            else:
                cevap_gonder(conn, "200 OK", json.dumps(sonuc, ensure_ascii=False), "application/json")
        else:
            cevap_gonder(conn, "405 Method Not Allowed", '{"error": "sadece GET/POST"}', "application/json")
    except Exception as e:
        print("[!] telefon istegi hatasi:", addr, e)
    conn.close()


def http_dongusu(port, sms_isle):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("0.0.0.0", port))
    except OSError:
        print("[!] Telefon portu", port, "kullanımda, telefon alıcısı kapalı")
        return
    s.listen()
    while True:
        conn, addr = s.accept()
        # her istek icin yine ayri thread
        t = threading.Thread(target=istek_isle, args=(conn, addr, sms_isle))
        t.daemon = True
        t.start()


def baslat(port, sms_isle):
    # sms_isle: server.py'deki fonksiyon, parametre olarak veriyoruz (birbirini import etmesinler diye)
    t = threading.Thread(target=http_dongusu, args=(port, sms_isle))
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
