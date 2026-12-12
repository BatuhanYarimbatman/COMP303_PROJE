# Amaç: SMS sınıflandırma modelini eğitir ve değerlendirir | Şule |
# Sebep: ML dedektörünün kullanacağı modeli oluşturup kaydetmek.

import json
import pickle
from pathlib import Path

from detector.ml import (
    DATA_DIR,
    MODEL_PATH,
    ROOT,
    build_pipeline,
    load_dataset,
)


# Different model configurations to compare
CONFIGS = [
    {
        "analyzer": "word",
        "ngram_range": (1, 2),
        "alpha": 0.5,
    },
    {
        "analyzer": "word",
        "ngram_range": (1, 2),
        "alpha": 0.1,
    },
    {
        "analyzer": "char_wb",
        "ngram_range": (2, 5),
        "alpha": 0.5,
    },
]


def train_and_save(quiet=False):
    """Train models, evaluate them, and save the best model."""

    from sklearn.model_selection import train_test_split, cross_val_score
    from sklearn.metrics import (
        accuracy_score,
        precision_score,
        recall_score,
        f1_score,
        confusion_matrix,
    )

    # Load dataset
    X, y = load_dataset()

    if len(X) < 10:
        raise ValueError("Not enough SMS records for model training.")

    if len(set(y)) < 2:
        raise ValueError("Dataset must contain both spam and legitimate messages.")

    if not quiet:
        print(f"Total SMS records: {len(X)}")
        print(f"Spam messages: {sum(y)}")
        print(f"Legitimate messages: {len(y) - sum(y)}")

    # Split dataset into training and testing sets
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y,
    )

    # Compare configurations using cross-validation
    best_config = None
    best_cv_f1 = -1

    for config in CONFIGS:
        pipeline = build_pipeline(**config)

        scores = cross_val_score(
            pipeline,
            X_train,
            y_train,
            cv=5,
            scoring="f1",
        )

        mean_f1 = scores.mean()

        if not quiet:
            print(f"Configuration: {config}")
            print(f"Cross-validation F1: {mean_f1:.4f}")

        if mean_f1 > best_cv_f1:
            best_cv_f1 = mean_f1
            best_config = config

    # Train the best configuration on the training set
    best_pipeline = build_pipeline(**best_config)
    best_pipeline.fit(X_train, y_train)

    # Evaluate on the unseen test set
    predictions = best_pipeline.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)
    precision = precision_score(y_test, predictions, zero_division=0)
    recall = recall_score(y_test, predictions, zero_division=0)
    f1 = f1_score(y_test, predictions, zero_division=0)

    matrix = confusion_matrix(
        y_test,
        predictions,
        labels=[0, 1],
    )

    # Save evaluation metrics
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    metrics = {
        "n_total": len(X),
        "n_spam": sum(y),
        "best_config": best_config,
        "cv_f1": float(best_cv_f1),
        "test_accuracy": float(accuracy),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "confusion_matrix": matrix.tolist(),
    }

    metrics_path = DATA_DIR / "metrics.json"

    with open(metrics_path, "w", encoding="utf-8") as file:
        json.dump(metrics, file, ensure_ascii=False, indent=4)

    # Create confusion matrix visualization
    try:
        import matplotlib
        matplotlib.use("Agg")

        import matplotlib.pyplot as plt
        from sklearn.metrics import ConfusionMatrixDisplay

        figures_dir = ROOT / "analysis" / "figures"
        figures_dir.mkdir(parents=True, exist_ok=True)

        display = ConfusionMatrixDisplay(
            confusion_matrix=matrix,
            display_labels=["Legitimate", "Spam"],
        )

        display.plot(cmap="Blues", values_format="d")
        plt.title("SMS Spam Detection - Confusion Matrix")
        plt.tight_layout()

        plt.savefig(figures_dir / "confusion_matrix.png", dpi=150)
        plt.close()

    except Exception as error:
        if not quiet:
            print(f"Could not create confusion matrix plot: {error}")

    # Retrain the selected model using the complete dataset
    final_pipeline = build_pipeline(**best_config)
    final_pipeline.fit(X, y)

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(MODEL_PATH, "wb") as file:
        pickle.dump(final_pipeline, file)

    if not quiet:
        print("\nTraining completed!")
        print(f"Accuracy: {accuracy:.4f}")
        print(f"Precision: {precision:.4f}")
        print(f"Recall: {recall:.4f}")
        print(f"F1 Score: {f1:.4f}")
        print(f"Model saved to: {MODEL_PATH}")
        print(f"Metrics saved to: {metrics_path}")

    return metrics


if __name__ == "__main__":
    train_and_save()
