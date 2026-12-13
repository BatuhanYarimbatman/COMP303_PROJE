# Amaç: Parquet veri setlerini CSV formatına dönüştürür | Şule |
# Sebep: SMS verilerini model eğitimi için hazırlamak.
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

train = pd.read_parquet(
    DATA_DIR / "train-00000-of-00001-59e75adfecabf4d4.parquet"
)

validation = pd.read_parquet(
    DATA_DIR / "validation-00000-of-00001-806ae48564fe3c4c.parquet"
)

# Combine training and validation data
data = pd.concat([train, validation], ignore_index=True)

# Save as CSV
output_path = DATA_DIR / "turkish_sms.csv"
data.to_csv(output_path, index=False, encoding="utf-8-sig")

print("Conversion completed!")
print("Total SMS records:", len(data))
print("Columns:", list(data.columns))
print("Saved to:", output_path)
print("Label distribution:")
print(data["label"].value_counts())
