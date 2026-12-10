# ortak siniflar, herkes bunlari kullaniyor
import re


def kucuk_harf(yazi):
    # python'un lower()'i turkce I ve İ'yi yanlis ceviriyor ("İADE" -> "i̇ade"), once onlari elle degistiriyoruz
    return yazi.replace("I", "ı").replace("İ", "i").lower()


class Message:
    def __init__(self, text):
        self.text = text
        self.lower_text = kucuk_harf(text)  # dedektorler kelime ararken bunu kullansin
        # mesajin icindeki linkleri buluyoruz (http ile ya da www ile baslayanlar)
        self.links = re.findall(r"(?:https?://|www\.)\S+", text)

    def __str__(self):
        return "Message(" + self.text[:30] + "...)"


class RiskReport:
    def __init__(self, detector_name, score, reasons=None):
        self.detector_name = detector_name
        self.score = score  # 0-100 arasi
        if reasons is None:
            reasons = []
        self.reasons = reasons

    def to_dict(self):
        # json'a cevirmek icin dict lazim
        return {"detector": self.detector_name, "score": self.score, "reasons": self.reasons}

    def __str__(self):
        return self.detector_name + ": " + str(self.score)
