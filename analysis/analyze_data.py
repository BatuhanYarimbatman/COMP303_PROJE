# Veri analizi (Ders 11-12: pandas + matplotlib) | Şule
# Çalıştırma (hangi klasörden olursa olsun):  python analysis/analyze_data.py
# Grafikler analysis/figures/ klasörüne PNG olarak kaydedilir (rapora ve slayta koyulacak).
# Jupyter notebook (analysis.ipynb) istenirse: pip install jupytext, sonra
#     jupytext --to ipynb analysis/analyze_data.py
# '# %%' ile başlayan her satır notebook'ta ayrı bir hücre olur.

# %% Hazırlık
import os
import re
import sys
from collections import Counter

import matplotlib
matplotlib.use("Agg")  # pencere açmadan dosyaya çiz
import matplotlib.pyplot as plt
import pandas as pd

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from detector.ml import load_dataset, normalize_text  # noqa: E402
from detector.models import Message  # noqa: E402
from detector.rules import RuleDetector  # noqa: E402

GRAFIK = os.path.join(KOK, "analysis", "figures")
os.makedirs(GRAFIK, exist_ok=True)
SPAM_RENK, NORMAL_RENK, REKLAM_RENK = "#c0392b", "#27ae60", "#e67e22"
SINIFLAR = (("normal", NORMAL_RENK), ("reklam", REKLAM_RENK), ("dolandırıcı", SPAM_RENK))


def kaydet(ad):
    plt.tight_layout()
    plt.savefig(os.path.join(GRAFIK, ad), dpi=150)
    plt.close()
    print("kaydedildi:", ad)


metinler, etiketler = load_dataset()
df = pd.DataFrame({"mesaj": metinler, "spam": etiketler})
df["sinif"] = df["spam"].map({0: "normal", 1: "dolandırıcı", 2: "reklam"})
df["uzunluk"] = df["mesaj"].str.len()
df["kelime_sayisi"] = df["mesaj"].str.split().str.len()
df["link_sayisi"] = df["mesaj"].apply(lambda m: len(Message(m).links))
print(df.groupby("sinif")[["uzunluk", "kelime_sayisi", "link_sayisi"]].mean().round(1))

# %% 1) Sınıf dağılımı
sayilar = df["sinif"].value_counts().reindex([ad for ad, _ in SINIFLAR])
sayilar.plot.bar(color=[renk for _, renk in SINIFLAR], rot=0, figsize=(5, 4))
plt.title("Mesaj sayısı (normal / reklam / dolandırıcı)")
plt.ylabel("Mesaj sayısı")
kaydet("1_sinif_dagilimi.png")

# %% 2) Mesaj uzunluğu
fig, eksen = plt.subplots(1, 2, figsize=(10, 4))
for sinif, renk in SINIFLAR:
    eksen[0].hist(df[df.sinif == sinif]["uzunluk"], bins=30, alpha=0.6, label=sinif, color=renk)
eksen[0].set_title("Mesaj uzunluğu dağılımı")
eksen[0].set_xlabel("Karakter sayısı")
eksen[0].set_ylabel("Mesaj sayısı")
eksen[0].legend()
df.groupby("sinif")["uzunluk"].mean().reindex([ad for ad, _ in SINIFLAR]).plot.bar(
    ax=eksen[1], color=[renk for _, renk in SINIFLAR], rot=0)
eksen[1].set_title("Ortalama mesaj uzunluğu")
eksen[1].set_ylabel("Karakter")
kaydet("2_mesaj_uzunlugu.png")

# %% 3) Dolandırıcı mesajlarda en sık geçen 20 kelime
DURAK = {"urltoken", "numtoken", "kisaltilmislink", "ve", "bir", "bu", "için", "ile", "da", "de",
         "mi", "ne", "çok", "daha", "ya", "en", "ama", "gibi", "icin", "veya", "tl"}


def kelime_say(mesajlar):
    sayac = Counter()
    for m in mesajlar:
        sayac.update(k for k in re.findall(r"\w{3,}", normalize_text(m)) if k not in DURAK)
    return sayac


spam_say = kelime_say(df[df.spam == 1]["mesaj"])
normal_say = kelime_say(df[df.spam == 0]["mesaj"])
en_sik = pd.Series(dict(spam_say.most_common(20)))
en_sik.iloc[::-1].plot.barh(figsize=(7, 6), color=SPAM_RENK)
plt.title("Dolandırıcı mesajlarda en sık geçen 20 kelime")
plt.xlabel("Kaç kez geçti")
kaydet("3_spam_kelimeleri.png")

# %% 3b) Spam'e özgü kelimeler: spam'de geçme sayısı / normalde geçme sayısı
tablo = pd.DataFrame({"spam": spam_say, "normal": normal_say}).fillna(0)
tablo = tablo[tablo["spam"] >= 8]
tablo["oran"] = (tablo["spam"] + 1) / (tablo["normal"] + 1)
tablo.sort_values("oran", ascending=False).head(15)["oran"].iloc[::-1].plot.barh(
    figsize=(7, 5), color="#e67e22")
plt.title("Dolandırıcı mesajlara en özgü kelimeler (dolandırıcı / normal oranı)")
plt.xlabel("Oran (büyük = dolandırıcıya daha özgü)")
kaydet("3b_spam_ozgu_kelimeler.png")

# %% 4) Dolandırıcı SMS'lerdeki link uzantıları (own_sms + veri setindekiler)
uzantilar = Counter()
for m in df[df.spam == 1]["mesaj"]:
    for link in Message(m).links:
        uzantilar["IP adresi" if link.ip_mi else "." + link.uzanti] += 1
if uzantilar:
    pd.Series(uzantilar).sort_values(ascending=False).head(10).plot.bar(
        color="#e67e22", rot=45, figsize=(7, 4))
    plt.title("Dolandırıcı SMS'lerdeki link uzantıları")
    plt.ylabel("Link sayısı")
    kaydet("4_sms_link_uzantilari.png")

# %% 5) USOM listesi: uzantı dağılımı ve alan adlarında en sık geçen kelimeler
# (data/usom_cache.txt yoksa bu bölüm atlanır; önce sunucuyu bir kere çalıştırıp liste inmeli)
usom_yolu = os.path.join(KOK, "data", "usom_cache.txt")
if os.path.exists(usom_yolu):
    with open(usom_yolu, encoding="utf-8") as dosya:
        adresler = [s.strip().lower() for s in dosya if s.strip() and not s.startswith("#")]
    print("USOM kayıt sayısı:", len(adresler))
    alan_adlari = [a.split("/")[0].split(":")[0] for a in adresler]
    uzanti_say = Counter("IP adresi" if a.replace(".", "").isdigit() else "." + a.rsplit(".", 1)[-1]
                         for a in alan_adlari)
    pd.Series(uzanti_say).sort_values(ascending=False).head(10).plot.bar(
        color="#8e44ad", rot=45, figsize=(7, 4))
    plt.title("USOM zararlı bağlantı listesinde en sık uzantılar (" + str(len(adresler)) + " kayıt)")
    plt.ylabel("Kayıt sayısı")
    kaydet("5_usom_uzantilar.png")

    parca_say = Counter()
    for a in alan_adlari:
        if not a.replace(".", "").isdigit():
            etiketler_ = a.rsplit(".", 1)[0]  # uzantıyı at
            parca_say.update(p for p in re.split(r"[.\-_]", etiketler_) if len(p) >= 3)
    pd.Series(dict(parca_say.most_common(20))).iloc[::-1].plot.barh(figsize=(7, 6), color="#8e44ad")
    plt.title("Sahte alan adlarında en sık geçen kelimeler (USOM)")
    plt.xlabel("Kaç alan adında geçti")
    kaydet("6_sahte_alan_adi_kelimeleri.png")

    # En sık görülen tam sahte domainler
    domain_say = Counter()

    for a in alan_adlari:
        if not a.replace(".", "").isdigit():
            domain_say[a] += 1

    pd.Series(dict(domain_say.most_common(20))).iloc[::-1].plot.barh(
        figsize=(9, 7), color="#3498db"
    )
    plt.title("USOM listesinde en sık görülen sahte domainler")
    plt.xlabel("Kayıt sayısı")
    kaydet("6b_en_sik_sahte_domainler.png")
else:
    print("data/usom_cache.txt yok: USOM grafikleri atlandı")

# %% 7) Kural dedektörünün skorları sınıfları ne kadar ayırıyor?
kural = RuleDetector()
df["kural_skoru"] = df["mesaj"].apply(lambda m: kural.analyze(Message(m)).score)
for sinif, renk in SINIFLAR:
    plt.hist(df[df.sinif == sinif]["kural_skoru"], bins=20, alpha=0.6, label=sinif, color=renk)
plt.title("Kural dedektörü skorları (0-100)")
plt.xlabel("Kural skoru")
plt.ylabel("Mesaj sayısı")
plt.legend()
kaydet("7_kural_skoru_dagilimi.png")
print(df.groupby("sinif")["kural_skoru"].describe().round(1))