# 🦊 Red Foxes - Dolandırıcı SMS Dedektörü

COMP 303 Advanced Python Programming dönem projesi.
Ekip: Veysel Taşdemir, Batuhan Yarımbatman, Şule Hilal Özdemir.

Şüpheli SMS'i client'a yapıştırıyorsun. Mesaj socket üzerinden sunucuya gidiyor, sunucu üç yöntemle inceliyor ve 0-100 arası bir risk skoru ile gerekçelerini geri yolluyor:

1. **USOM:** Mesajdaki link, Siber Güvenlik Başkanlığı'nın zararlı bağlantılar listesinde mi?
2. **Makine öğrenmesi:** Türkçe SMS verisiyle eğitilmiş TF-IDF + Naive Bayes modeli.
3. **Kurallar:** Aciliyet kelimeleri, kısaltılmış linkler, şüpheli uzantılar (.xyz, .top) vb.

## Kurulum ve çalıştırma (3 adım)

Python 3.8 veya üstü gerekiyor. Komutları proje klasöründe çalıştır.

```bash
pip install -r requirements.txt     # 1) kütüphaneler (bir kere)
python server/server.py             # 2) sunucu
python client/client.py             # 3) client (ayrı terminalde, aynı anda birden fazla açılabilir)
```

Client'ta SMS'i yapıştır. `istatistik` son sorguları gösterir, `kaydet` bu oturumdaki sonuçları `sorgularim.csv`'ye yazar (Excel'de açılır), `q` çıkar.

- Windows'ta `python` yerine `py` yazman gerekebilir.
- İlk açılışta USOM listesi internetten iniyor (~500 bin kayıt, yaklaşık 2 dk). Sonra `data/usom_cache.txt`'e kaydediliyor ve sonraki açılışlar anında oluyor. Sunumdan önce sunucuyu bir kere açıp beklemek yeterli.
- Anaconda kullanıyorsan kütüphaneler zaten kurulu. Spyder'da: önce `server.py`'yi ▶️ ile çalıştır, sonra yeni konsol aç (Cmd/Ctrl + T) ve `client.py`'yi çalıştır.

## Sunum için

| Ne | Komut |
|---|---|
| Canlı izleme ekranı (projeksiyon) | `python client/canli_izle.py` |
| Telefondan SMS göndermek | [TELEFON.md](TELEFON.md) (sunucu 8080'de HTTP de dinliyor) |
| Toplu tarama (sıralı / threading / multiprocessing hız karşılaştırması) | `python batch/bulk_scan.py mesajlar.txt` |
| Grafikler (pandas + matplotlib) | `python analysis/analyze_data.py` |
| Sorgu geçmişi (SQLite) | `python server/gecmis_db.py` |
| Testler | `python -m unittest discover -s tests` |

Canlı izleme ekranı sunucu yeniden başlatılırsa kapanmıyor, kendiliğinden tekrar bağlanıyor.

Port doluysa: `python server/server.py 5051`, ardından `python client/client.py 127.0.0.1 5051` (canlı izleme de aynı şekilde). Başka bilgisayardan bağlanmak için: `python client/client.py <sunucunun IP'si>`. Ağ engelliyse her şey aynı bilgisayarda `127.0.0.1` ile çalışır.

## Risk skoru

- Link USOM listesindeyse skor doğrudan **100**.
- Değilse: **0.7 × ML + 0.3 × kurallar**. Bir dedektör hata verirse kalanların ağırlığı 1'e tamamlanır.
- 70 ve üstü **YÜKSEK** 🔴, 40-69 **ORTA** 🟡, 40 altı **DÜŞÜK** 🟢.

Client her sonucun altında hangi dedektörün kaç verdiğini de gösteriyor (`USOM 0 | ML 88 | Kural 45`).

Plandaki ilk formül `0.5 × USOM + 0.35 × ML + 0.15 × kural` idi. Ama USOM 0 ya da 100 döndüğü için, link listede yoksa skor en fazla 50 olabiliyordu, yani bariz bir dolandırıcı mesaj bile hiç YÜKSEK çıkamıyordu. Gerçek dedektörlerle deneyip ağırlıkları bu yüzden değiştirdik.

## Proje yapısı

```
server/server.py        TCP sunucu: her client ayrı thread, ortak veride Lock, skor formülü   (Veysel)
server/telefon.py       telefondan SMS almak için küçük HTTP sunucusu                          (Veysel)
server/gecmis_db.py     sorgu geçmişi, SQLite                                                  (Batuhan)
client/client.py        terminal client, renkli skor                                           (Veysel)
client/canli_izle.py    canlı izleme ekranı                                                    (Veysel)
detector/base.py        Detector (abstract) + dedektörleri otomatik kaydeden metaclass         (Veysel)
detector/models.py      Message, Link, RiskReport                                              (Veysel)
detector/usom.py        USOM dedektörü + listeyi güncelleyen thread                            (Batuhan)
detector/decorators.py  @timer, @log_call, @cache                                              (Batuhan)
detector/ml.py          ML dedektörü (TF-IDF + Naive Bayes)                                    (Şule)
detector/rules.py       kural dedektörü                                                        (Şule)
scraper/usom_fetcher.py USOM listesini API'den çekme                                           (Batuhan)
batch/bulk_scan.py      multiprocessing ile toplu tarama                                       (Batuhan)
analysis/               pandas + matplotlib grafikleri                                         (Şule)
tests/                  testler
```

## Protokol (client ↔ sunucu)

Her mesaj tek satır JSON, UTF-8, `\n` ile bitiyor.

- İstekler: `{"type": "check", "text": "..."}`, `{"type": "stats"}`, `{"type": "watch"}` (canlı izleme), `{"type": "quit"}`
- Cevap: `{"score": 0-100, "level": "DÜŞÜK/ORTA/YÜKSEK", "reasons": [...], "warnings": [...], "details": [...], "query_no": n}`
- Hatalı istekte: `{"error": "..."}`. Sunucu çökmez, bağlantı açık kalır.

Yeni bir dedektör nasıl eklenir: [ARAYUZ.md](ARAYUZ.md).
