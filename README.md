# Red Foxes - Dolandırıcı SMS Dedektörü

Sunucu ve client sadece standart kütüphane kullanıyor (Python 3).

Çalıştırma (proje klasöründe, ayrı terminallerde):

1. `python server/server.py`
2. `python client/client.py`  (aynı anda birden fazla açılabilir)
3. SMS'i yapıştır. `istatistik` toplam sorgu sayısını gösterir, `q` çıkar.

Canlı ekran (projeksiyon için): `python client/canli_izle.py`
Telefondan canlı SMS: [TELEFON.md](TELEFON.md) (sunucu 8080 portunda HTTP de dinliyor).

Port doluysa: `python server/server.py 5051` ve `python client/client.py 127.0.0.1 5051` (canlı izleme de aynı: `python client/canli_izle.py 127.0.0.1 5051`).
Başka bilgisayardan bağlanmak için: `python client/client.py <sunucunun IP'si>`.

Protokol: her mesaj tek satır JSON, UTF-8, `\n` ile biter.
- İstek: `{"type": "check", "text": "..."}`, `{"type": "stats"}`, `{"type": "quit"}`, `{"type": "watch"}` (canlı izleme)
- Cevap: `{"score": 0-100, "level": "DÜŞÜK/ORTA/YÜKSEK", "reasons": [...], "warnings": [...], "details": [...], "query_no": n}`

Dedektör yazanlar için: [ARAYUZ.md](ARAYUZ.md). `detector/usom.py`, `ml.py`, `rules.py` şimdilik geçici.
