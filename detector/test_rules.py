# Amaç: Kural tabanlı SMS dedektörünü farklı örneklerle test eder | Şule |
# Sebep: Şüpheli mesaj kalıplarının tespit edilip edilmediğini kontrol etmek.

from detector.rules import RuleDetector

detector = RuleDetector()

test_messages = [
    ("Tebrikler! Ödül kazandınız. Hemen tıklayın!", True),
    ("Kargonuz teslim edilemedi. Adresinizi doğrulayın: https://bit.ly/example", True),
    ("Banka hesabınız askıya alındı. Şifrenizi hemen doğrulayın.", True),
    ("e-Devlet hesabınız askıya alındı. Giriş yapın.", True),
    ("Sayın müşterimiz, faturanızın son ödeme tarihi yarındır.", False),
    ("Merhaba, yarın saat 10'da görüşelim.", False),
    ("Toplantımız saat 14.00'te başlayacaktır.", False),
    ("Ders notlarını sana akşam göndereceğim.", False),
    ("Kargonuz teslim edilemedi. Ödeme için ptt-odeme.net adresine girin.", True),
    # Legal and court-related scam messages
    ("Adınıza açılmış bir dava dosyası bulunmaktadır. Detaylar için hemen bağlantıya tıklayın.", True),
    ("Hakkınızda icra takibi başlatılmıştır. Dosyanızı incelemek için giriş yapın.", True),
    ("Son uyarı! Yasal işlem başlatılmadan önce ödemenizi tamamlayın.", True),
    ("Mahkeme duruşmanızın tarihi 15 Ocak olarak belirlenmiştir.", False),
    ("Hukuk bürosundan randevunuz için bilgilendirme mesajıdır.", False),
]

correct = 0

print("RULE-BASED DETECTOR TEST RESULTS")
print("=" * 60)

for message, expected_suspicious in test_messages:
    result = detector.analyze(message)

    # Bu testte herhangi bir kural tetiklenmesi şüpheli olarak değerlendirilir.
    detected = result.score > 0
    status = "CORRECT" if detected == expected_suspicious else "INCORRECT"

    if detected == expected_suspicious:
        correct += 1

    print("\nMessage:", message)
    print("Score:", result.score)
    print("Expected suspicious:", expected_suspicious)
    print("Detected suspicious:", detected)
    print("Result:", status)
    print("Reasons:", result.reasons)

print("\n" + "=" * 60)
print("RULE DETECTOR TEST SUMMARY")
print("Total messages:", len(test_messages))
print("Correct predictions:", correct)
print("Incorrect predictions:", len(test_messages) - correct)
print(f"Accuracy: {correct / len(test_messages) * 100:.2f}%")
