# canli izleme ekrani - projeksiyonda bu acik duracak
# telefondan ya da client'lardan gelen her sms burada aninda gorunuyor
# sunucu kapanip tekrar acilirsa kendi kendine yeniden baglaniyor
import socket
import json
import sys
import os
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # renkler.py ayni klasorde
from renkler import skor_satiri, seviye_rengi, dokum_satiri, GRI, KALIN, SIFIRLA

HOST = "127.0.0.1"
PORT = 5050
if len(sys.argv) > 1:
    HOST = sys.argv[1]
if len(sys.argv) > 2:
    PORT = int(sys.argv[2])  # client.py gibi port da verilebilsin

BEKLEME = 3  # baglanti yoksa kac saniyede bir tekrar deniyoruz


def sms_yazdir(m):
    sonuc = m["result"]
    r = seviye_rengi(sonuc["level"])
    print(r + "----------------------------------------" + SIFIRLA)
    print("Kaynak :", m["source"], m["from"])
    print("Mesaj  :", KALIN + m["text"][:200] + SIFIRLA)
    print("SKOR   :", skor_satiri(sonuc["score"], sonuc["level"]))
    if sonuc.get("details"):
        print("         " + dokum_satiri(sonuc["details"]))
    for g in sonuc["reasons"]:
        print("   -", g)


def izle():
    # bir baglanti boyunca gelenleri yazdiriyor, sunucu kapaninca geri donuyor
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.connect((HOST, PORT))
        s.sendall((json.dumps({"type": "watch"}) + "\n").encode("utf-8"))
        print("Canlı izleme açık, SMS bekleniyor... (çıkmak için Ctrl+C)\n")
        global uyari_yazildi
        uyari_yazildi = False
        buffer = b""
        while True:
            data = s.recv(1024)
            if not data:
                return  # sunucu kapandi
            buffer = buffer + data
            # birden fazla satir ayni anda gelebilir, hepsini isliyoruz
            while b"\n" in buffer:
                satir, buffer = buffer.split(b"\n", 1)
                m = json.loads(satir.decode("utf-8"))
                if m.get("type") == "live":
                    sms_yazdir(m)
    finally:
        s.close()


uyari_yazildi = False  # ayni uyariyi 3 sn'de bir tekrar tekrar yazmayalim
try:
    while True:
        try:
            izle()
            print(GRI + "Sunucu kapandı, yeniden bağlanmayı deniyorum..." + SIFIRLA)
            uyari_yazildi = True
        except OSError:
            if not uyari_yazildi:
                print(GRI + "Sunucuya bağlanılamadı (" + HOST + ":" + str(PORT) + "), "
                      + str(BEKLEME) + " sn'de bir tekrar deniyorum..." + SIFIRLA)
                uyari_yazildi = True
        time.sleep(BEKLEME)
except KeyboardInterrupt:
    print("\ncikiliyor...")
