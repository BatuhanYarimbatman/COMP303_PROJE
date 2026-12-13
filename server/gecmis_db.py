# sorgu gecmisini SQLite'a yazar - Batuhan
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from detector.decorators import logger

DB_YOLU = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "data", "history.db")


def baglan(yol):
    # her cagrida yeni baglanti: sqlite baglantisi threadler arasinda paylasilmaz
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    conn = sqlite3.connect(yol, timeout=3)
    conn.execute("""CREATE TABLE IF NOT EXISTS sorgular (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        zaman TEXT, kaynak TEXT, mesaj TEXT, skor INTEGER, seviye TEXT)""")
    return conn


def kaydet(kaynak, mesaj, sonuc, yol=DB_YOLU):
    # veritabani hatasi sunucuyu bozmasin
    try:
        with closing(baglan(yol)) as conn, conn:  # ikinci "conn" commit yapar
            # ? kullaniyoruz ki SQL injection olmasin
            conn.execute(
                "INSERT INTO sorgular (zaman, kaynak, mesaj, skor, seviye) "
                "VALUES (?, ?, ?, ?, ?)",
                (datetime.now().isoformat(timespec="seconds"), kaynak, mesaj,
                 sonuc["score"], sonuc["level"]))
    except (sqlite3.Error, OSError) as e:
        logger.warning("gecmis kaydedilemedi: %s", e)


def son_sorgular(adet=10, yol=DB_YOLU):
    with closing(baglan(yol)) as conn:
        return conn.execute(
            "SELECT zaman, kaynak, mesaj, skor, seviye FROM sorgular "
            "ORDER BY id DESC LIMIT ?", (adet,)).fetchall()


if __name__ == "__main__":
    for satir in son_sorgular():
        print(satir)
