# Makine öğrenmesi dedektörü: TF-IDF + Naive Bayes | Şule
# Mesajı "spam mı normal mi" diye sınıflandırır, spam olasılığını 0-100 skor yapar.
# Model data/model.pkl dosyasından yüklenir. Eğitmek için: python detector/train_model.py

import pickle
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from detector.base import Detector
from detector.models import LINK_DESENI, UZANTILAR, Link, RiskReport, kucuk_harf

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODEL_PATH = DATA_DIR / "model.pkl"
TRAIN_CSV = DATA_DIR / "turkish_sms.csv"   # TurkishSMS veri seti (850 mesaj)
EXTRA_CSV = DATA_DIR / "own_sms.csv"       # bizim topladığımız / yazdığımız mesajlar

# own_sms.csv'deki mesajlar eğitimde bu kadar kez sayılır. TurkishSMS'in normal mesajları
# çoğunlukla arkadaş sohbeti; banka, fatura, operatör gibi gerçek normal mesajlar azdı ve model
# bunlara "spam" diyordu. Kendi mesajlarımızı daha ağır saymak bu yanlış alarmları azaltıyor.
OWN_WEIGHT = 3

SPAM_ETIKETLERI = {"spam", "1", "1.0", "true", "dolandirici", "dolandırıcı", "smishing"}
REKLAM_ETIKETLERI = {"reklam", "2"}
NORMAL_ETIKETLERI = {"ham", "normal", "0", "0.0", "false", "legit", "legitimate", "mesaj"}


def _link_degistir(eslesme):
    # Linklerin kendisini değil "link var" bilgisini öğretiyoruz: model belirli bir sahte
    # alan adını ezberlemesin. Kısaltılmış link (bit.ly...) ayrı bir kelime olur.
    bulunan = eslesme.group(0)
    link = Link(bulunan.rstrip(".,;:!?)]}'\""))
    ciplak = not kucuk_harf(bulunan).startswith(("http://", "https://", "www."))
    if ciplak and not link.ip_mi and link.uzanti not in UZANTILAR:
        return bulunan  # "a.m." gibi şeyler link değil (models.linkleri_bul ile aynı kural)
    return " kisaltilmislink " if link.kisaltilmis else " urltoken "


def normalize_text(text):
    # Eğitimde de tahminde de aynı fonksiyon çalışır (pickle'a girdiği için modül seviyesinde durmalı)
    yazi = kucuk_harf(str(text))
    yazi = LINK_DESENI.sub(_link_degistir, yazi)
    yazi = re.sub(r"\d+", " numtoken ", yazi)  # tutar, tarih, kod değişse de kalıp aynı kalsın
    return re.sub(r"\s+", " ", yazi).strip()


def build_pipeline(analyzer="word", ngram_range=(1, 2), alpha=0.5):
    return Pipeline([
        ("tfidf", TfidfVectorizer(preprocessor=normalize_text, analyzer=analyzer,
                                  ngram_range=ngram_range, sublinear_tf=True)),
        ("classifier", MultinomialNB(alpha=alpha)),
    ])


def load_dataset(with_weights=False):
    """CSV'lerden (mesajlar, etiketler) döndürür; etiket 0 = normal, 1 = dolandırıcı, 2 = reklam.
    with_weights=True ise üçüncü olarak ağırlık listesi de döner (own_sms.csv -> OWN_WEIGHT)."""
    kayitlar = {}  # mesaj -> (etiket, ağırlık); aynı mesaj iki kez gelirse sonuncusu geçerli
    for yol, agirlik in ((TRAIN_CSV, 1), (EXTRA_CSV, OWN_WEIGHT)):
        if not yol.exists():
            continue
        df = pd.read_csv(yol, encoding="utf-8-sig")
        if "text" not in df.columns or "label" not in df.columns:
            raise ValueError(yol.name + " dosyasında 'text' ve 'label' sütunları olmalı")
        for _, satir in df.dropna(subset=["text", "label"]).iterrows():
            metin = str(satir["text"]).strip()
            etiket = str(satir["label"]).strip().lower()
            if not metin:
                continue
            if etiket in SPAM_ETIKETLERI:
                kayitlar[metin] = (1, agirlik)
            elif etiket in NORMAL_ETIKETLERI:
                kayitlar[metin] = (0, agirlik)
            elif etiket in REKLAM_ETIKETLERI:
                kayitlar[metin] = (2, agirlik)
    if not kayitlar:
        raise ValueError("Eğitim verisi bulunamadı (data/turkish_sms.csv)")
    metinler = list(kayitlar)
    etiketler = [kayitlar[m][0] for m in metinler]
    if with_weights:
        return metinler, etiketler, [kayitlar[m][1] for m in metinler]
    return metinler, etiketler


class MLDetector(Detector):
    name = "ml"

    def __init__(self):
        self.model = None
        self.hata = None
        self.model_yukle()  # yavaş iş burada, sunucu açılırken bir kere (ARAYUZ.md)

    def model_yukle(self):
        try:
            with warnings.catch_warnings():
                # scikit-learn sürümü farklıysa model sessizce yanlış skor verebilir.
                # Uyarıyı hataya çeviriyoruz: model yüklenmez, sunucu ML'i atlayıp kurallara bakar.
                try:
                    from sklearn.exceptions import InconsistentVersionWarning
                    warnings.simplefilter("error", InconsistentVersionWarning)
                except ImportError:
                    pass  # eski scikit-learn'de bu uyarı sınıfı yok
                with open(MODEL_PATH, "rb") as dosya:
                    self.model = pickle.load(dosya)
        except FileNotFoundError:
            self.hata = "model dosyası yok (python detector/train_model.py çalıştırın)"
        except Exception as e:
            self.hata = ("model yüklenemedi, scikit-learn sürümü farklı olabilir; "
                         "python detector/train_model.py ile yeniden eğitin (" + str(e)[:80] + ")")

    def one_cikan_ifadeler(self, metin, adet=3):
        # skoru en çok spam'e doğru çeken kelimeler (gerekçe olarak gösteriyoruz)
        try:
            tfidf = self.model.named_steps["tfidf"]
            nb = self.model.named_steps["classifier"]
            spam = list(nb.classes_).index(1)
            digerleri = np.delete(nb.feature_log_prob_, spam, axis=0).max(axis=0)  # normal ve reklam
            fark = nb.feature_log_prob_[spam] - digerleri
            satir = tfidf.transform([metin]).tocoo()
            adlar = tfidf.get_feature_names_out()
            puanli = sorted(((v * fark[c], adlar[c]) for v, c in zip(satir.data, satir.col)),
                            reverse=True)
            guzel = {"urltoken": "[bağlantı]", "kisaltilmislink": "[kısaltılmış bağlantı]",
                     "numtoken": "[sayı]"}
            return [guzel.get(ad, ad) for puan, ad in puanli if puan > 0][:adet]
        except Exception:
            return []

    def analyze(self, message):
        if self.model is None:
            # 0 dönmek yerine hata fırlatıyoruz: sunucu ML'i atlayıp kalan dedektörlerle devam eder.
            # (0 dönseydi sunucu bunu "mesaj temiz" sanıp skoru aşağı çekerdi)
            raise RuntimeError("ML modeli kullanılamıyor: " + str(self.hata))
        metin = message.text
        if not metin.strip():
            return RiskReport(self.name, 0, ["Boş mesaj"])

        siniflar = list(self.model.classes_)
        olasiliklar = self.model.predict_proba([metin])[0]
        skor = round(float(olasiliklar[siniflar.index(1)]) * 100, 1)  # reklam olması skoru artırmaz
        gerekceler = [f"Makine öğrenmesi modeli dolandırıcılık olasılığını %{skor:.1f} buldu"]
        ifadeler = self.one_cikan_ifadeler(metin)
        if ifadeler and skor >= 30:
            gerekceler.append("Dolandırıcılığa işaret eden ifadeler: " + ", ".join(ifadeler))
        rapor = RiskReport(self.name, skor, gerekceler)
        rapor.reklam = 2 in siniflar and olasiliklar.argmax() == siniflar.index(2)
        return rapor