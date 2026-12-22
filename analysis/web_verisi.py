# istatistik sayfasindaki grafiklerin verisi: python analysis/web_verisi.py
# her acilista hesaplamak yavas oldugu icin sonuclari web/analiz.json'a yaziyoruz - Veysel
import json
import os
import re
import sys
from collections import Counter
from datetime import date

import pandas as pd

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(KOK)
from detector.ml import load_dataset, normalize_text
from scraper import usom_fetcher

metinler, etiketler = load_dataset()
df = pd.DataFrame({"mesaj": metinler, "spam": etiketler})
df["uzunluk"] = df["mesaj"].str.len()
uzunluk = df.groupby("spam")["uzunluk"].mean().round().astype(int)

# 25 karakterlik dilimlerde kac mesaj var, 200'den uzunlar son dilimde
df["dilim"] = (df["uzunluk"] // 25).clip(upper=8)
dilimler = df.groupby(["spam", "dilim"]).size().unstack(fill_value=0).reindex(columns=range(9), fill_value=0)


def kelimeler(mesajlar):
    # kelime kac mesajda geciyor (ayni mesajda iki kere gecerse bir sayiyoruz)
    sayac = Counter()
    for m in mesajlar:
        sayac.update(set(re.findall(r"[^\W\d_]{4,}", normalize_text(m))))
    return sayac


spam, normal = kelimeler(df[df.spam == 1]["mesaj"]), kelimeler(df[df.spam == 0]["mesaj"])
tablo = pd.DataFrame({"spam": spam, "normal": normal}).fillna(0).astype(int)
tablo = tablo.drop(["urltoken", "numtoken", "kisaltilmislink", "icin", "için", "bilgi"], errors="ignore")
tablo["fark"] = tablo["spam"] - tablo["normal"]
tablo = tablo.sort_values("fark", ascending=False).head(10)

# normalize_text turkce harfleri attigi icin sayfada duzgun yazilsin
YAZILIS = {"ozel": "özel", "firsati": "fırsatı", "gonderin": "gönderin", "yazip": "yazıp", "kazanin": "kazanın",
           "gecerli": "geçerli", "tiklayin": "tıklayın", "kacirmayin": "kaçırmayın", "alisveris": "alışveriş",
           "musterimiz": "müşterimiz", "ucretsiz": "ücretsiz", "firsat": "fırsat", "sayin": "sayın"}

adresler, tarih = usom_fetcher.load_cache()
domainler = [a.split("/")[0] for a in adresler]
isimler = [d for d in domainler if not d.replace(".", "").isdigit()]
uzantilar = Counter("." + d.rsplit(".", 1)[-1] for d in isimler)
TUZAK = ["sahibinden", "iade", "aidat", "basvuru", "giris", "devlet", "destek", "kargo", "odeme", "ptt", "hgs", "banka"]
tuzaklar = {k: sum(k in d for d in isimler) for k in TUZAK}

with open(os.path.join(KOK, "data", "metrics.json"), encoding="utf-8") as f:
    olcum = json.load(f)

veri = {
    "sms": {"normal": int((df.spam == 0).sum()), "spam": int((df.spam == 1).sum()),
            "reklam": int((df.spam == 2).sum()),
            "uzunluk_normal": int(uzunluk[0]), "uzunluk_spam": int(uzunluk[1]),
            "dilim_normal": dilimler.loc[0].tolist(), "dilim_spam": dilimler.loc[1].tolist()},
    "kelimeler": [[YAZILIS.get(k, k), int(s.spam), int(s.normal)] for k, s in tablo.iterrows()],
    "usom": {"toplam": len(adresler), "tarih": tarih or date.today().isoformat(),
             "uzantilar": uzantilar.most_common(8),
             "tuzaklar": sorted(tuzaklar.items(), key=lambda t: -t[1])[:8]},
    "ml": {"dogruluk": olcum["test_accuracy"], "matris": olcum["confusion_matrix"]},
}
with open(os.path.join(KOK, "web", "analiz.json"), "w", encoding="utf-8") as f:
    json.dump(veri, f, ensure_ascii=False, indent=1)
print(json.dumps(veri, ensure_ascii=False))
