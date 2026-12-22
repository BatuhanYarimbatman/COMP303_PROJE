# Lab-210'da (ya da yeni bir bilgisayarda) projenin calisip calismayacagini kontrol eder - Veysel
# kullanim (proje klasorunde): python lab_kontrol.py
import importlib
import os
import socket
import subprocess
import sys
import urllib.request

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.append(KOK)

sorunlar = []


def tamam(yazi):
    print("  [OK]   " + yazi)


def sorun(yazi, cozum):
    print("  [SORUN] " + yazi)
    print("          -> " + cozum)
    sorunlar.append(yazi)


print("1) Python")
v = sys.version_info
if v >= (3, 8):
    tamam("Python " + str(v.major) + "." + str(v.minor) + "." + str(v.micro))
else:
    sorun("Python " + str(v.major) + "." + str(v.minor) + " cok eski", "Python 3.8 veya ustu lazim (Anaconda olur)")

print("2) Kutuphaneler")
for modul, pip_adi in [("requests", "requests"), ("sklearn", "scikit-learn"),
                       ("pandas", "pandas"), ("matplotlib", "matplotlib")]:
    try:
        m = importlib.import_module(modul)
        tamam(pip_adi + " " + getattr(m, "__version__", "?"))
    except ImportError:
        sorun(pip_adi + " yok", "pip install -r requirements.txt")

print("3) Dosyalar")
model = os.path.join(KOK, "data", "model.pkl")
if os.path.exists(model):
    tamam("data/model.pkl var")
else:
    print("  data/model.pkl yok, asagida egitilecek")
cache = os.path.join(KOK, "data", "usom_cache.txt")
if os.path.exists(cache):
    with open(cache, encoding="utf-8", errors="ignore") as f:
        satir = sum(1 for _ in f)
    tamam("data/usom_cache.txt var (" + str(satir) + " satir)")
else:
    # yoksa github aynasindan indiriyoruz, sunucunun indirmesi 4-5 dk suruyor bu birkac saniye
    print("  usom_cache.txt yok, indiriliyor...")
    try:
        from datetime import date
        from scraper import usom_fetcher
        liste = usom_fetcher.fetch_mirror()
        usom_fetcher.save_cache(liste, date.today().isoformat())
        tamam("data/usom_cache.txt indirildi (" + str(len(liste)) + " kayit)")
    except Exception as e:
        sorun("data/usom_cache.txt yok, indirilemedi", "internet olan yerde indirip USB ile getir")

print("4) Dedektorler")
try:
    import warnings
    warnings.simplefilter("ignore")  # sklearn surum uyarisi ekrani doldurmasin
    os.environ["USOM_GUNCELLEME"] = "0"
    from detector.models import Message
    from detector.base import kayitli_dedektorler
    for ad in ["usom", "ml", "rules"]:
        try:
            importlib.import_module("detector." + ad)
        except Exception as e:
            sorun(ad + " dedektoru yuklenemedi: " + str(e), "hatayi o dosyanin sahibine gonder")
    for isim, sinif in kayitli_dedektorler().items():
        try:
            rapor = sinif().analyze(Message("Kargonuz bekliyor, hemen tiklayin: bit.ly/abc"))
            tamam(isim + " calisiyor (deneme mesajina " + str(round(rapor.score)) + ")")
        except Exception as e:
            if isim != "ml":
                sorun(isim + " hata verdi: " + str(e), "hatayi o dosyanin sahibine gonder")
                continue
            # sklearn surumu farkliysa model acilmiyor, yeniden egitip tekrar deniyoruz
            print("  ml modeli acilmadi, yeniden egitiliyor...")
            subprocess.run([sys.executable, os.path.join(KOK, "detector", "train_model.py")],
                           cwd=KOK, capture_output=True)
            try:
                rapor = sinif().analyze(Message("Kargonuz bekliyor, hemen tiklayin: bit.ly/abc"))
                tamam("ml yeniden egitildi, calisiyor (deneme mesajina " + str(round(rapor.score)) + ")")
            except Exception as e:
                sorun("ml hata verdi: " + str(e), "python detector/train_model.py calistir")
except Exception as e:
    sorun("detector klasoru yuklenemedi: " + str(e), "komutu proje klasorunde calistir")

print("5) Internet (USOM)")
try:
    urllib.request.urlopen("https://siberguvenlik.gov.tr", timeout=5)
    tamam("siberguvenlik.gov.tr'ye erisiliyor")
except Exception:
    # site acilmazsa sunucu github aynasini kullaniyor, cache de varsa sorun yok
    if os.path.exists(cache):
        tamam("siberguvenlik.gov.tr acilmiyor ama usom_cache.txt var, sorun degil")
    else:
        sorun("siberguvenlik.gov.tr acilmiyor", "usom_cache.txt'yi USB ile getir")

print("6) Portlar")
# sunucu zaten aciksa 5050 dolu gorunur, once sunucuyu kapatip calistir
for port, ne, cozum in [(5050, "sunucu", "python server/server.py 5051 gibi baska port ver"),
                        (8080, "web sayfasi", "8080 kullanan programi kapat, yoksa web sayfasi acilmaz")]:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("0.0.0.0", port))
        tamam(str(port) + " bos (" + ne + ")")
    except OSError:
        sorun(str(port) + " dolu (" + ne + ")", cozum)
    finally:
        s.close()

print("7) Bu bilgisayarin IP'si (diger bilgisayardan baglanmak icin)")
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))  # paket gitmiyor, sadece hangi ag kartinin kullanilacagini ogreniyoruz
    ip = s.getsockname()[0]
    s.close()
    tamam(ip + "  ->  diger bilgisayarda: python client/client.py " + ip)
except OSError:
    sorun("IP bulunamadi", "ag yoksa server ve client'i ayni bilgisayarda 127.0.0.1 ile calistir")

print()
if sorunlar:
    print(str(len(sorunlar)) + " sorun var, yukaridaki [SORUN] satirlarina bak.")
else:
    print("Her sey hazir.")
