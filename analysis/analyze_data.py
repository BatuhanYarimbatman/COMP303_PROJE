# Amaç: SMS veri setini analiz eder ve istatistiksel grafikler oluşturur | Şule |
# Sebep: Veri dağılımını ve mesaj özelliklerini incelemek.

from pathlib import Path

import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


# Project paths
ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "turkish_sms.csv"
FIGURES_DIR = ROOT / "analysis" / "figures"

FIGURES_DIR.mkdir(parents=True, exist_ok=True)


def analyze_data():
    """Analyze the SMS dataset and save charts."""

    df = pd.read_csv(DATA_PATH)

    # Clean missing values
    df = df.dropna(subset=["text", "label"]).copy()

    # Calculate SMS length
    df["text"] = df["text"].astype(str)
    df["sms_length"] = df["text"].str.len()
    df["label"] = df["label"].astype(str).str.lower()

    print("DATASET SUMMARY")
    print("-------------------------")
    print("Total messages:", len(df))
    print("\nLabel distribution:")
    print(df["label"].value_counts())

    print("\nSMS length statistics:")
    print(df["sms_length"].describe())

    # Chart 1: Message distribution
    plt.figure(figsize=(7, 5))
    df["label"].value_counts().plot(
        kind="bar",
        title="SMS Message Distribution"
    )
    plt.xlabel("Message Type")
    plt.ylabel("Number of Messages")
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "message_distribution.png")
    plt.close()

    # Chart 2: SMS length distribution
    plt.figure(figsize=(8, 5))

    for label in df["label"].unique():
        df[df["label"] == label]["sms_length"].plot(
            kind="hist",
            bins=30,
            alpha=0.5,
            label=label
        )

    plt.title("SMS Length Distribution")
    plt.xlabel("Message Length (characters)")
    plt.ylabel("Frequency")
    plt.legend()
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "sms_length_distribution.png")
    plt.close()

    # Chart 3: Average SMS length
    average_lengths = df.groupby("label")["sms_length"].mean()

    plt.figure(figsize=(7, 5))
    average_lengths.plot(
        kind="bar",
        title="Average SMS Length by Message Type"
    )
    plt.xlabel("Message Type")
    plt.ylabel("Average Characters")
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "average_sms_length.png")
    plt.close()

    print("\nAnalysis completed!")
    print("Charts saved to:", FIGURES_DIR)


if __name__ == "__main__":
    analyze_data()
