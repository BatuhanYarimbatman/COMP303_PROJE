"""USOM zararlı bağlantı listesini Siber Güvenlik Başkanlığı API'sinden çeker.

Eski url-list.txt yayını 1 Haziran 2026'da kapandığı için JSON API kullanılır.
"""
import logging
import os
import time
from datetime import date, timedelta
from pathlib import Path

import requests

from detector.decorators import timer

logger = logging.getLogger("sms_dedektor")

API_URL = "https://siberguvenlik.gov.tr/api/address/index"
TYPES = ("domain", "url", "ip")
PAGE_SIZE = 9999  # API'nin izin verdiği en büyük sayfa
CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "usom_cache.txt"


def normalize(address):
    """'HTTPS://www.Ornek.com/a/' -> 'ornek.com/a'"""
    address = address.strip()
    if "://" in address:
        address = address.split("://", 1)[1]
    host, slash, path = address.partition("/")
    host = host.split("@")[-1].split("?")[0].split("#")[0]
    host = host.split(":")[0].lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    try:
        host = host.encode("idna").decode("ascii")  # Türkçe karakterli domain
    except UnicodeError:
        pass
    return (host + slash + path).rstrip("/")


def _get_page(session, params, retries=3):
    for attempt in range(1, retries + 1):
        try:
            response = session.get(API_URL, params=params, timeout=60)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as error:
            logger.warning("API denemesi %d başarısız: %s", attempt, error)
            if attempt == retries:
                raise
            time.sleep(5 * attempt)


@timer
def fetch(since=None, max_pages=None):
    """Adresleri set olarak döndürür.

    since: 'YYYY-MM-DD' verilirse sadece o tarihten sonraki kayıtlar gelir.
    max_pages: hızlı deneme için tip başına sayfa sınırı.
    """
    addresses = set()
    with requests.Session() as session:
        for address_type in TYPES:
            page = 1
            while True:
                params = {"type": address_type, "page": page,
                          "per-page": PAGE_SIZE}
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


def save_cache(addresses, synced, path=CACHE_PATH):
    """Önce geçici dosyaya yazar, sonra yer değiştirir (yarım dosya kalmaz)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with open(temp, "w", encoding="utf-8") as file:
        file.write(f"# synced={synced}\n")
        file.writelines(a + "\n" for a in sorted(addresses))
    os.replace(temp, path)


def load_cache(path=CACHE_PATH):
    """(adres seti, son güncelleme tarihi) döndürür. Dosya yoksa boş set."""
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
        logger.warning("Yedek liste bulunamadı: %s", path)
    return addresses, synced


def sync(current, synced):
    """synced yoksa tam indirme, varsa sadece yeni kayıtları ekler."""
    today = date.today().isoformat()
    if current and synced:
        # saat farkı yüzünden kayıt kaçmasın diye 1 gün geriden başlanır
        since = (date.fromisoformat(synced) - timedelta(days=1)).isoformat()
        return current | fetch(since=since), today
    return fetch(), today


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="USOM listesini indir")
    parser.add_argument("--test", action="store_true",
                        help="tip başına 1 sayfa indir, kaydetme")
    args = parser.parse_args()
    if args.test:
        sample = fetch(max_pages=1)
        print(len(sample), "adres geldi. Örnek:", sorted(sample)[-5:])
    else:
        result, day = sync(*load_cache())
        save_cache(result, day)
        print(len(result), "adres kaydedildi.")
