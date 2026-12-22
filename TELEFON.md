# Telefondan canlı SMS gönderme

Sunucu açılınca iki şey dinliyor:
- **5050**: bizim terminal client'larımız (JSON/TCP)
- **8080**: web sayfası ve telefon (HTTP). Açılışta şöyle bir satır yazıyor: `Telefon adresi: http://192.168.1.5:8080/sms`

Telefondan gelen her SMS sunucu terminalinde ve `canli_izle.py` ekranında anında görünüyor.

## 0) Ortak hazırlık
1. Bilgisayar ve telefon **aynı Wi-Fi**'de olmalı.
2. `python server/server.py` çalıştır, yazdığı **Telefon adresi**ni not et.
   (Yanlış IP yazarsa: Mac'te `ipconfig getifaddr en0`, Windows'ta `ipconfig` → IPv4.)
3. Mac ilk seferde "Python gelen bağlantıları kabul etsin mi?" diye sorarsa **İzin Ver**.
4. Projeksiyon için ayrı terminalde: `python client/canli_izle.py`
5. Önce bilgisayarın kendisinden dene:
   `curl -X POST http://127.0.0.1:8080/sms -H "Content-Type: application/json" -d '{"text":"Kargonuz bekliyor www.ornek.com","from":"test"}'`

## 1) Uygulamasız yol (her telefonda çalışır, yedek)
Telefonda Safari'den `http://<bilgisayarın IP'si>:8080/` aç. Web sayfası açılıyor, SMS'i yapıştırıp **Kontrol et**'e basınca skor çıkıyor. Bu yolla da SMS canlı ekrana düşüyor.

## 2) iPhone: gelen SMS'i otomatik gönder (Kestirmeler / Shortcuts)
1. **Kestirmeler** → alttan **Otomasyon** → **+** (Yeni Otomasyon).
2. **Mesaj**'ı seç.
   - Gönderen: **Herkes** (ya da demoda sadece bir arkadaşının numarası).
   - "Mesaj şunu içeriyor": **boş bırak** (sadece belli mesajlar gitsin istersen bir kelime yaz).
   - **Hemen Çalıştır**'ı seç, "Çalıştırıldığında Bildir"i istersen kapat. **İleri**.
3. **Yeni Boş Otomasyon** → eylem ara: **URL'nin İçeriğini Al** (Get Contents of URL).
4. URL: `http://<bilgisayarın IP'si>:8080/sms`
5. Eylemi genişlet (ok işareti):
   - Yöntem: **POST**
   - İstek Gövdesi: **JSON**
   - Alan ekle → Metin → anahtar `text`, değer: **Kestirme Girdisi** değişkeni → üstüne dokun → **İçerik** (Content) seç
   - Alan ekle → Metin → anahtar `from`, değer: **Kestirme Girdisi** → **Gönderen** (Sender)
6. **Bitti**. Telefona bir SMS at, canlı ekranda görünmeli.

Bilmen gerekenler (dürüst kısım):
- İlk çalışmada iPhone "Kestirmeler yerel ağdaki aygıtları bulmak istiyor" diye sorabilir: **İzin Ver**. Ayarlar → Gizlilik → Yerel Ağ'dan da açılır.
- "Hemen Çalıştır" seçilse bile bazı iOS sürümlerinde ilk sefer onay ya da bildirim çıkabiliyor. Sunumdan önce mutlaka dene.
- Menü adları iOS sürümüne göre biraz farklı olabilir.
- Bazı sistemler iMessage ve operatör SMS'lerini farklı tetikleyebilir. Bu otomasyon telefonun **Mesajlar** uygulamasına düşen mesajlarda çalışıyor.
- Kurulumdan sonra telefonuna gelen her mesaj bilgisayara gidiyor. Demodan sonra otomasyonu kapat (Otomasyon → kaydır → sil ya da "Çalıştırma").

## 3) Android (kısaca)
F-Droid'den **SMS to URL Forwarder** (açık kaynak, github.com/bogkonstantin/android_income_sms_gateway_webhook). Gönderen `*`, URL `http://<IP>:8080/sms`, JSON şablonu `{"from":"%from%","text":"%text%"}`. Sunucu farklı alan adlarını da (`message`, `body`, `sender`...) tanıyor.

## Okul Wi-Fi'ı engellerse
Bazı ağlar cihazların birbirini görmesini engelliyor. O zaman telefonun **Kişisel Erişim Noktası**'nı aç, bilgisayarı ona bağla, sunucuyu yeniden başlat ve yeni IP'yi kullan (genelde `172.20.10.x`). Bu da olmazsa yapıştır yöntemi (`client.py`) her zaman çalışıyor.
