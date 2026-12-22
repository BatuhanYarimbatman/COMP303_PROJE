# Red Foxes - Dolandırıcı SMS Dedektörü

COMP 303 dönem projesi. Veysel Taşdemir, Batuhan Yarımbatman, Şule Hilal Özdemir.

Şüpheli bir SMS'i web sayfasına (ya da terminal client'ına) yapıştırıyoruz, sunucu mesajı USOM listesi, ML modeli ve kurallarla kontrol edip 0-100 arası bir risk skoru veriyor.

## Web sayfası

Windows'ta `baslat.bat`, Mac'te `baslat.command` dosyasına çift tıkla. Sunucu açılıyor, sayfa tarayıcıda kendiliğinden geliyor (http://127.0.0.1:8080). İnternet olmadan da çalışıyor. Açılan siyah pencereyi kapatınca site de kapanıyor.

Altı sayfa var. Tara tek mesaja bakıyor. Toplu tarama txt ya da csv alıp hepsini tarıyor (200 mesajdan sonra Batuhan'ın multiprocessing koduyla), altındaki hız yarışı aynı listeyi bir sırayla bir 4 process ile tarayıp süreleri gösteriyor. Canlı sayfası sınıf için: ekrandaki QR kodu okutan telefonundan mesaj yolluyor, ekrana sadece skoru düşüyor (kodu `server/oda.py`, QR'ı `web/qrcode.js` çiziyor, o hazır kütüphane). Oyun'da beş mesaja önce sen bakıyorsun, sonra bizim skor geliyor. İstatistik'te yapılan taramalar ve USOM ile SMS verisinin analizi var, `/sms` adresine telefondan gelen mesajlar da oraya düşüyor. Nasıl çalışıyor sayfası skoru ve projeyi anlatıyor.

Sayfalar `web` klasöründe, onları gönderen kod `server/telefon.py`, verilerini hazırlayan `server/web_veri.py`. Flask yok, HTTP'yi soketle kendimiz okuyoruz. İstatistikteki analiz sayılarını yenilemek için `python analysis/web_verisi.py`.

İnternete koymak için Render'da (render.com) New > Web Service:

```
Branch: main
Build Command: pip install -r requirements.txt && python -m scraper.usom_fetcher --ayna
Start Command: python -u server/server.py
Instance Type: Free
```

Port'u Render kendisi veriyor. Ücretsiz planda 15 dakika kimse girmezse site uyuyor, sonraki açılış 1 dakika kadar sürüyor. Sunumdan önce bir kere açmak lazım. Uyuyunca oradaki istatistikler sıfırlanıyor. Sitede mesajların metni kaydedilmiyor, sadece skoru.

## Terminalden çalıştırma

Proje klasöründe:

```
pip install -r requirements.txt
python server/server.py
python client/client.py
```

Client'ı ayrı bir terminalde aç, aynı anda birden fazla da açılabilir. Client'ta `istatistik` son sorguları gösterir (veritabanından, sunucu kapansa da kaybolmuyor), `kaydet` sonuçları sorgularim.csv'ye yazar, `q` çıkar.

Spyder'da önce server.py'yi çalıştırıp sonra yeni konsolda (Cmd+T) client.py'yi çalıştırmak yeterli.

İlk açılışta USOM listesi internetten indiği için sunucu 1-2 dakika bekletebilir, sonraki açılışlarda data/usom_cache.txt'den hemen yükleniyor.

## Yeni bir bilgisayarda (Lab-210)

```
python -m venv .venv
.venv\Scripts\activate          (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python lab_kontrol.py
```

lab_kontrol.py Python sürümünü, kütüphaneleri, model ve USOM dosyalarını, internet erişimini ve portları kontrol edip sorun varsa ne yapılacağını yazıyor. Model açılmazsa (scikit-learn sürümü farklıysa, Windows'taki Anaconda'da böyle oldu) modeli kendisi yeniden eğitiyor, usom_cache.txt yoksa indiriyor. Sunucu da açılırken model açılmazsa yeniden eğitiyor. Lab'da internet yoksa data/usom_cache.txt'yi önceden kopyalamak lazım.

Sunumdan önce: bir gün önce `python lab_kontrol.py` çalıştırıp "Her sey hazir" yazısını görelim, usom_cache.txt'yi USB'ye atalım. Lab'da klasörü kopyalayıp yine lab_kontrol.py, sonra sunucu ve iki client.

Diğerleri:
- Canlı izleme ekranı: `python client/canli_izle.py`
- Telefondan SMS: TELEFON.md
- Toplu tarama: `python batch/bulk_scan.py mesajlar.txt`
- Grafikler: `python analysis/analyze_data.py`
- Testler: `python -m unittest discover -s tests`

Port doluysa başka port verilebilir: `python server/server.py 5051` ve `python client/client.py 127.0.0.1 5051`. Başka bilgisayardan bağlanmak için `python client/client.py <sunucu IP>`.

## Skor

Link USOM listesindeyse skor 100. Değilse 0.7 * ML + 0.3 * kurallar. 70 ve üstü YÜKSEK, 40-69 ORTA, altı DÜŞÜK.

Planda 0.5 * USOM + 0.35 * ML + 0.15 * kural vardı ama USOM sadece 0 ya da 100 verdiği için link listede değilse skor 50'yi geçemiyordu, o yüzden değiştirdik.

## Protokol

Client ile sunucu arasında her mesaj tek satır JSON (UTF-8, sonunda `\n`).

- İstek: `{"type": "check", "text": "..."}`, `{"type": "stats"}`, `{"type": "watch"}`, `{"type": "quit"}`
- Cevap: `{"score": ..., "level": ..., "reasons": [...], "warnings": [...], "details": [...], "query_no": ...}`
- Hata olursa `{"error": "..."}` dönüyor.

Yeni dedektör eklemek için ARAYUZ.md'ye bakın.
