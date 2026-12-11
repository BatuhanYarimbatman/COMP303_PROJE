# GECICI - Sule'nin modeli (TF-IDF + Naive Bayes) gelince bu silinecek
# simdilik spam kelimelerini sayip bir puan uyduruyor
from detector.base import Detector
from detector.models import RiskReport

spam_kelimeler = ["kazandınız", "tebrikler", "hediye", "ödül", "kampanya", "tıklayın", "ücretsiz", "bonus"]


class MLDetector(Detector):
    name = "ml"

    def analyze(self, message):
        text = message.lower_text
        sayi = 0
        for k in spam_kelimeler:
            if k in text:
                sayi = sayi + 1
        skor = sayi * 30
        if skor > 100:
            skor = 100
        reasons = []
        if skor > 0:
            reasons.append("ML (gecici): " + str(sayi) + " spam kelimesi")
        return RiskReport(self.name, skor, reasons)
