# USOM zararli baglanti listesini ceker - Batuhan
# Eski url-list.txt 1 Haziran 2026'da kapandi, simdi JSON API var.
# Uc kaynak sirayla denenir:
#   1) Siber Guvenlik Baskanligi API'si (resmi, kayit tarihleri var)
#   2) GitHub aynasi (elliotwutingfeng/USOM-Blocklists), API acilmazsa
#   3) data/usom_cache.txt (internet hic yoksa, UsomDetector acilista bunu okur)
import logging
import os
import time
from datetime import date, timedelta

import requests

from detector.decorators import timer

logger = logging.getLogger("sms_dedektor")

API_URL = "https://siberguvenlik.gov.tr/api/address/index"
TYPES = ("domain", "url", "ip")
PAGE_SIZE = 9999  # API'nin izin verdigi en buyuk sayfa (daha buyuk olursa 429 veriyor)

# aynada domain ve url'ler urls.txt'de, ip'ler ips.txt'de duruyor (satir basina bir kayit)
AYNA_URLS = ["https://raw.githubusercontent.com/elliotwutingfeng/USOM-Blocklists/main/urls.txt",
             "https://raw.githubusercontent.com/elliotwutingfeng/USOM-Blocklists/main/ips.txt"]

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(KOK, "data", "usom_cache.txt")


def normalize(address):
    # 'HTTPS://www.Ornek.com/a/' -> 'ornek.com/a'
    address = address.strip()
    if "://" in address:
        address = address.split("://", 1)[1]
    host, slash, path = address.partition("/")
    host = host.split("@")[-1].split("?")[0].split("#")[0]
    host = host.split(":")[0].lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    try:
        # Turkce karakterli domainleri ("çiçek.com") punycode'a ceviriyoruz,
        # cunku USOM listesi ve linkler ayni bicimde karsilastirilsin
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        pass  # cevrilemeyen bozuk domain oldugu gibi kalsin
    return (host + slash + path).rstrip("/")


def _get_page(session, params, retries=3):
    # API bazen yavas ya da hata veriyor, 3 kere deniyoruz
    for deneme in range(1, retries + 1):
        try:
            # (baglanti, okuma) zaman asimi: erisim yoksa 10 sn'de pes edip aynaya gecsin
            response = session.get(API_URL, params=params, timeout=(10, 60))
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as hata:
            logger.warning("API denemesi %d basarisiz: %s", deneme, hata)
            if deneme == retries:
                raise
            time.sleep(5 * deneme)


@timer
def fetch(since=None, max_pages=None):
    # API'den adresleri set olarak getirir
    # since: 'YYYY-MM-DD' verilirse sadece o tarihten sonraki kayitlar gelir
    # max_pages: hizli deneme icin tip basina sayfa siniri
    addresses = set()
    with requests.Session() as session:
        for address_type in TYPES:
            page = 1
            while True:
                params = {"type": address_type, "page": page, "per-page": PAGE_SIZE}
                if since:
                    params["date_gte"] = since
                data = _get_page(session, params)
                for record in data["models"]:
                    addresses.add(normalize(record["url"]))
                page_count = data["pageCount"]
                logger.info("%s: sayfa %d/%d", address_type, page, page_count)
                if page >= page_count or page == max_pages:
                    break
                page += 1
    addresses.discard("")
    return addresses


def _metin_indir(url):
    # ayna dosyalari buyuk (~11 MB) ama tek istekte geliyor
    response = requests.get(url, timeout=(10, 120))
    response.raise_for_status()
    return response.text


@timer
def fetch_mirror():
    # API acilmazsa GitHub aynasindan butun listeyi getirir (tarih bilgisi yok)
    addresses = set()
    for url in AYNA_URLS:
        for satir in _metin_indir(url).splitlines():
            addresses.add(normalize(satir))
    addresses.discard("")
    if not addresses:
        raise ValueError("ayna bos geldi")
    logger.info("GitHub aynasindan %d kayit alindi", len(addresses))
    return addresses


def save_cache(addresses, synced, path=CACHE_PATH):
    # once gecici dosyaya yaziyoruz, sonra yer degistiriyoruz: program
    # yazarken kapanirsa yarim dosya kalmaz
    os.makedirs(os.path.dirname(path), exist_ok=True)
    gecici = path + ".tmp"
    with open(gecici, "w", encoding="utf-8") as file:
        file.write("# synced=" + str(synced) + "\n")
        file.writelines(a + "\n" for a in sorted(addresses))
    os.replace(gecici, path)


def load_cache(path=CACHE_PATH):
    # (adres seti, son guncelleme tarihi) dondurur. Dosya yoksa bos set
    addresses, synced = set(), None
    try:
        with open(path, encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if line.startswith("# synced="):
                    synced = line.split("=", 1)[1]
                elif line:
                    addresses.add(line)
    except FileNotFoundError:
        logger.warning("Yedek liste bulunamadi: %s", path)
    return addresses, synced


def sync(current, synced):
    # elimizdeki liste + yeni kayitlar. API calismazsa GitHub aynasina geceriz.
    # ikisi de calismazsa hata firlar, cagiran taraf eski listeyle devam eder
    today = date.today().isoformat()
    try:
        if current and synced:
            # saat farki yuzunden kayit kacmasin diye 1 gun geriden basliyoruz
            since = (date.fromisoformat(synced) - timedelta(days=1)).isoformat()
            return current | fetch(since=since), today
        return fetch(), today
    except Exception as hata:
        logger.warning("API kullanilamadi (%s), GitHub aynasi deneniyor", hata)
    return current | fetch_mirror(), today


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="USOM listesini indir")
    parser.add_argument("--test", action="store_true",
                        help="tip basina 1 sayfa indir, kaydetme")
    parser.add_argument("--ayna", action="store_true",
                        help="API'yi atla, listeyi GitHub aynasindan indir")
    args = parser.parse_args()
    if args.test:
        sample = fetch(max_pages=1)
        print(len(sample), "adres geldi. Ornek:", sorted(sample)[-5:])
    elif args.ayna:
        yeni = load_cache()[0] | fetch_mirror()
        save_cache(yeni, date.today().isoformat())
        print(len(yeni), "adres kaydedildi (GitHub aynasi).")
    else:
        result, day = sync(*load_cache())
        save_cache(result, day)
        print(len(result), "adres kaydedildi.")
