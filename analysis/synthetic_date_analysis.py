
import os
import pandas as pd
import matplotlib.pyplot as plt

# Project paths
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(ROOT, "data", "turkish_sms.csv")
OUTPUT_DIR = os.path.join(ROOT, "analysis", "figures")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Load original dataset
df = pd.read_csv(DATA_PATH)

# Create reproducible synthetic dates
# These dates are for testing only, not real SMS timestamps.
rng = pd.Series(range(len(df))).sample(frac=1, random_state=42).index
dates = pd.date_range("2025-01-01", "2025-12-31", periods=len(df))

df["synthetic_date"] = pd.NaT
df.loc[rng, "synthetic_date"] = dates

# Monthly spam and legitimate message counts
df["month"] = df["synthetic_date"].dt.to_period("M")
monthly = pd.crosstab(df["month"], df["label"])

monthly.plot(kind="line", marker="o", figsize=(10, 5))

plt.title("Monthly SMS Distribution (Synthetic Dates)")
plt.xlabel("Month")
plt.ylabel("Number of Messages")
plt.xticks(rotation=45)
plt.tight_layout()

output = os.path.join(OUTPUT_DIR, "8_synthetic_date_trend.png")
plt.savefig(output, dpi=150)
plt.close()

print("Synthetic date analysis completed.")
print("Messages:", len(df))
print("Date range:", df["synthetic_date"].min(), "-", df["synthetic_date"].max())
print("Chart saved:", output)
print(monthly)
