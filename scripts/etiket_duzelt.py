# TurkishSMS'teki "spam" etiketi aslinda "istenmeyen reklam" demek. Mudo, Vakifbank gibi
# gercek kampanyalar da spam yaziyor, model de her reklama dolandirici diyordu.
# Bu script spam etiketini "reklam" yapiyor, asagidaki istisnalari elle ayirdik.
import csv
from pathlib import Path

DOSYA = Path(__file__).resolve().parent.parent / "data" / "turkish_sms.csv"

# reklam degil, gercekten dolandiricilik olanlar (sahte hediye, sahte ikramiye)
DOLANDIRICI = ["7551880", "PEPSI DANISMA MERKEZI"]
# reklam degil, dolandiriciliga karsi uyari mesajlari
NORMAL = ["dijital sertifika yukleme", "asayis.pol.tr"]


def yeni_etiket(metin, etiket):
    if etiket != "spam":
        return etiket
    if any(k in metin for k in DOLANDIRICI):
        return "dolandirici"
    if any(k in metin for k in NORMAL):
        return "legitimate"
    return "reklam"


def main():
    with open(DOSYA, encoding="utf-8-sig", newline="") as f:
        satirlar = list(csv.reader(f))
    sayac = {}
    for s in satirlar[1:]:
        s[1] = yeni_etiket(s[0], s[1])
        sayac[s[1]] = sayac.get(s[1], 0) + 1
    with open(DOSYA, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(satirlar)
    print(sayac)


if __name__ == "__main__":
    main()
