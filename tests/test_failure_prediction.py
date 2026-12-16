
import pytest

from app.failure_prediction import (
    FEATURES,
    generate_training_dataset,
    predict_cloud_condition,
    train_failure_model,
)


def test_training_dataset_has_expected_size():
    dataset = generate_training_dataset(
        samples_per_class=100,
        random_state=42,
    )

    assert len(dataset) == 300
    assert set(FEATURES + ["failure_label"]).issubset(
        dataset.columns
    )
    assert set(dataset["failure_label"].unique()) == {0, 1, 2}


def test_model_trains_and_evaluates():
    dataset = generate_training_dataset(
        samples_per_class=100,
        random_state=42,
    )

    results = train_failure_model(
        dataset=dataset,
        random_state=42,
    )

    assert 0 <= results["accuracy"] <= 1
    assert results["training_samples"] == 240
    assert results["testing_samples"] == 60
    assert len(results["confusion_matrix"]) == 3


def test_model_predicts_degraded_cloud():
    # Ensure the model file exists by training it first.
    dataset = generate_training_dataset(
        samples_per_class=100,
        random_state=42,
    )
    train_failure_model(dataset=dataset)

    metrics = {
        "cpu_usage": 98,
        "memory_usage": 98,
        "storage_usage": 95,
        "network_usage": 96,
        "response_time_ms": 1500,
    }

    result = predict_cloud_condition(metrics)

    assert result["predicted_condition"] == "SEVERE_RISK"
    assert 0 <= result["risk_score"] <= 100


def test_missing_metric_is_rejected():
    metrics = {
        "cpu_usage": 95,
        "memory_usage": 94,
    }

    with pytest.raises(ValueError, match="missing"):
        predict_cloud_condition(metrics)


def test_out_of_range_metric_is_rejected():
    # Train a model before requesting a prediction.
    dataset = generate_training_dataset(
        samples_per_class=100,
        random_state=42,
    )
    train_failure_model(dataset=dataset)

    metrics = {
        "cpu_usage": 150,
        "memory_usage": 90,
        "storage_usage": 90,
        "network_usage": 90,
        "response_time_ms": 1000,
    }

    with pytest.raises(ValueError, match="between 0 and 100"):
        predict_cloud_condition(metrics)
