# projede kullanilan decorator'lar: @timer, @log_call, @cache - Batuhan
import functools
import logging
import threading
import time

logger = logging.getLogger("sms_dedektor")
if not logger.handlers:  # loglar terminalde gorunsun diye bir kere ayarliyoruz
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[log] %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def timer(func):
    # fonksiyonun kac saniye surdugunu yazar
    @functools.wraps(func)  # func'in adi kaybolmasin
    def wrapper(*args, **kwargs):
        baslangic = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:  # hata olsa da sure yazilir
            sure = time.perf_counter() - baslangic
            logger.info("%s %.3f sn surdu", func.__name__, sure)
    return wrapper


def log_call(func):
    # fonksiyon cagrilinca ve hata verince log yazar
    # argumanlari yazmiyoruz: SMS metni kisisel veri, loga dusmesin
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        logger.info("%s cagrildi", func.__name__)
        try:
            return func(*args, **kwargs)
        except Exception:
            logger.exception("%s hata verdi", func.__name__)
            raise
    return wrapper


def cache(func):
    # ayni argumanla tekrar cagrilirsa sonucu hafizadan verir
    sonuclar = {}
    lock = threading.Lock()  # sunucu cok thread'li

    @functools.wraps(func)
    def wrapper(*args):
        with lock:
            if args in sonuclar:
                return sonuclar[args]
        deger = func(*args)
        with lock:
            if len(sonuclar) >= 1000:  # hafiza sismesin
                sonuclar.clear()
            sonuclar[args] = deger
        return deger

    return wrapper
