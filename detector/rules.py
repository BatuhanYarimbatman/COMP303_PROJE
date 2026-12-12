# Amaç: Kural tabanlı SMS dedektörünü oluşturur | Şule |
# Sebep: Önceden belirlenmiş şüpheli kelime, ifade ve bağlantıları tespit etmek.

import re
from urllib.parse import urlparse

from detector.base import Detector
from detector._compat import (
    build_report,
    find_links,
    get_text,
    tr_fold,
)


# Suspicious words and expressions
URGENCY_WORDS = [
    "acil", "hemen", "son gun", "son saat",
    "hesabiniz kapanacak", "sureniz doluyor"
]

THREAT_WORDS = [
    "hesabiniz bloke", "hesabiniz kapatilacak",
    "yasal islem", "icra takibi", "ceza uygulanacak"
]

PRIZE_WORDS = [
    "odul kazandiniz", "hediye kazandiniz",
    "cekilis kazandiniz", "tebrikler",
    "ucretsiz kazandiniz"
]

MONEY_WORDS = [
    "para iadesi", "odeme bekliyor",
    "borcunuz", "odeme yapin", "kazanc"
]

PARCEL_WORDS = [
    "kargonuz", "teslimat", "paketiniz",
    "gonderiniz", "adresinizi dogrulayin"
]

CREDENTIAL_WORDS = [
    "sifrenizi girin", "sifrenizi dogrulayin",
    "kart bilgilerinizi girin", "kimlik numaranizi",
    "dogrulama kodunuzu girin"
]

CALL_TO_ACTION_WORDS = [
    "tiklayin", "tikla", "linke tiklayin",
    "giris yapin", "dogrulayin", "bilgilerinizi guncelleyin"
]

SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "cutt.ly",
    "is.gd", "rb.gy", "shorturl.at"
}

SUSPICIOUS_TLDS = {
    "xyz", "top", "click", "icu", "buzz", "cfd"
}


def contains_any(text, keywords):
    """Check whether any keyword appears in the text."""
    return [word for word in keywords if word in text]


def inspect_link(link):
    """Return suspicious characteristics of a URL."""
    findings = []

    candidate = link
    if not candidate.startswith(("http://", "https://")):
        candidate = "http://" + candidate

    try:
        host = urlparse(candidate).hostname or ""
        host = host.lower().rstrip(".")

        if not host:
            return findings

        if host in SHORTENERS:
            findings.append("URL shortening service")

        if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host):
            findings.append("IP address used as website")

        if any(ord(char) > 127 for char in host):
            findings.append("Non-ASCII characters in domain")

        if host.count(".") >= 3:
            findings.append("Unusually long subdomain")

        tld = host.rsplit(".", 1)[-1]
        if tld in SUSPICIOUS_TLDS:
            findings.append("Uncommon domain extension")

        if host.count("-") >= 3:
            findings.append("Multiple hyphens in domain")

    except ValueError:
        findings.append("Malformed URL")

    return findings


class RuleDetector(Detector):
    name = "rules"

    def analyze(self, message):
        """Analyze SMS using predefined phishing indicators."""

        original_text = get_text(message)
        text = tr_fold(original_text)

        score = 0
        reasons = []

        # Urgency
        hits = contains_any(text, URGENCY_WORDS)
        if hits:
            score += 15
            reasons.append("Urgency language: " + ", ".join(hits))

        # Threats
        hits = contains_any(text, THREAT_WORDS)
        if hits:
            score += 25
            reasons.append("Threatening language: " + ", ".join(hits))

        # Fake prizes
        hits = contains_any(text, PRIZE_WORDS)
        if hits:
            score += 20
            reasons.append("Prize or gift lure: " + ", ".join(hits))

        # Money and payment requests
        hits = contains_any(text, MONEY_WORDS)
        if hits:
            score += 20
            reasons.append("Suspicious payment language: " + ", ".join(hits))

        # Parcel and delivery lures
        hits = contains_any(text, PARCEL_WORDS)
        if hits:
            score += 15
            reasons.append("Parcel or delivery language: " + ", ".join(hits))

        # Requests for sensitive information
        hits = contains_any(text, CREDENTIAL_WORDS)
        if hits:
            score += 30
            reasons.append("Sensitive information request: " + ", ".join(hits))

        # Call to action
        hits = contains_any(text, CALL_TO_ACTION_WORDS)
        if hits:
            score += 10
            reasons.append("Suspicious call to action: " + ", ".join(hits))

        # URL inspection
        links = find_links(original_text)

        if links:
            score += 15
            reasons.append("Message contains a URL")

            link_findings = set()

            for link in links:
                for finding in inspect_link(link):
                    link_findings.add(finding)

            if link_findings:
                score += 20
                reasons.append(
                    "Suspicious URL characteristics: "
                    + ", ".join(sorted(link_findings))
                )

        score = min(score, 100)

        if not reasons:
            reasons.append("No predefined suspicious patterns found.")

        return build_report(score, reasons, self.name)
