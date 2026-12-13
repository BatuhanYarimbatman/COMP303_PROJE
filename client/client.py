# terminal client - Veysel
import socket
import json
import sys
import os
import csv
import time

# renkler.py ayni klasorde, Spyder'dan calistirinca da bulsun diye path'e ekliyoruz
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from renkler import skor_satiri, skor_rengi, dokum_satiri, KIRMIZI, GRI, KALIN, SIFIRLA

HOST = "127.0.0.1"
PORT = 5050
CSV_DOSYASI = "sorgularim.csv"

# bu oturumda sorduklarimiz, 'kaydet' yazinca csv'ye yaziliyor
sorgularim = []

# baska bilgisayardaki sunucuya baglanmak icin: python client/client.py 192.168.1.20 5050
if len(sys.argv) > 1:
    HOST = sys.argv[1]
if len(sys.argv) > 2:
    PORT = int(sys.argv[2])


def gonder(s, sozluk):
    yazi = json.dumps(sozluk, ensure_ascii=False) + "\n"
    s.sendall(yazi.encode("utf-8"))


def cevap_al(s):
    # sunucu da \n ile bitiriyor
    buffer = b""
    while b"\n" not in buffer:
        data = s.recv(1024)
        if not data:
            return None  # sunucu kapandi
        buffer = buffer + data
    return json.loads(buffer.split(b"\n")[0].decode("utf-8"))


def sonucu_yazdir(cevap):
    if "error" in cevap:
        print(KIRMIZI + "Hata: " + cevap["error"] + SIFIRLA)
        return
    print("Risk skoru: " + skor_satiri(cevap["score"], cevap["level"]))
    if cevap.get("details"):
        print("  " + dokum_satiri(cevap["details"]))
    for r in cevap["reasons"]:
        print("  -", r)
    for u in cevap.get("warnings", []):
        print(GRI + "  (uyarı: " + u + ")" + SIFIRLA)
    print(GRI + "  (sorgu no: " + str(cevap["query_no"]) + ")" + SIFIRLA)


def istatistik_yazdir(cevap):
    # sunucudan gelen gecmis: [kaynak, mesajin basi, skor] listeleri
    print(KALIN + "Bu oturumda: " + str(cevap["total"]) + " sorgu" + SIFIRLA)
    if "db_total" in cevap:
        print(KALIN + "Veritabaninda toplam: " + str(cevap["db_total"]) + " sorgu" + SIFIRLA)
    for g in cevap["last"]:
        kaynak, mesaj, skor = g[0], g[1], g[2]
        print("  " + skor_rengi(skor) + str(skor).rjust(3) + SIFIRLA + "  " + kaynak.ljust(14) + " " + mesaj[:45])


def csv_kaydet():
    # utf-8-sig: Excel'de acinca Turkce harfler (ş, ğ, İ) bozuk cikmasin diye
    # ayirici ; cunku Turkce Excel virgulu ondalik sayi icin kullaniyor
    with open(CSV_DOSYASI, "w", newline="", encoding="utf-8-sig") as dosya:
        yazici = csv.writer(dosya, delimiter=";")
        yazici.writerow(["zaman", "mesaj", "skor", "seviye", "gerekceler"])
        for satir in sorgularim:
            yazici.writerow(satir)
    print(str(len(sorgularim)) + " sorgu kaydedildi: " + os.path.abspath(CSV_DOSYASI))


s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
try:
    s.connect((HOST, PORT))
except OSError:
    print("Sunucuya bağlanılamadı (" + HOST + ":" + str(PORT) + "). Önce server.py'yi çalıştır.")
    sys.exit(1)

print("Sunucuya baglandik. SMS'i yapistir. 'istatistik', 'kaydet' (csv) ya da 'q' ile cik.")

try:
    while True:
        try:
            text = input("\nSMS> ").strip()
        except EOFError:
            text = "q"  # girdi bittiyse cikalim

        if text == "":
            continue

        if text == "q":
            gonder(s, {"type": "quit"})
            cevap = cevap_al(s)
            if cevap is not None:
                print(cevap["msg"])
            break
        elif text == "istatistik":
            gonder(s, {"type": "stats"})
            cevap = cevap_al(s)
            if cevap is None:
                print("Sunucu kapandı.")
                break
            istatistik_yazdir(cevap)
            continue
        elif text == "kaydet":
            csv_kaydet()
            continue

        gonder(s, {"type": "check", "text": text})
        cevap = cevap_al(s)
        if cevap is None:
            print("Sunucu kapandı.")
            break
        sonucu_yazdir(cevap)
        if "score" in cevap:
            sorgularim.append([time.strftime("%Y-%m-%d %H:%M:%S"), text, cevap["score"],
                               cevap["level"], " | ".join(cevap["reasons"])])
except KeyboardInterrupt:
    print("\ncikiliyor...")
except OSError:
    print("Sunucuyla bağlantı koptu.")

s.close()
