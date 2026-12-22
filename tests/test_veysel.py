# sunucu, protokol, formul ve ortak siniflarin testleri - Veysel
# calistirma (proje klasorunde): python -m unittest discover -s tests
import json
import os
import socket
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(KOK)
sys.path.append(os.path.join(KOK, "server"))
os.environ["USOM_GUNCELLEME"] = "0"  # testte USOM listesi internetten inmesin

from detector.base import Detector, kayitli_dedektorler
from detector.models import Link, Message, RiskReport
import server
import web_veri

TEST_PORT = 5123
WEB_TEST_PORT = 8123


class LinkTesti(unittest.TestCase):
    def test_ciplak_link_bulunuyor(self):
        m = Message("Kargonuz bekliyor ptt-odeme.net/abc.")
        self.assertEqual(m.links, ["ptt-odeme.net/abc"])
        self.assertEqual(m.links[0].domain, "ptt-odeme.net")
        self.assertEqual(m.links[0].uzanti, "net")

    def test_kisaltilmis_link(self):
        link = Message("Tikla: https://bit.ly/x1").links[0]
        self.assertTrue(link.kisaltilmis)

    def test_mail_ve_sayilar_link_sayilmiyor(self):
        self.assertEqual(Message("mail: ali@gmail.com, tutar 1.500 TL, saat 14:00").links, [])

    def test_ip_adresi(self):
        link = Message("http://185.12.3.4:8080/giris").links[0]
        self.assertTrue(link.ip_mi)
        self.assertEqual(link.domain, "185.12.3.4")

    def test_link_hala_string(self):
        # eski kodlar message.links'i string gibi kullaniyor, bozulmamali
        link = Message("www.ornek.com").links[0]
        self.assertIsInstance(link, str)
        self.assertIsInstance(link, Link)
        self.assertEqual(link.upper(), "WWW.ORNEK.COM")


class KayitTesti(unittest.TestCase):
    def test_yeni_dedektor_kendiliginden_kaydoluyor(self):
        class DenemeDedektor(Detector):
            name = "deneme"

            def analyze(self, message):
                return RiskReport(self.name, 0)

        self.assertIs(kayitli_dedektorler()["deneme"], DenemeDedektor)

    def test_abstract_sinif_kaydolmuyor(self):
        class YarimDedektor(Detector):  # analyze yazilmamis
            name = "yarim"

        self.assertNotIn("yarim", kayitli_dedektorler())
        self.assertNotIn("detector", kayitli_dedektorler())


class FormulTesti(unittest.TestCase):
    def rapor(self, **skorlar):
        return {isim: RiskReport(isim, s) for isim, s in skorlar.items()}

    def test_usom_listesindeyse_100(self):
        self.assertEqual(server.skor_formulu(self.rapor(usom=100, ml=0, rules=0)), 100)

    def test_usom_yoksa_07_ml_03_kural(self):
        # 0.7*80 + 0.3*50 = 71
        self.assertEqual(server.skor_formulu(self.rapor(usom=0, ml=80, rules=50)), 71)

    def test_bariz_dolandirici_yuksek_olabiliyor(self):
        # eski formulde usom 0 iken en fazla 50 cikiyordu
        self.assertGreaterEqual(server.skor_formulu(self.rapor(usom=0, ml=100, rules=100)), 70)

    def test_sahte_marka_adresi_her_zaman_yuksek(self):
        # model reklama benzetse de rossmann-hediye.xyz gibi bir link varsa YUKSEK
        raporlar = self.rapor(usom=0, ml=5, rules=60)
        raporlar["rules"].en_az = 70
        self.assertEqual(server.skor_formulu(raporlar), 70)

    def test_bir_dedektor_atlanirsa_digeri_tamamliyor(self):
        self.assertEqual(server.skor_formulu(self.rapor(usom=0, rules=60)), 60)

    def test_seviyeler(self):
        self.assertEqual(server.seviye_bul(70), "YÜKSEK")
        self.assertEqual(server.seviye_bul(69), "ORTA")
        self.assertEqual(server.seviye_bul(40), "ORTA")
        self.assertEqual(server.seviye_bul(39), "DÜŞÜK")


def gonder(s, sozluk):
    s.sendall((json.dumps(sozluk, ensure_ascii=False) + "\n").encode("utf-8"))


def cevap_al(s):
    buffer = b""
    while b"\n" not in buffer:
        buffer = buffer + s.recv(4096)
    return json.loads(buffer.split(b"\n")[0].decode("utf-8"))


class SunucuTesti(unittest.TestCase):
    # gercek sunucuyu ayri bir process olarak acip socket ile konusuyoruz
    @classmethod
    def setUpClass(cls):
        cls.sunucu = subprocess.Popen(
            [sys.executable, os.path.join(KOK, "server", "server.py"), str(TEST_PORT)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=dict(os.environ, PORT=str(WEB_TEST_PORT)))
        for _ in range(100):  # sunucu acilana kadar bekle (en fazla ~20 sn)
            try:
                socket.create_connection(("127.0.0.1", TEST_PORT), timeout=1).close()
                return
            except OSError:
                time.sleep(0.2)
        raise RuntimeError("sunucu acilmadi")

    @classmethod
    def tearDownClass(cls):
        cls.sunucu.terminate()
        cls.sunucu.wait()

    def baglan(self):
        return socket.create_connection(("127.0.0.1", TEST_PORT), timeout=10)

    def test_check_cevabi(self):
        with self.baglan() as s:
            gonder(s, {"type": "check", "text": "Selam, akşam yemeğe geliyor musun?"})
            cevap = cevap_al(s)
        for alan in ("score", "level", "reasons", "details", "query_no"):
            self.assertIn(alan, cevap)
        self.assertTrue(0 <= cevap["score"] <= 100)

    def test_bozuk_girisler_sunucuyu_dusurmuyor(self):
        with self.baglan() as s:
            s.sendall(b"{bozuk\n")
            self.assertEqual(cevap_al(s), {"error": "json bozuk"})
            gonder(s, {"type": "check", "text": 123})
            self.assertEqual(cevap_al(s), {"error": "mesaj metin olmalı"})
            gonder(s, {"type": "check", "text": "   "})
            self.assertEqual(cevap_al(s), {"error": "boş mesaj"})
            gonder(s, {"type": "xyz"})
            self.assertEqual(cevap_al(s), {"error": "bilinmeyen tip"})
            # hala calisiyor mu
            gonder(s, {"type": "check", "text": "merhaba"})
            self.assertIn("score", cevap_al(s))

    def test_ayni_anda_bircok_client_sayac_kaybolmuyor(self):
        # 20 client ayni anda 5'er sorgu: Lock calisiyorsa sayac tam 100 artmali
        with self.baglan() as s:
            gonder(s, {"type": "stats"})
            once = cevap_al(s)["total"]
        hatalar = []

        def client():
            try:
                with self.baglan() as s:
                    for i in range(5):
                        gonder(s, {"type": "check", "text": "Tebrikler ödül kazandınız " + str(i)})
                        if "score" not in cevap_al(s):
                            hatalar.append("skor yok")
            except Exception as e:
                hatalar.append(e)

        threadler = [threading.Thread(target=client) for _ in range(20)]
        for t in threadler:
            t.start()
        for t in threadler:
            t.join()
        with self.baglan() as s:
            gonder(s, {"type": "stats"})
            sonra = cevap_al(s)["total"]
        self.assertEqual(hatalar, [])
        self.assertEqual(sonra - once, 100)

    def web(self, yol, metin=None, govde=None):
        # metin ya da govde verilirse POST, verilmezse GET
        veri = None
        if metin is not None:
            govde = {"text": metin}
        if govde is not None:
            veri = json.dumps(govde).encode("utf-8")
        istek = urllib.request.Request("http://127.0.0.1:" + str(WEB_TEST_PORT) + yol, data=veri,
                                       headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(istek, timeout=60) as cevap:
            return cevap.read().decode("utf-8")

    def test_web_sayfasi(self):
        for yol in ("/", "/toplu", "/canli", "/katil", "/oyun", "/istatistik", "/nasil"):
            self.assertIn("ortak.js", self.web(yol))
        self.assertIn("usom", json.loads(self.web("/durum")))
        for yol in ("/olmayan", "/../data/own_sms.csv", "/../server/server.py"):  # web klasorunden disari cikilmasin
            with self.assertRaises(urllib.error.HTTPError):
                self.web(yol)

    def test_web_kontrol(self):
        kotu = json.loads(self.web("/kontrol", "PTT kargonuz teslim edilemedi: ptt-teslimat.xyz"))
        iyi = json.loads(self.web("/kontrol", "Kanka yarın lab kaçta?"))
        self.assertEqual(kotu["level"], "YÜKSEK")
        self.assertEqual(iyi["level"], "DÜŞÜK")
        self.assertEqual(json.loads(self.web("/kontrol", " ")), {"error": "boş mesaj"})
        # sayfada alti cizilecek yerler
        self.assertIn([len("PTT kargonuz teslim edilemedi: "), 47, "link"], kotu["marks"])

    def test_taninmayan_mesaj(self):
        # dusuk skoru "temiz" diye gostermeyelim
        for metin, beklenen in (("123456", "kisa"), ("Hi how are you today my friend", "dil"), ("Kanka yarın lab kaçta?", "")):
            self.assertEqual(json.loads(self.web("/kontrol", metin))["unsure"], beklenen)
        reklam = json.loads(self.web("/kontrol", "Migros'ta hafta sonu %30 indirim! migros.com.tr"))
        self.assertEqual(reklam["marks"][-1][2], "resmi")

    def test_hiz_yarisi(self):
        satirlar = [json.loads(s) for s in self.web("/yaris", govde={}).splitlines()]
        for kulvar in ("sirali", "process"):  # ikisi de butun mesajlari bitirmeli
            self.assertEqual([s["count"] for s in satirlar if s.get("lane") == kulvar][-1], satirlar[0]["total"])

    def test_canli_ekran(self):
        def canli(yol, **veri):
            return json.loads(self.web("/canli/" + yol, govde=veri))
        ekran = canli("ac")
        oda = ekran["room"]
        sms = "Kargonuz teslim edilemedi, hemen tıklayın bit.ly/kargo1"
        self.assertIn("score", canli("gonder", room=oda, phone="a", text=sms))
        self.assertIn("wait", canli("gonder", room=oda, phone="a", text=sms))  # 5 saniye dolmadi
        self.assertIn("score", canli("gonder", room=oda, phone="b", text=sms))
        durum = canli("veri", room=oda)
        self.assertEqual((len(durum["scores"]), durum["phones"]), (2, 2))
        self.assertNotIn("Kargonuz", json.dumps(durum))  # mesaj metni ekrana gitmiyor
        self.assertIn("error", canli("temizle", room=oda, key="yanlis"))
        self.assertEqual(canli("temizle", room=oda, key=ekran["key"])["scores"], [])
        self.assertEqual(canli("ac", room=oda, key=ekran["key"])["room"], oda)  # sayfa yenilenince ayni oda
        self.assertNotEqual(canli("ac", room=oda, key="yanlis")["room"], oda)

    def toplu(self, ad, icerik):
        istek = urllib.request.Request("http://127.0.0.1:" + str(WEB_TEST_PORT) + "/toplu",
                                       data=json.dumps({"name": ad, "content": icerik}).encode("utf-8"))
        with urllib.request.urlopen(istek, timeout=30) as cevap:
            return [json.loads(s) for s in cevap.read().decode("utf-8").splitlines()]

    def test_toplu_tarama(self):
        once = json.loads(self.web("/veri"))["total"]
        satirlar = self.toplu("liste.csv", "no;mesaj\n1;Kanka yarın lab kaçta?\n2;PTT kargonuz teslim edilemedi: ptt-teslimat.xyz\n")
        self.assertEqual(satirlar[1]["total"], 2)
        self.assertEqual([s["level"] for s in satirlar[2:4]], ["DÜŞÜK", "YÜKSEK"])
        self.assertTrue(satirlar[-1]["done"])
        self.assertEqual(json.loads(self.web("/veri"))["total"], once + 2)
        self.assertIn("error", self.toplu("bos.txt", "\n\n")[0])
        self.assertIn("error", self.toplu("uzun.txt", "a\n" * 1001)[0])

    def test_internette_metin_saklanmiyor(self):
        # Render'da herkes ayni sayfayi goruyor, baskasinin mesaji gorunmesin
        sonuc = {"score": 5, "level": "DÜŞÜK", "reasons": [], "warnings": [], "details": []}
        with mock.patch.object(server, "INTERNETTE", True), mock.patch.object(web_veri, "INTERNETTE", True), \
                mock.patch.object(server, "skor_hesapla", return_value=sonuc):
            server.sms_isle("gizli mesaj 4821", "0555", "web")
            list(web_veri.toplu_tara(["gizli mesaj 4821"], server.skor_hesapla))
        son = web_veri.istatistik()["last"][:2]
        self.assertEqual([s["text"] for s in son], ["", ""])


if __name__ == "__main__":
    unittest.main()
