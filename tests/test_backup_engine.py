
import pytest

from app.backup_engine import (
    calculate_backup_score,
    recommend_backup_policy,
    evaluate_backup_policy,
)


def test_critical_data_gets_highest_score():
    score = calculate_backup_score(5, 10, 100)
    assert score == 1.0


def test_low_priority_data_gets_low_score():
    score = calculate_backup_score(1, 0, 0)
    assert score == 0.08


def test_critical_score_recommends_five_minute_interval():
    policy = recommend_backup_policy(0.90)
    assert policy["priority"] == "CRITICAL"
    assert policy["interval_minutes"] == 5


def test_low_score_recommends_daily_backup():
    policy = recommend_backup_policy(0.10)
    assert policy["priority"] == "MINIMAL"
    assert policy["interval_minutes"] == 1440


def test_invalid_importance_is_rejected():
    with pytest.raises(ValueError):
        calculate_backup_score(6, 2, 50)


def test_invalid_risk_score_is_rejected():
    with pytest.raises(ValueError):
        calculate_backup_score(3, 2, 120)


def test_negative_change_frequency_is_rejected():
    with pytest.raises(ValueError):
        calculate_backup_score(3, -1, 50)


def test_missing_metadata_is_rejected():
    with pytest.raises(ValueError):
        evaluate_backup_policy({"file_id": "FILE-001"})


def test_complete_metadata_returns_recommendation():
    metadata = {
        "file_id": "FILE-002",
        "file_path": "data/customer_records.csv",
        "importance": 5,
        "changes_per_day": 8,
        "cloud_name": "Cloud A",
        "risk_score": 85,
    }

    result = evaluate_backup_policy(metadata)

    assert result["file_id"] == "FILE-002"
    assert result["priority"] == "CRITICAL"
    assert result["interval_minutes"] == 5
    assert "evaluated_at" in result
