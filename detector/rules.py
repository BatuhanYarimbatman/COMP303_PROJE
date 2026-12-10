# GECICI - Sule kurallari genisletecek
from detector.base import Detector
from detector.models import RiskReport


class RuleDetector(Detector):
    name = "rules"

    def analyze(self, message):
        text = message.lower_text
        skor = 0
        reasons = []
        if len(message.links) > 0:
            skor = skor + 40
            reasons.append("Mesajda link var")
        if "kargo" in text or "iade" in text or "borcunuz" in text:
            skor = skor + 30
            reasons.append("Kargo/iade/borc gibi tuzak kelime")
        if "acil" in text or "son gün" in text or "hemen" in text:
            skor = skor + 30
            reasons.append("Acele ettiriyor")
        if skor > 100:
            skor = 100
        return RiskReport(self.name, skor, reasons)
