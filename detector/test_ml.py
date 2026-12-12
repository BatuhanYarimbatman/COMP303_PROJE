# Amaç: Makine öğrenmesi tabanlı SMS dedektörünü farklı örneklerle test eder | Şule |
# Sebep: Modelin spam ve normal mesajları sınıflandırma başarısını ölçmek.

from detector.ml import MLDetector

detector = MLDetector()

# 1 = Spam, 0 = Normal
test_messages = [
    ("Tebrikler! Büyük ödül kazandınız. Hemen tıklayın!", 1),
    ("Ücretsiz hediye kazandınız, almak için bağlantıya girin.", 1),
    ("Banka hesabınız askıya alındı. Şifrenizi doğrulayın.", 1),
    ("Kargonuz teslim edilemedi. Adresinizi güncelleyin: https://bit.ly/example", 1),
    ("PTT ödemenizi tamamlayın: https://ptt-odeme.net", 1),
    ("Sayın müşterimiz, faturanızın son ödeme tarihi yarındır.", 0),
    ("Merhaba, yarın saat 10'da görüşelim.", 0),
    ("Toplantımız saat 14.00'te başlayacaktır.", 0),
    ("Siparişiniz başarıyla teslim edilmiştir. İyi günler.", 0),
    ("Ders notlarını sana akşam göndereceğim.", 0),
     # Legal and court-related scam messages
    ("Adınıza açılmış bir dava dosyası bulunmaktadır. Detaylar için hemen bağlantıya tıklayın.", 1),
    ("Hakkınızda icra takibi başlatılmıştır. Dosyanızı incelemek için giriş yapın.", 1),
    ("Son uyarı! Yasal işlem başlatılmadan önce ödemenizi tamamlayın.", 1),
    ("Mahkeme duruşmanızın tarihi 15 Ocak olarak belirlenmiştir.", 0),
    ("Hukuk bürosundan randevunuz için bilgilendirme mesajıdır.", 0)
]

true_labels = []
predicted_labels = []

print("MACHINE LEARNING TEST RESULTS")
print("=" * 60)

for message, expected in test_messages:
    result = detector.analyze(message)
    predicted = 1 if result.score >= 50 else 0

    true_labels.append(expected)
    predicted_labels.append(predicted)

    expected_text = "SPAM" if expected == 1 else "NORMAL"
    predicted_text = "SPAM" if predicted == 1 else "NORMAL"
    status = "CORRECT" if expected == predicted else "INCORRECT"

    print("\nMessage:", message)
    print("Spam probability:", result.score)
    print("Expected:", expected_text)
    print("Predicted:", predicted_text)
    print("Result:", status)

# Confusion matrix hesaplama
tn = sum(1 for a, p in zip(true_labels, predicted_labels) if a == 0 and p == 0)
fp = sum(1 for a, p in zip(true_labels, predicted_labels) if a == 0 and p == 1)
fn = sum(1 for a, p in zip(true_labels, predicted_labels) if a == 1 and p == 0)
tp = sum(1 for a, p in zip(true_labels, predicted_labels) if a == 1 and p == 1)

total = len(true_labels)
accuracy = (tp + tn) / total
precision = tp / (tp + fp) if tp + fp else 0
recall = tp / (tp + fn) if tp + fn else 0
f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0

print("\n" + "=" * 60)
print("CONFUSION MATRIX")
print("                 Predicted Normal | Predicted Spam")
print("Actual Normal:       ", tn, "        |", fp)
print("Actual Spam:         ", fn, "        |", tp)

print("\nTEST METRICS")
print(f"Accuracy:  {accuracy * 100:.2f}%")
print(f"Precision: {precision * 100:.2f}%")
print(f"Recall:    {recall * 100:.2f}%")
print(f"F1 Score:  {f1 * 100:.2f}%")
