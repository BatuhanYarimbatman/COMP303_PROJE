# web sayfalarinin istedigi veriler: isaretleme, toplu tarama, istatistik - Veysel
import csv
import io
import json
import multiprocessing
import os
import re
import sys
import threading
import time
from contextlib import closing
from datetime import datetime

import pandas as pd

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(KOK)

import gecmis_db
from detector import rules
from detector.models import Message

# Render kendi bilgisayarlarinda RENDER diye bir degisken tanimliyor.
# internetteyken herkes ayni siteye girdigi icin mesaj metinlerini kaydetmiyoruz ve gostermiyoruz
INTERNETTE = "RENDER" in os.environ

MAX_LISTE = 1000      # bir seferde en fazla bu kadar mesaj
MAX_SMS = 2000
HAVUZ_SINIRI = 200    # bundan kisa listede process acmak taramadan uzun suruyor
HAVUZ_BEKLE = 60      # process'lerden bu kadar saniye cevap gelmezse sirayla devam

# telefon goruntusunde kelimelerin altini bu gruplara gore ciziyoruz
GRUPLAR = [("baski", rules.URGENCY + rules.THREAT), ("vaat", rules.PRIZE + rules.PRIZE_WEAK),
           ("para", rules.MONEY), ("kargo", rules.PARCEL), ("bilgi", rules.CREDENTIAL),
           ("tikla", rules.CTA)]

bilinen_kelimeler = set()  # modelin egitimde gordugu kelimeler, sunucu acilirken doluyor

tarama_lock = threading.Lock()  # ayni anda tek toplu tarama, sunucu bogulmasin


def isaretle(text):
    # mesajin hangi harfleri arasinda supheli bir sey var: [baslangic, bitis, tur]
    bulunan = []
    for link in Message(text).links:
        yer = text.find(str(link))
        if yer >= 0:
            # kurumun kendi adresi (migros.com.tr) kirmizi gorunmesin
            bulunan.append([yer, yer + len(link), "resmi" if rules.resmi_mi(link.domain) else "link"])

    sade = rules.katla(text)
    if len(sade) == len(text):  # harf sayisi degistiyse yerler kayar, o zaman sadece linkler
        for tur, kelimeler in GRUPLAR:
            for kelime in kelimeler:
                for m in rules.re.finditer(r"(?<![a-z0-9])" + rules.re.escape(kelime) + "[a-z0-9]*", sade):
                    bulunan.append([m.start(), m.end(), tur])

    # ust uste binenlerden ilk ve uzun olani al
    bulunan.sort(key=lambda b: (b[0], -b[1]))
    temiz = []
    for b in bulunan:
        if not temiz or b[0] >= temiz[-1][1]:
            temiz.append(b)
    return temiz


def kelimeleri_al(dedektorler):
    # vectorizer'in sozlugunde "kargo teslim" gibi ikililer de var, sadece tek kelimeler lazim
    for det in dedektorler:
        model = getattr(det, "model", None)
        if det.name == "ml" and model is not None:
            sozluk = model.named_steps["tfidf"].vocabulary_
            bilinen_kelimeler.update(rules.katla(k) for k in sozluk if " " not in k)


def neden_belirsiz(text):
    # "123456", sadece link ya da ingilizce mesaj gelince model tahmin yapamiyor,
    # dusuk skoru "temiz" diye gostermek yanlis olur. "" donerse sorun yok
    for link in Message(text).links:
        text = text.replace(str(link), " ")
    kelimeler = re.findall("[a-z]{2,}", rules.katla(text))
    if not kelimeler:
        return "kisa"
    taninan = sum(k in bilinen_kelimeler for k in kelimeler)
    if bilinen_kelimeler and taninan / len(kelimeler) < 0.25:
        return "dil"
    return ""


def ayrinti_ekle(text, sonuc):
    # tek mesajlik sayfada gosterilen ek bilgiler
    if "error" not in sonuc:
        sonuc["marks"] = isaretle(text)
        sonuc["unsure"] = neden_belirsiz(text) if sonuc["level"] == "DÜŞÜK" else ""
        sonuc["rules"] = [[agirlik, neden] for agirlik, neden in rules.degerlendir(Message(text))[1]]
    return sonuc


def listeyi_coz(ad, icerik):
    # csv ise "text" ya da "mesaj" sutunu, yoksa ilk sutun. txt ise her satir bir mesaj
    icerik = icerik.lstrip("\ufeff")
    if ad.lower().endswith(".csv"):
        ilk = icerik.split("\n", 1)[0]
        ayrac = ";" if ilk.count(";") > ilk.count(",") else ","  # turkce Excel ; koyuyor
        satirlar = [s for s in csv.reader(io.StringIO(icerik), delimiter=ayrac) if s]
        if not satirlar:
            return []
        basliklar = [b.strip().lower() for b in satirlar[0]]
        sutun = 0
        for isim in ("text", "mesaj", "sms", "message"):
            if isim in basliklar:
                sutun = basliklar.index(isim)
                satirlar = satirlar[1:]
                break
        mesajlar = [s[sutun] for s in satirlar if len(s) > sutun]
    else:
        mesajlar = icerik.splitlines()
    return [m.strip()[:MAX_SMS] for m in mesajlar if m.strip()]


def ornek_liste():
    # kendi yazdigimiz mesajlar
    with open(os.path.join(KOK, "data", "own_sms.csv"), encoding="utf-8-sig") as f:
        return listeyi_coz("own_sms.csv", f.read())


def toplu_tara(mesajlar, skor_hesapla):
    # sonuclari tek tek yield ediyoruz, sayfa hepsinin bitmesini beklemeden gosteriyor
    isci = min(4, os.cpu_count() or 1)
    havuzlu = not INTERNETTE and isci > 1 and len(mesajlar) >= HAVUZ_SINIRI
    yield {"total": len(mesajlar), "method": "multiprocessing" if havuzlu else "sirali",
           "workers": isci if havuzlu else 1}

    with tarama_lock:
        baslangic = time.perf_counter()
        sonuclar = []
        if havuzlu:
            # Batuhan'in toplu tarama kodundaki isciler: her process modeli kendi yukluyor
            from batch import bulk_scan
            try:
                with multiprocessing.Pool(isci, initializer=bulk_scan._isci_hazirla) as havuz:
                    gelen = havuz.imap(bulk_scan.skor_hesapla, mesajlar)
                    for _ in mesajlar:
                        sonuclar.append(gelen.next(HAVUZ_BEKLE))
                        yield satir(len(sonuclar) - 1, sonuclar[-1])
            except (multiprocessing.TimeoutError, OSError) as e:
                print("[!] process havuzu calismadi, sirayla devam:", repr(e))
        for i in range(len(sonuclar), len(mesajlar)):
            sonuclar.append(skor_hesapla(mesajlar[i]))
            yield satir(i, sonuclar[-1])
        sure = time.perf_counter() - baslangic
    gecmise_yaz(mesajlar, sonuclar)
    yield {"done": True, "seconds": round(sure, 2)}


def yaris(skor_hesapla):
    # ayni 850 mesaj once sirayla, sonra 4 process ile. ikisi ayni anda calissa
    # islemciyi paylasirlardi, sure yanlis cikardi
    if INTERNETTE:
        yield {"error": "Bu yarış laptopta çalışıyor. Ücretsiz sunucuda tek işlemcinin küçük bir parçası var, process açmak hızlandırmıyor."}
        return
    from batch import bulk_scan
    mesajlar = bulk_scan.mesajlari_oku(bulk_scan.VARSAYILAN_VERI)
    isci = min(4, os.cpu_count() or 1)
    yield {"total": len(mesajlar), "workers": isci}
    with tarama_lock:
        t0 = time.perf_counter()
        for i, mesaj in enumerate(mesajlar, 1):
            skor_hesapla(mesaj)
            if i % 25 == 0 or i == len(mesajlar):
                yield {"lane": "sirali", "count": i, "seconds": round(time.perf_counter() - t0, 2)}

        yield {"opening": True}
        t0 = time.perf_counter()
        try:
            with multiprocessing.Pool(isci, initializer=bulk_scan._isci_hazirla) as havuz:
                # butun isciler modeli yuklesin, acilis suresini ayri yaziyoruz
                havuz.map_async(bulk_scan._hazir, range(isci * 4), chunksize=1).get(HAVUZ_BEKLE)
                yield {"opened": round(time.perf_counter() - t0, 2)}
                t0 = time.perf_counter()
                gelen = havuz.imap(bulk_scan.skor_hesapla, mesajlar)
                for i in range(1, len(mesajlar) + 1):
                    gelen.next(HAVUZ_BEKLE)
                    if i % 25 == 0 or i == len(mesajlar):
                        yield {"lane": "process", "count": i, "seconds": round(time.perf_counter() - t0, 2)}
        except (multiprocessing.TimeoutError, OSError) as e:
            print("[!] yarista process havuzu acilmadi:", repr(e))
            yield {"error": "Process'ler açılamadı, bir daha dene."}


def satir(i, sonuc):
    return {"i": i, "score": sonuc["score"], "level": sonuc["level"],
            "reason": sonuc["reasons"][0] if sonuc["score"] == 100 else en_onemli(sonuc)}


def en_onemli(sonuc):
    # tabloda tek neden gosteriyoruz: kurallarin ilki en agir olani
    for d in sonuc["details"]:
        if d["detector"] == "rules" and d["reasons"]:
            return d["reasons"][0]
    return ""


def gecmise_yaz(mesajlar, sonuclar):
    # hepsini tek seferde (tek commit) yaziyoruz, tek tek yazmak cok yavas
    zaman = datetime.now().isoformat(timespec="seconds")
    try:
        with closing(gecmis_db.baglan(gecmis_db.DB_YOLU)) as db, db:
            db.executemany("INSERT INTO sorgular (zaman, kaynak, mesaj, skor, seviye) VALUES (?, ?, ?, ?, ?)",
                           [(zaman, "toplu", "" if INTERNETTE else m, s["score"], s["level"])
                            for m, s in zip(mesajlar, sonuclar)])
    except Exception as e:
        print("[!] toplu tarama gecmise yazilamadi:", e)


def kaynak_adi(kaynak):
    if kaynak.startswith("client"):  # "client 53122" gibi, sondaki port
        return "client"
    return kaynak


def istatistik():
    with closing(gecmis_db.baglan(gecmis_db.DB_YOLU)) as db:
        toplam = db.execute("SELECT COUNT(*) FROM sorgular").fetchone()[0]
        df = pd.read_sql_query("SELECT zaman, kaynak, mesaj, skor, seviye FROM sorgular "
                               "ORDER BY id DESC LIMIT 5000", db)
    df["kaynak"] = df["kaynak"].map(kaynak_adi)
    # skorlari onar onar grupla: 0-9, 10-19, ... 90-100
    dilim = (df["skor"].astype(int) // 10).clip(upper=9).value_counts()
    simdi = datetime.now()
    son = []
    for s in df.head(12).itertuples():
        once = int((simdi - datetime.fromisoformat(s.zaman)).total_seconds())
        son.append({"ago": max(0, once), "source": s.kaynak, "score": int(s.skor), "level": s.seviye,
                    "text": "" if INTERNETTE else s.mesaj[:160]})
    return {"total": toplam, "counted": len(df), "public": INTERNETTE,
            "levels": {k: int(v) for k, v in df["seviye"].value_counts().items()},
            "sources": {k: int(v) for k, v in df["kaynak"].value_counts().items()},
            "bins": [int(dilim.get(i, 0)) for i in range(10)], "last": son}


def json_satirlari(parcalar):
    # her sonuc ayri satirda json, client protokolumuzle ayni mantik
    for p in parcalar:
        yield (json.dumps(p, ensure_ascii=False) + "\n").encode("utf-8")
