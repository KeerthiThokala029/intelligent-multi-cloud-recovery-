
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
MODELS_DIR = PROJECT_ROOT / "models"

TRAINING_FILE = DATA_DIR / "failure_training.csv"
MODEL_FILE = MODELS_DIR / "failure_prediction_model.joblib"

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "storage_usage",
    "network_usage",
    "response_time_ms",
]

TARGET = "failure_label"


def generate_training_dataset(
    samples_per_class: int = 1000,
    random_state: int = 42,
) -> pd.DataFrame:
    """Generate labelled synthetic cloud metrics for model training.

    Labels:
    0 = normal simulated conditions
    1 = elevated-load / warning conditions
    2 = severe degraded conditions

    These are simulated labels, not real-world failure observations.
    """

    if samples_per_class < 10:
        raise ValueError("Use at least 10 samples per class.")

    rng = np.random.default_rng(random_state)
    records = []

    scenarios = {
        0: {
            "cpu": (10, 65),
            "memory": (15, 68),
            "storage": (10, 75),
            "network": (10, 65),
            "response": (30, 220),
        },
        1: {
            "cpu": (60, 90),
            "memory": (65, 92),
            "storage": (50, 90),
            "network": (60, 92),
            "response": (180, 800),
        },
        2: {
            "cpu": (85, 100),
            "memory": (85, 100),
            "storage": (80, 100),
            "network": (80, 100),
            "response": (600, 2000),
        },
    }

    for label, limits in scenarios.items():
        for _ in range(samples_per_class):
            records.append(
                {
                    "cpu_usage": rng.uniform(*limits["cpu"]),
                    "memory_usage": rng.uniform(*limits["memory"]),
                    "storage_usage": rng.uniform(*limits["storage"]),
                    "network_usage": rng.uniform(*limits["network"]),
                    "response_time_ms": rng.uniform(*limits["response"]),
                    "failure_label": label,
                }
            )

    dataset = pd.DataFrame(records)
    dataset = dataset.sample(
        frac=1,
        random_state=random_state,
    ).reset_index(drop=True)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(TRAINING_FILE, index=False)

    return dataset


def train_failure_model(
    dataset: pd.DataFrame | None = None,
    random_state: int = 42,
) -> dict:
    """Train and evaluate a Random Forest classification model."""

    if dataset is None:
        if TRAINING_FILE.exists():
            dataset = pd.read_csv(TRAINING_FILE)
        else:
            dataset = generate_training_dataset()

    required_columns = FEATURES + [TARGET]
    missing = set(required_columns) - set(dataset.columns)

    if missing:
        raise ValueError(
            f"Training dataset is missing columns: {sorted(missing)}"
        )

    if dataset[required_columns].isnull().any().any():
        raise ValueError(
            "Training dataset contains missing values. "
            "Please clean the dataset before training."
        )

    X = dataset[FEATURES]
    y = dataset[TARGET]

    if y.nunique() < 2:
        raise ValueError("Training requires at least two classes.")

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=random_state,
        stratify=y,
    )

    model = make_pipeline(
        SimpleImputer(strategy="median"),
        RandomForestClassifier(
            n_estimators=200,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
        ),
    )

    model.fit(X_train, y_train)
    predictions = model.predict(X_test)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_FILE)

    return {
        "model": model,
        "accuracy": float(accuracy_score(y_test, predictions)),
        "classification_report": classification_report(
            y_test,
            predictions,
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": confusion_matrix(
            y_test,
            predictions,
        ).tolist(),
        "training_samples": len(X_train),
        "testing_samples": len(X_test),
        "model_path": str(MODEL_FILE),
    }


def predict_cloud_condition(metrics: dict) -> dict:
    """Predict a cloud condition and provide a model-based risk score."""

    if not MODEL_FILE.exists():
        raise FileNotFoundError(
            "Trained model not found. Train the model first by running "
            "'python -m app.failure_prediction'."
        )

    missing = set(FEATURES) - set(metrics.keys())

    if missing:
        raise ValueError(
            f"Cloud metrics are missing: {sorted(missing)}"
        )

    values = {}

    for feature in FEATURES:
        try:
            value = float(metrics[feature])
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"{feature} must be a numeric value."
            ) from exc

        if not np.isfinite(value):
            raise ValueError(f"{feature} must be finite.")

        values[feature] = value

    for feature in FEATURES[:4]:
        if not 0 <= values[feature] <= 100:
            raise ValueError(f"{feature} must be between 0 and 100.")

    if values["response_time_ms"] < 0:
        raise ValueError("Response time cannot be negative.")

    model = joblib.load(MODEL_FILE)
    input_data = pd.DataFrame([values], columns=FEATURES)

    predicted_label = int(model.predict(input_data)[0])
    probabilities = model.predict_proba(input_data)[0]
    classes = list(model.classes_)

    # A score from 0 to 100 based on the model's predicted class.
    # This is a simulated-condition risk index, not a calibrated
    # probability that a real cloud will fail.
    risk_score = round(
        sum(
            float(probability) * (int(label) / 2) * 100
            for label, probability in zip(classes, probabilities)
        ),
        2,
    )

    condition_names = {
        0: "NORMAL",
        1: "ELEVATED_RISK",
        2: "SEVERE_RISK",
    }

    return {
        "predicted_label": predicted_label,
        "predicted_condition": condition_names.get(
            predicted_label,
            "UNKNOWN",
        ),
        "risk_score": risk_score,
        "class_probabilities": {
            condition_names.get(int(label), str(label)): round(
                float(probability), 4
            )
            for label, probability in zip(classes, probabilities)
        },
    }


def main():
    print("Generating synthetic cloud training data...")
    dataset = generate_training_dataset()

    print(f"Training dataset saved to: {TRAINING_FILE}")
    print(f"Dataset size: {len(dataset)} records")

    print("\nTraining Random Forest model...")
    results = train_failure_model(dataset)

    print(f"Accuracy: {results['accuracy']:.4f}")
    print(f"Training samples: {results['training_samples']}")
    print(f"Testing samples: {results['testing_samples']}")
    print("\nClassification report:")

    report = results["classification_report"]

    for label in ("0", "1", "2"):
        if label in report:
            print(
                f"Class {label}: "
                f"precision={report[label]['precision']:.3f}, "
                f"recall={report[label]['recall']:.3f}, "
                f"F1={report[label]['f1-score']:.3f}"
            )

    print("\nConfusion matrix:")
    print(results["confusion_matrix"])

    print(f"\nModel saved to: {results['model_path']}")

    sample = {
        "cpu_usage": 95,
        "memory_usage": 94,
        "storage_usage": 92,
        "network_usage": 90,
        "response_time_ms": 1200,
    }

    print("\nTesting prediction on a simulated degraded cloud...")
    print(predict_cloud_condition(sample))


if __name__ == "__main__":
    main()
