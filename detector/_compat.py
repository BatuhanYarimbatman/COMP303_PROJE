# Amaç: ML ve Rules dedektörlerinin ortak yardımcı fonksiyonlarını içerir | Şule |
# Sebep: Metin işleme ve raporlama işlemlerinde tutarlılık sağlamak.

import re

# Turkish text normalization
_TR_LOWER = str.maketrans({"İ": "i", "I": "ı"})
_TR_FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def tr_lower(text: str) -> str:
    """Convert text to lowercase with correct Turkish character handling."""
    return text.translate(_TR_LOWER).lower()


def tr_fold(text: str) -> str:
    """Normalize Turkish characters to ASCII equivalents."""
    return tr_lower(text).translate(_TR_FOLD)


# URL detection
KNOWN_TLDS = (
    "com|net|org|info|biz|edu|gov|tr|xyz|top|icu|click|live|site|online|shop|vip|"
    "cc|buzz|cfd|sbs|link|work|life|club|store|app|pro|co|me|io|ly|gl|to|ws|tk|ml|ga|cf|gq|"
    "pw|rest|fun|monster|cyou|today|world|website|space|tech|support|help|bond"
)

URL_PATTERN = (
    r"(?:https?://|www\.)[^\s<>\"']+"
    r"|\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?(?:/[^\s]*)?"
    r"|\b(?:[a-z0-9-]+\.)+(?:" + KNOWN_TLDS + r")\b(?:/[^\s<>\"']*)?"
)

URL_RE = re.compile(URL_PATTERN, re.IGNORECASE)


def find_links(text: str):
    """Find URLs and bare domain names in a message."""
    links = []

    for match in URL_RE.finditer(text or ""):
        link = match.group(0).rstrip(".,;:!?)»”'\"").lower()

        if link and link not in links:
            links.append(link)

    return links


# Message and RiskReport helpers
def get_text(message) -> str:
    """Return message text, accepting either Message objects or strings."""
    return message if isinstance(message, str) else message.text


def build_report(score: float, reasons: list, source: str, message=None):
    """Create a RiskReport using the project's existing data model."""
    from detector.models import RiskReport

    return RiskReport(source, round(float(score), 1), list(reasons))
