# canli izleme ekrani - projeksiyonda bu acik duracak
# telefondan ya da client'lardan gelen her sms burada aninda gorunuyor
import socket
import json
import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # renkler.py ayni klasorde
from renkler import skor_satiri, seviye_rengi, KALIN, SIFIRLA

HOST = "127.0.0.1"
PORT = 5050
if len(sys.argv) > 1:
    HOST = sys.argv[1]
if len(sys.argv) > 2:
    PORT = int(sys.argv[2])  # client.py gibi port da verilebilsin

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
try:
    s.connect((HOST, PORT))
except OSError:
    print("Sunucuya bağlanılamadı. Önce server.py'yi çalıştır.")
    sys.exit(1)

s.sendall((json.dumps({"type": "watch"}) + "\n").encode("utf-8"))
print("Canlı izleme açık, SMS bekleniyor... (çıkmak için Ctrl+C)\n")

buffer = b""
try:
    while True:
        data = s.recv(1024)
        if not data:
            print("Sunucu kapandı.")
            break
        buffer = buffer + data
        # birden fazla satir ayni anda gelebilir, hepsini isliyoruz
        while b"\n" in buffer:
            satir, buffer = buffer.split(b"\n", 1)
            m = json.loads(satir.decode("utf-8"))
            if m.get("type") != "live":
                continue
            sonuc = m["result"]
            r = seviye_rengi(sonuc["level"])
            print(r + "----------------------------------------" + SIFIRLA)
            print("Kaynak :", m["source"], m["from"])
            print("Mesaj  :", KALIN + m["text"][:200] + SIFIRLA)
            print("SKOR   :", skor_satiri(sonuc["score"], sonuc["level"]))
            for r in sonuc["reasons"]:
                print("   -", r)
except KeyboardInterrupt:
    print("\ncikiliyor...")
s.close()
