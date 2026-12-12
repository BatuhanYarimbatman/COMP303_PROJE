# Amaç: Makine öğrenmesi tabanlı SMS dedektörünü oluşturur | Şule |
# Sebep: Eğitilmiş model kullanarak spam mesajları tespit etmek.

import pickle
import re
from pathlib import Path

import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB

from detector.base import Detector
from detector._compat import build_report, get_text, tr_lower


# Project paths
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODEL_PATH = DATA_DIR / "model.pkl"

TRAIN_CSV = DATA_DIR / "turkish_sms.csv"
EXTRA_CSV = DATA_DIR / "own_sms.csv"



def normalize_text(text):
    """Normalize Turkish SMS text before training and prediction."""
    text = tr_lower(str(text))

    # Detect suspicious URL patterns before replacing links.
    if re.search(r"bit\.ly|tinyurl|t\.co|is\.gd|cutt\.ly", text):
        text = re.sub(
            r"bit\.ly|tinyurl|t\.co|is\.gd|cutt\.ly",
            " suspiciouslink ",
            text
        )

    # Keep URL information instead of treating all links equally.
    text = re.sub(r"https?://\S+|www\.\S+", " urltoken ", text)

    # Normalize numbers and whitespace.
    text = re.sub(r"\d+", " numtoken ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()

def build_pipeline(analyzer="word", ngram_range=(1, 2), alpha=0.5):
    """Create the TF-IDF and Naive Bayes pipeline."""
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            preprocessor=normalize_text,
            analyzer=analyzer,
            ngram_range=ngram_range,
            sublinear_tf=True
        )),
        ("classifier", MultinomialNB(alpha=alpha))
    ])


def load_dataset():
    """Load SMS messages and labels from CSV files."""
    files = [TRAIN_CSV, EXTRA_CSV]
    texts = []
    labels = []

    spam_labels = {
        "spam", "1", "1.0", "true",
        "dolandirici", "dolandırıcı", "smishing"
    }

    legitimate_labels = {
        "ham", "normal", "0", "0.0",
        "false", "legit", "legitimate", "mesaj"
    }

    for file_path in files:
        if not file_path.exists():
            continue

        df = pd.read_csv(file_path)

        if "text" not in df.columns or "label" not in df.columns:
            raise ValueError(
                f"{file_path.name} must contain 'text' and 'label' columns."
            )

        df = df.dropna(subset=["text", "label"])

        for _, row in df.iterrows():
            text = str(row["text"]).strip()
            label = str(row["label"]).strip().lower()

            if not text:
                continue

            if label in spam_labels:
                texts.append(text)
                labels.append(1)
            elif label in legitimate_labels:
                texts.append(text)
                labels.append(0)

    if not texts:
        raise ValueError("No valid SMS data was found.")

    # Remove duplicate messages
    unique_data = {}

    for text, label in zip(texts, labels):
        unique_data[text] = label

    texts = list(unique_data.keys())
    labels = list(unique_data.values())

    return texts, labels


class MLDetector(Detector):
    name = "ml"

    def __init__(self, model_path=MODEL_PATH):
        self.model_path = Path(model_path)
        self.model = None
        self.error = None

        self.load_model()

    def load_model(self):
        """Load the trained model from disk."""
        try:
            with open(self.model_path, "rb") as file:
                self.model = pickle.load(file)
        except FileNotFoundError:
            self.error = "Trained ML model not found. Train the model first."
        except Exception as error:
            self.error = str(error)

    def analyze(self, message):
        """Calculate the spam probability of an SMS."""
        text = get_text(message)

        if not text.strip():
            return build_report(
                0, ["Empty message."], self.name
            )

        if self.model is None:
            return build_report(
                0, [f"ML model unavailable: {self.error}"], self.name
            )

        try:
            probabilities = self.model.predict_proba([text])[0]
            spam_index = list(self.model.classes_).index(1)
            score = probabilities[spam_index] * 100

            reasons = [
                f"ML model spam probability: {score:.1f}%"
            ]

            return build_report(score, reasons, self.name)

        except Exception as error:
            return build_report(
                0, [f"ML prediction failed: {error}"], self.name
            )
