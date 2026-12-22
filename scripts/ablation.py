# Dedektörlerin tek tek ve birlikte karşılaştırılması (ablation) | Şule
# Çalıştırma: python scripts/ablation.py
# Aynı mesajlar ML, kural ve farklı ağırlıklı birleşimlerle skorlanır. USOM bu denemede yok
# sayılır (test mesajlarındaki sahte alan adları zaten USOM listesinde değil), yani sunucunun
# "USOM'da yok" durumundaki formülü karşılaştırılır.
# Kendi topladığınız gerçek SMS'leri aşağıdaki listelere ekleyip tekrar çalıştırın.
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from detector.ml import MLDetector, load_dataset
from detector.models import Message
from detector.rules import RuleDetector

DOLANDIRICI = [
    "PTT: adres eksikliğinden teslim edilemedi. ptt-kargo-tr.xyz/g",
    "HGS borcunuz var 24 saat içinde ödeyin hgs-odeme.cfd",
    "e-Devlet iade 3.250 TL onaylandı IBAN girin edevlet-iade.org",
    "Migros çekiliş: 50.000 TL kazandınız, almak için tıklayın migros-cekilis.top",
    "Garanti kartınız bloke edildi. Hemen giriş yapın garanti-onay.live",
    "Hesabınız askıya alınacak, bilgilerinizi güncelleyin bit.ly/hesap",
    "Kargonuz iade edilecek, adresi doğrulayın kargo-iade.click",
    "Vergi iadeniz var, kart bilgilerinizi girin gib-iade.shop",
    "Sayin musteri, PTT kargonuz gumruk harci nedeniyle bekletiliyor. Odeme icin: ptt-gumruk.com",
    "HGS hesabinizda 87 TL ceza bulunmaktadir. 24 saat icinde odenmezse icra. hgsodeme.cfd",
    "Tebrikler! iPhone 15 cekilisini kazandiniz. Hediyenizi alin: https://hediye-al.vip/x",
    "e-Devlet sifreniz sona erdi. Yeni sifre icin: edevlet-yenile.net",
    "Aras Kargo: paketiniz adres eksikligi yuzunden iade edilecek. Duzeltin: arascargo-iade.top",
    "SON UYARI! Elektrik faturaniz odenmedi, abonelik iptal edilecek. cutt.ly/fatura99",
    "Vergi dairesi: 3.250 TL iade hakkiniz var. IBAN bilgilerinizi girin: gib-iade.shop",
    "Hayirli olsun! Ucretsiz 50GB internet kazandiniz, aktif et: turkcell-bedava.click",
    "Yurtici Kargo gonderiniz dagitima cikamadi, teslimat icin 5 TL odeyin yurtici-teslimat.xyz",
    "Hesabiniza yetkisiz erisim. Dogrulama kodunu bize iletin, aksi halde hesap kapatilir.",
    "Sevgili musterimiz, Is Bankasi sifreniz 1 saat icinde dolacak: isbank-guvenlik.buzz/login",
    "Bahis hesabiniza 500 TL bonus tanimlandi, cevrimsiz: bonus-kazan.top",
    "Trafik cezasi tespit edildi, indirimli odeme son gun yarin: e-ceza-sorgu.site",
    "Kimlik bilgileriniz guncellenmedigi icin hatti kapatilacak. Guncelle: tc-guncelle.icu",
    "Odemeniz alinamadi. Kart bilgilerinizi dogrulayin: trendyol-odeme.cc",
    "Tebrikler! 10000 TL ödül kazandınız. Hemen tıklayın!",
    "Kargonuz teslim edilemedi. Adresinizi doğrulayın: https://bit.ly/example",
    "PTT kargo bildirimi: Ödemenizi tamamlayın https://ptt-odeme.net",
    "e-Devlet hesabınız askıya alındı. https://edevlet-iade.org adresinden giriş yapın.",
]
NORMAL = [
    "Hesabınızdan 1.250,00 TL çekildi. Bakiye 3.400 TL",
    "Hattınıza 10 GB hediye internet tanımlanmıştır.",
    "Elektrik faturanız 412,35 TL. Son ödeme 22.12.2026",
    "Faturanız 189 TL. Son ödeme 18/12/2026",
    "Fatura son ödeme tarihiniz 20 Aralık'tır.",
    "Randevunuz 17 Aralık saat 10:15'tedir.",
    "Doğrulama kodunuz: 482913. Kimseyle paylaşmayın.",
    "Kargonuz yola çıktı. Takip no: 77215533",
    "Akşam yemeğe geliyor musun?",
    "Kartınızla 89,90 TL Migros alışverişi yapıldı.",
    "Paketinizin kullanım süresi 2 gün sonra sona erecektir.",
    "Kredi kartı borcunuz için son ödeme tarihi yarındır. Uygulamadan ödeyebilirsiniz.",
    "Aksam 8'de gorusuruz, bugun ders bitince ararim.",
    "Garanti BBVA: Kartinizla MIGROS'ta 245,90 TL harcama yapildi.",
    "Kargonuz bugun 14:00-18:00 arasinda teslim edilecektir. Takip no: 77215533",
    "Faturaniz 312,40 TL, son odeme 25 Aralik. turkcell.com.tr uzerinden odeyebilirsiniz.",
    "Annem aradi, hafta sonu kampanya var diyor, birlikte market gidelim mi?",
    "Toplanti notlari ekte, ahmet.yilmaz@sirket.com adresine de gonderdim.",
    "Hemen geliyorum, kapinin onunde bekle.",
    "Randevunuz 14 Aralik 10:30 icin onaylandi. Degisiklik icin 0850 000 00 00.",
    "Proje raporunu github.com/ekip/proje adresine yukledim, bakar misin?",
    "Siparisiniz kargoya verildi. Detaylar trendyol.com hesabinizda.",
    "Ceza yememek icin yarin odevi bugun teslim etmeliyiz :)",
    "Acil degil ama yarin kutuphanede ders calisalim mi?",
    "Okul kayit yenileme son gun 20 Aralik, detaylar obs.universite.edu.tr",
    "Ödemeyi yaptım, dekontu mail attım.",
    "Dogum gunun kutlu olsun! Pastayi unutma cumartesi 20:00 bulusuyoruz.",
    "Sayın müşterimiz, faturanızın son ödeme tarihi yarındır.",
    "Hesabınıza 2.500 TL yatırıldı.",
    "Kasım ayı faturanız oluşturuldu: 180,45 TL.",
    "Kartınızla 320,00 TL tutarında alışveriş yapılmıştır.",
]

# (ad, ML ağırlığı, kural ağırlığı, kuralın alt sınırı kullanılsın mı)
YONTEMLER = [
    ("Yalnızca ML", 1.0, 0.0, 0),
    ("Yalnızca kural", 0.0, 1.0, 0),
    ("0,5·ML + 0,5·kural", 0.5, 0.5, 0),
    ("0,7·ML + 0,3·kural", 0.7, 0.3, 0),
    ("0,7·ML + 0,3·kural + alt sınır", 0.7, 0.3, 1),  # sunucunun kullandığı
    ("0,9·ML + 0,1·kural", 0.9, 0.1, 0),
    ("Eski formül: 0,35·ML + 0,15·kural", 0.35, 0.15, 0),
]


def main():
    egitim = set(load_dataset()[0])  # eğitimde olan mesajları teste koymayalım
    dol = [m for m in DOLANDIRICI if m not in egitim]
    nor = [m for m in NORMAL if m not in egitim]
    ml, kural = MLDetector(), RuleDetector()

    def puanla(mesajlar):
        sonuc = []
        for m in mesajlar:
            k = kural.analyze(Message(m))
            sonuc.append((ml.analyze(Message(m)).score, k.score, k.en_az))
        return sonuc

    pd_, pn = puanla(dol), puanla(nor)
    print("Test: %d oltalama, %d normal mesaj (eğitimde olmayan)" % (len(dol), len(nor)))
    print("%-36s %-16s %-16s %s" % ("Yöntem", "Oltalama YÜKSEK", "Normal >= 40", "Ort. skor (oltalama / normal)"))
    for ad, wm, wk, sinir in YONTEMLER:
        s_d = [max(wm * a + wk * b, sinir * c) for a, b, c in pd_]
        s_n = [max(wm * a + wk * b, sinir * c) for a, b, c in pn]
        yakala = sum(s >= 70 for s in s_d)
        yanlis = sum(s >= 40 for s in s_n)
        print("%-36s %2d / %-12d %2d / %-12d %.0f / %.0f" % (
            ad, yakala, len(s_d), yanlis, len(s_n), sum(s_d) / len(s_d), sum(s_n) / len(s_n)))


if __name__ == "__main__":
    main()