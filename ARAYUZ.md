# Dedektör arayüzü (Batuhan ve Şule için)

Sunucu sizin kodunuzu şu üç dosyadan şu sınıf adlarıyla yüklüyor:

| Dosya | Sınıf | `name` |
|---|---|---|
| `detector/usom.py` | `UsomDetector` | `"usom"` |
| `detector/ml.py` | `MLDetector` | `"ml"` |
| `detector/rules.py` | `RuleDetector` | `"rules"` |

Şu anki dosyalar geçici, kendi kodunuzla değiştirin. Sınıfın şöyle olması yeterli:

```python
from detector.base import Detector
from detector.models import RiskReport

class MLDetector(Detector):
    name = "ml"

    def __init__(self):
        # model.pkl yükleme vs. burada (parametre almamalı)
        pass

    def analyze(self, message):
        # message.text  -> SMS metni (str)
        # message.lower_text -> Türkçe harflere uygun küçük harfli hali (İ->i, I->ı)
        # message.links -> mesajdaki linkler (list)
        skor = 0          # 0 ile 100 arası sayı
        gerekceler = []   # kullanıcıya gösterilecek kısa Türkçe cümleler
        return RiskReport(self.name, skor, gerekceler)
```

Kurallar:
- `__init__` parametre almamalı (sunucu `MLDetector()` diye çağırıyor).
- `analyze` her mesaj için **RiskReport** döndürmeli, skor 0-100.
- `analyze` 5 saniyeden kısa sürmeli. Model yükleme gibi yavaş işleri `__init__`'te bir kere yapın.
- Aynı anda birden fazla client'tan çağrılabilir (her client ayrı thread). Ortak bir şeyi değiştiriyorsanız `threading.Lock` kullanın. USOM listesi için `usom_lock` zaten var.
- USOM: link listedeyse skor **100** dönün, sunucu toplam skoru direkt 100 yapıyor.

Kurala uymazsa ne olur: sunucu çökmez. Hata veren, yavaş kalan ya da yanlış şey döndüren dedektör o mesaj için atlanır ve client'ta "uyarı" olarak görünür. Dosyada syntax hatası varsa sunucu açılırken "yüklenemedi" yazar, diğer dedektörlerle devam eder.

Skor formülü (`server/server.py` içinde `AGIRLIK`): link USOM listesindeyse 100, değilse `0.7*ml + 0.3*rules`.
