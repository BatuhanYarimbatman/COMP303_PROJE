# GECICI - Batuhan gercek USOM listesini ve updater thread'i buraya yazacak
# simdilik elle yazdigim birkac link var
import threading

from detector.base import Detector
from detector.models import RiskReport

usom_linkleri = set(["kargo-takip-tr.com", "ptt-odeme.net", "edevlet-iade.org"])
usom_lock = threading.Lock()  # updater thread listeyi degistirirken okuma yapmayalim diye


class UsomDetector(Detector):
    name = "usom"

    def analyze(self, message):
        bulunanlar = []
        with usom_lock:
            for link in message.links:
                # basini sonunu temizle, sadece domaini al
                domain = link.replace("https://", "").replace("http://", "").replace("www.", "")
                domain = domain.split("/")[0].lower()
                if domain in usom_linkleri:
                    bulunanlar.append(domain)
        if len(bulunanlar) > 0:
            return RiskReport(self.name, 100, ["USOM listesinde var: " + ", ".join(bulunanlar)])
        return RiskReport(self.name, 0, [])
