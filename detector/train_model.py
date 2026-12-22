# Modeli eğitir, ölçer ve data/model.pkl olarak kaydeder | Şule
# Çalıştırma (hangi klasörden olursa olsun):  python detector/train_model.py
# Lab'da scikit-learn sürümü farklıysa model yüklenmez; bu komut birkaç saniyede yeniden eğitir.

import json
import os
import pickle
import sys

# "python detector/train_model.py" şeklinde çalıştırılınca proje klasörü import yoluna girsin
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import sklearn
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.model_selection import StratifiedKFold, train_test_split

from detector.ml import DATA_DIR, MODEL_PATH, ROOT, build_pipeline, load_dataset

# karşılaştırılan 3 ayar
AYARLAR = [
    {"analyzer": "word", "ngram_range": (1, 2), "alpha": 0.5},
    {"analyzer": "word", "ngram_range": (1, 2), "alpha": 0.1},
    {"analyzer": "char_wb", "ngram_range": (2, 5), "alpha": 0.5},
]


def egit(ayar, metinler, etiketler, agirliklar):
    model = build_pipeline(**ayar)
    # sample_weight: own_sms.csv'deki mesajlar daha ağır sayılır (detector/ml.py -> OWN_WEIGHT)
    model.fit(metinler, etiketler, classifier__sample_weight=np.array(agirliklar))
    return model


def capraz_dogrulama(ayar, X, y, w):
    # 5 katlı çapraz doğrulama; ağırlıklar yalnızca eğitim parçasında kullanılır
    skorlar = []
    for egitim, dogrulama in StratifiedKFold(5, shuffle=True, random_state=42).split(X, y):
        model = egit(ayar, [X[i] for i in egitim], [y[i] for i in egitim], [w[i] for i in egitim])
        tahmin = model.predict([X[i] for i in dogrulama])
        # 3 sinif var (normal, dolandirici, reklam) ama bizim icin onemli olan dolandiriciyi bulmak
        skorlar.append(f1_score([y[i] == 1 for i in dogrulama], tahmin == 1))
    return float(np.mean(skorlar))


def confusion_grafigi(cm, dogruluk):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib yok, confusion matrix grafiği çizilmedi")
        return
    klasor = ROOT / "analysis" / "figures"
    klasor.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1], ["normal", "spam"])
    ax.set_yticks([0, 1], ["normal", "spam"])
    ax.set_xlabel("Tahmin")
    ax.set_ylabel("Gerçek")
    ax.set_title("Karışıklık matrisi (doğruluk %" + str(round(dogruluk * 100, 1)) + ")")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(cm[i][j]), ha="center", va="center", fontsize=14,
                    color="white" if cm[i][j] > cm.max() / 2 else "black")
    fig.tight_layout()
    fig.savefig(klasor / "confusion_matrix.png", dpi=150)
    plt.close(fig)


def main():
    X, y, w = load_dataset(with_weights=True)
    print("Veri:", len(X), "mesaj (dolandırıcı:", y.count(1), "reklam:", y.count(2),
          "normal:", y.count(0), ")")

    # 1) %20'yi ayır, ayarları sadece kalan %80 üzerinde karşılaştır
    idx = np.arange(len(X))
    egitim_idx, test_idx = train_test_split(idx, test_size=0.2, stratify=y, random_state=42)
    Xe = [X[i] for i in egitim_idx]
    ye = [y[i] for i in egitim_idx]
    we = [w[i] for i in egitim_idx]

    en_iyi, en_iyi_f1 = None, -1
    for ayar in AYARLAR:
        f1 = capraz_dogrulama(ayar, Xe, ye, we)
        print("  çapraz doğrulama F1 =", round(f1, 4), "|", ayar)
        if f1 > en_iyi_f1:
            en_iyi, en_iyi_f1 = ayar, f1
    print("Seçilen ayar:", en_iyi)

    # 2) seçilen ayarı hiç görmediği test mesajlarında ölç
    model = egit(en_iyi, Xe, ye, we)
    # reklam da normal de "dolandırıcı değil" sayılıyor, tablo 2x2 kalıyor
    yt = [int(y[i] == 1) for i in test_idx]
    tahmin = (model.predict([X[i] for i in test_idx]) == 1).astype(int)
    cm = confusion_matrix(yt, tahmin)
    dogruluk = accuracy_score(yt, tahmin)
    metrikler = {
        "n_total": len(X), "n_spam": y.count(1), "n_reklam": y.count(2), "best_config": en_iyi,
        "cv_f1": en_iyi_f1, "test_accuracy": dogruluk,
        "precision": precision_score(yt, tahmin), "recall": recall_score(yt, tahmin),
        "f1": f1_score(yt, tahmin), "confusion_matrix": cm.tolist(),
        "sklearn_version": sklearn.__version__,
    }
    print("Test doğruluğu:", round(dogruluk, 3), "| precision:", round(metrikler["precision"], 3),
          "| recall:", round(metrikler["recall"], 3), "| F1:", round(metrikler["f1"], 3))
    print("Karışıklık matrisi [[doğru normal, yanlış alarm], [kaçan spam, yakalanan spam]]:")
    print(cm)
    DATA_DIR.mkdir(exist_ok=True)
    with open(DATA_DIR / "metrics.json", "w", encoding="utf-8") as dosya:
        json.dump(metrikler, dosya, indent=4, ensure_ascii=False)
    confusion_grafigi(cm, dogruluk)

    # 3) kaydedilen son model tüm veriyle eğitilir (daha çok veri = daha iyi model)
    son_model = egit(en_iyi, X, y, w)
    with open(MODEL_PATH, "wb") as dosya:
        pickle.dump(son_model, dosya)
    print("Model kaydedildi:", MODEL_PATH, "(scikit-learn", sklearn.__version__ + ")")


if __name__ == "__main__":
    main()