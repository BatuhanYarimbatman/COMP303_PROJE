# sunucuyu acip web sayfasini tarayicida gosterir - Veysel
# Windows'ta baslat.bat, Mac'te baslat.command'a cift tiklayinca bu calisiyor
import os
import socket
import sys
import threading
import time
import webbrowser

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(KOK, "server"))


def acik_mi(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        return True
    except OSError:
        return False


def hazir_olunca_ac(port):
    # model yuklenirken sayfa acilmasin diye portun acilmasini bekliyoruz
    while not acik_mi(port):
        time.sleep(0.5)
    webbrowser.open("http://127.0.0.1:" + str(port))


if __name__ == "__main__":
    print("Sunucu aciliyor, sayfa birazdan tarayicida acilacak.")
    print("Bu pencereyi kapatirsan site de kapanir.")
    import server

    if acik_mi(server.WEB_PORT):
        print("Port", server.WEB_PORT, "dolu, sunucu zaten acik olabilir. Sayfa aciliyor.")
        webbrowser.open("http://127.0.0.1:" + str(server.WEB_PORT))
    else:
        threading.Thread(target=hazir_olunca_ac, args=(server.WEB_PORT,), daemon=True).start()
        server.main()
