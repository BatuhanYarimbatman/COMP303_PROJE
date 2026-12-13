# Amaç: Tüm SMS dedektörlerinin birlikte çalışmasını test eder | Şule |
# Sebep: ML, Rules ve USOM sistemlerinin entegrasyonunu doğrulamak.
import os
import sys

sys.path.append(
    os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )
)
from server import server

test_messages = [
    "Tebrikler! 10000 TL ödül kazandınız. Hemen tıklayın!",
    "Sayın müşterimiz, faturanızın son ödeme tarihi yarındır.",
    "Kargonuz teslim edilemedi. Adresinizi doğrulayın: https://bit.ly/example",
    "PTT kargo bildirimi: Ödemenizi tamamlayın https://ptt-odeme.net",
    "e-Devlet hesabınız askıya alındı. https://edevlet-iade.org adresinden giriş yapın."
]

for message in test_messages:
    print("\n" + "=" * 60)
    print("MESSAGE:", message)

    result = server.skor_hesapla(message)

    print("FINAL SCORE:", result["score"])
    print("RISK LEVEL:", result["level"])
    print("REASONS:", result["reasons"])
    print("WARNINGS:", result["warnings"])

    print("\nDETECTOR DETAILS:")
    for detail in result["details"]:
        print(detail)

