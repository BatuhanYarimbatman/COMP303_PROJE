# terminal renkleri - Veysel
# client.py ve canli_izle.py ikisi de bunu kullaniyor
# ANSI kodlari: Mac/Linux terminali ve Spyder konsolu bunlari renk olarak gosteriyor
import os

if os.name == "nt":
    os.system("")  # windows terminalinde renkleri acmak icin bilinen bir hile

KIRMIZI = "\033[91m"
SARI = "\033[93m"
YESIL = "\033[92m"
GRI = "\033[90m"
KALIN = "\033[1m"
SIFIRLA = "\033[0m"


def seviye_rengi(seviye):
    if seviye == "YÜKSEK":
        return KIRMIZI
    if seviye == "ORTA":
        return SARI
    return YESIL


def skor_rengi(skor):
    # server'daki esiklerle ayni: 70 ve ustu yuksek, 40 ve ustu orta
    if skor >= 70:
        return KIRMIZI
    if skor >= 40:
        return SARI
    return YESIL


def skor_bari(skor, uzunluk=20):
    # 46 -> █████████░░░░░░░░░░░
    dolu = round(skor * uzunluk / 100)
    return "█" * dolu + "░" * (uzunluk - dolu)


def skor_satiri(skor, seviye):
    # renkli bar + skor + seviye tek satirda
    r = seviye_rengi(seviye)
    return r + skor_bari(skor) + " " + KALIN + str(skor) + "/100  " + seviye + SIFIRLA
