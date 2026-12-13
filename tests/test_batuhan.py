# calistirma: python -m unittest discover -s tests   (internet gerekmez)
import os
import sys
import tempfile
import unittest
from unittest import mock

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(KOK)
sys.path.append(os.path.join(KOK, "server"))
sys.path.append(os.path.join(KOK, "batch"))

import bulk_scan
import gecmis_db
from detector.models import Message
from detector.usom import UsomDetector
from scraper import usom_fetcher


class BatuhanTest(unittest.TestCase):
    def setUp(self):
        klasor = tempfile.TemporaryDirectory()
        self.addCleanup(klasor.cleanup)
        self.liste = os.path.join(klasor.name, "liste.txt")
        self.db = os.path.join(klasor.name, "history.db")
        usom_fetcher.save_cache({"kotu.xyz", "bit.ly/abc", "10.0.0.1"},
                                "2026-12-01", self.liste)
        self.dedektor = UsomDetector(self.liste, guncelle=False)

    def skor(self, metin):
        return self.dedektor.analyze(Message(metin)).score

    def test_listedeki_linkler(self):
        for metin in ["https://www.KOTU.xyz/giris", "Kargonuz: odeme.kotu.xyz.",
                      "bit.ly/abc?x=1 tikla", "(http://10.0.0.1/a)"]:
            self.assertEqual(self.skor(metin), 100, metin)

    def test_temiz_mesajlar(self):
        for metin in ["Aksam geliyor musun?", "notkotu.xyz", "bit.ly/baska",
                      "mail at: ali@kotu.xyz"]:
            self.assertEqual(self.skor(metin), 0, metin)

    def test_guncelleme(self):
        with mock.patch.object(usom_fetcher, "fetch", return_value={"yeni.top"}):
            self.assertTrue(self.dedektor.guncelle())
        self.assertEqual(self.skor("yeni.top"), 100)

    def test_internet_yoksa_eski_liste(self):
        with mock.patch.object(usom_fetcher, "fetch", side_effect=OSError), \
                mock.patch.object(usom_fetcher, "fetch_mirror", side_effect=OSError):
            self.assertFalse(self.dedektor.guncelle())
        self.assertEqual(self.skor("kotu.xyz"), 100)

    def test_api_kapaliysa_ayna(self):
        # API calismazsa GitHub aynasindan gelen liste eklenmeli
        with mock.patch.object(usom_fetcher, "fetch", side_effect=OSError), \
                mock.patch.object(usom_fetcher, "fetch_mirror", return_value={"ayna.top"}):
            self.assertTrue(self.dedektor.guncelle())
        self.assertEqual(self.skor("ayna.top"), 100)
        self.assertEqual(self.skor("kotu.xyz"), 100)  # eski kayitlar silinmedi

    def test_ayna_dosyasi_ayristirma(self):
        metin = {"urls.txt": "Kotu.COM\nodeme.top\n", "ips.txt": "1.2.3.4\n"}
        with mock.patch.object(usom_fetcher, "_metin_indir",
                               side_effect=lambda url: metin[url.rsplit("/", 1)[1]]):
            self.assertEqual(usom_fetcher.fetch_mirror(), {"kotu.com", "odeme.top", "1.2.3.4"})

    def test_ayna_bossa_hata(self):
        with mock.patch.object(usom_fetcher, "_metin_indir", return_value=""):
            with self.assertRaises(ValueError):
                usom_fetcher.fetch_mirror()

    def test_toplu_tarama_dosya_okuma(self):
        csv_yolu = os.path.join(os.path.dirname(self.db), "m.csv")
        with open(csv_yolu, "w", encoding="utf-8-sig") as f:  # Excel gibi BOM'lu
            f.write("text,label\nİade'niz hazır,spam\n,spam\nMerhaba,legitimate\n")
        self.assertEqual(bulk_scan.mesajlari_oku(csv_yolu), ["İade'niz hazır", "Merhaba"])
        txt_yolu = os.path.join(os.path.dirname(self.db), "m.txt")
        with open(txt_yolu, "w", encoding="utf-8") as f:
            f.write("bir\n\niki\n")
        self.assertEqual(bulk_scan.mesajlari_oku(txt_yolu), ["bir", "iki"])

    def test_veritabani(self):
        sonuc = {"score": 46, "level": "ORTA"}
        gecmis_db.kaydet("test", "İade'niz hazır", sonuc, self.db)
        satir = gecmis_db.son_sorgular(yol=self.db)[0]
        self.assertEqual(satir[2:], ("İade'niz hazır", 46, "ORTA"))


if __name__ == "__main__":
    unittest.main()
