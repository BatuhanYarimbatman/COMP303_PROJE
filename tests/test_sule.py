# Şule'nin dedektörlerinin testleri | Şule
# çalıştırma (proje klasöründe): python -m unittest discover -s tests   (internet gerekmez)
import csv
import os
import sys
import unittest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(KOK)

from detector.ml import MODEL_PATH, MLDetector, normalize_text
from detector.models import Message, RiskReport
from detector.rules import RuleDetector

DOLANDIRICI = [
    "PTT: Gönderiniz bekliyor, hemen ödeme yapın ptt-odeme.net",
    "HGS borcunuz var! Son gün yarın, hemen ödeyin: hgs-borc.xyz",
    "Tebrikler ödül kazandınız! Almak için tıklayın bit.ly/abc123",
    "Hesabınız bloke edildi. Şifrenizi doğrulayın: ziraat-giris.top",
    "Garanti kartınız bloke edildi. Hemen giriş yapın garanti-onay.live",
]
NORMAL = [
    "Yarın saat 5'te toplantı var, odayı ayarladım.",
    "Akşam yemeğe geliyor musun?",
    "Doğrulama kodunuz: 482913. Kimseyle paylaşmayın.",
    "Elektrik faturanız 412,35 TL. Son ödeme 22.12.2026",
    "Hattınıza 10 GB hediye internet tanımlanmıştır.",
    "Randevunuz 17 Aralık saat 10:15'tedir.",
]

REKLAM = ("Yeni Yılda Sepet Sepet Mutluluk ROSSMANN'da! 3 Ocak 2027'ye kadar yılbaşı sepetinizi "
          "özel fiyatlarla doldurun. kampanya.rossmann.com.tr/YILBASI RSMN RET yaz 4946'ya gönder.")


def skor(dedektor, metin):
    return dedektor.analyze(Message(metin)).score


class KuralTestleri(unittest.TestCase):
    def setUp(self):
        self.dedektor = RuleDetector()

    def test_dolandirici_mesajlar_yuksek(self):
        for metin in DOLANDIRICI:
            self.assertGreaterEqual(skor(self.dedektor, metin), 55, metin)

    def test_normal_mesajlar_dusuk(self):
        for metin in NORMAL:
            self.assertLess(skor(self.dedektor, metin), 25, metin)

    def test_ciplak_alan_adi_taklidi_yakalaniyor(self):
        # message.links "ptt-odeme.net" gibi çıplak linkleri de bulmalı ve taklit olduğunu anlamalı
        r = self.dedektor.analyze(Message("ptt-odeme.net"))
        self.assertTrue(any("taklit" in g for g in r.reasons), r.reasons)

    def test_resmi_adres_taklit_sayilmiyor(self):
        r = self.dedektor.analyze(Message("Detaylar için turkiye.gov.tr adresine bakın"))
        self.assertFalse(any("taklit" in g for g in r.reasons), r.reasons)

    def test_sahte_magaza_adresi_yakalaniyor(self):
        self.assertEqual(self.dedektor.analyze(Message("İndirim: rossmann-hediye.xyz")).en_az, 70)
        self.assertEqual(self.dedektor.analyze(Message(REKLAM)).en_az, 0)

    def test_bahis_mesaji_yakalaniyor(self):
        self.assertEqual(self.dedektor.analyze(Message("Canlı casino, freespin hediye")).en_az, 70)

    def test_resmi_link_sahte_linki_kurtarmiyor(self):
        iki_link = self.dedektor.analyze(Message(REKLAM + " Hediyeniz: rossmann-hediye.xyz"))
        self.assertEqual(iki_link.en_az, 70)
        self.assertGreaterEqual(iki_link.score, 55)

    def test_dogrulama_kodu_mesaji_supheli_degil(self):
        self.assertEqual(skor(self.dedektor, "Doğrulama kodunuz 391827. Kimseyle paylaşmayın."), 0)

    def test_skor_0_ile_100_arasi_ve_gerekce_turkce(self):
        for metin in DOLANDIRICI + NORMAL + ["", "a" * 2000, "😀" * 50]:
            r = self.dedektor.analyze(Message(metin))
            self.assertIsInstance(r, RiskReport)
            self.assertTrue(0 <= r.score <= 100, metin)
            self.assertTrue(r.reasons)
            for g in r.reasons:
                self.assertNotIn("Urgency", g)  # gerekçeler Türkçe olmalı


class OnIslemeTestleri(unittest.TestCase):
    def test_link_ve_sayi_degisiyor(self):
        self.assertEqual(normalize_text("Ödeme: ptt-odeme.net 250 TL"), "ödeme: urltoken numtoken tl")

    def test_kisaltilmis_link_ayri_kelime(self):
        self.assertIn("kisaltilmislink", normalize_text("tıkla bit.ly/abc"))

    def test_turkce_buyuk_harf(self):
        self.assertEqual(normalize_text("İADE IŞIK"), "iade ışık")


@unittest.skipUnless(MODEL_PATH.exists(), "data/model.pkl yok (python detector/train_model.py)")
class MLTestleri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dedektor = MLDetector()

    def setUp(self):
        if self.dedektor.model is None:
            self.skipTest("model yüklenemedi: " + str(self.dedektor.hata))

    def test_dolandirici_normalden_yuksek(self):
        self.assertGreater(skor(self.dedektor, DOLANDIRICI[0]), skor(self.dedektor, NORMAL[1]))

    def test_gercek_normal_mesajlar_yanlis_alarm_vermiyor(self):
        # banka / fatura / operatör bildirimleri ORTA (40) ve üstüne çıkmamalı
        for metin in ["Hesabınızdan 1.250,00 TL çekildi. Bakiye 3.400 TL",
                      "Elektrik faturanız 412,35 TL. Son ödeme 22.12.2026",
                      "Fatura son ödeme tarihiniz 20 Aralık'tır."]:
            self.assertLess(skor(self.dedektor, metin), 40, metin)

    def test_own_sms_normal_mesajlari_yanlis_alarm_vermiyor(self):
        dosya = os.path.join(KOK, "data", "own_sms.csv")

        with open(dosya, "r", encoding="utf-8-sig", newline="") as f:
            mesajlar = csv.DictReader(f)

            normal_mesajlar = [
                row["text"]
                for row in mesajlar
                if row["label"].strip().lower() == "legitimate"
            ]

        self.assertGreater(len(normal_mesajlar), 0, "Normal mesaj bulunamadı.")

        for metin in normal_mesajlar:
            self.assertLess(skor(self.dedektor, metin), 40, metin)

    def test_gercek_reklam_dolandirici_cikmiyor(self):
        r = self.dedektor.analyze(Message(REKLAM))
        self.assertLess(r.score, 40)
        self.assertTrue(r.reklam)

    def test_skor_araligi(self):
        for metin in DOLANDIRICI + NORMAL + ["a" * 2000]:
            self.assertTrue(0 <= skor(self.dedektor, metin) <= 100)


class MLModelYokTesti(unittest.TestCase):
    def test_model_yoksa_hata_firlatir_0_donmez(self):
        # sunucu hata alınca ML'i atlıyor; 0 dönseydi "mesaj temiz" sanıp skoru düşürürdü
        dedektor = MLDetector()
        dedektor.model = None
        dedektor.hata = "test"
        with self.assertRaises(RuntimeError):
            dedektor.analyze(Message("hemen tıklayın"))


if __name__ == "__main__":
    unittest.main()