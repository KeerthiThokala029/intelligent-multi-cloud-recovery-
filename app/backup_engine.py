
from datetime import datetime, timezone
import math


def calculate_backup_score(
    importance: int,
    changes_per_day: float,
    risk_score: float,
) -> float:
    """Calculate backup priority from importance, change frequency, and cloud risk."""

    if isinstance(importance, bool) or not isinstance(importance, int):
        raise ValueError("Importance must be an integer from 1 to 5.")

    if not 1 <= importance <= 5:
        raise ValueError("Importance must be between 1 and 5.")

    if isinstance(changes_per_day, bool) or not isinstance(
        changes_per_day, (int, float)
    ):
        raise ValueError("Changes per day must be a number.")

    if not math.isfinite(changes_per_day) or changes_per_day < 0:
        raise ValueError("Changes per day must be finite and non-negative.")

    if isinstance(risk_score, bool) or not isinstance(
        risk_score, (int, float)
    ):
        raise ValueError("Risk score must be a number.")

    if not math.isfinite(risk_score) or not 0 <= risk_score <= 100:
        raise ValueError("Risk score must be between 0 and 100.")

    importance_factor = importance / 5
    change_factor = min(changes_per_day / 10, 1)
    risk_factor = risk_score / 100

    score = (
        0.40 * importance_factor
        + 0.35 * change_factor
        + 0.25 * risk_factor
    )

    return round(score, 4)


def recommend_backup_policy(score: float) -> dict:
    """Recommend a backup priority and interval."""

    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise ValueError("Score must be a number.")

    if not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError("Score must be between 0 and 1.")

    if score >= 0.80:
        priority = "CRITICAL"
        interval_minutes = 5
    elif score >= 0.60:
        priority = "HIGH"
        interval_minutes = 15
    elif score >= 0.40:
        priority = "MEDIUM"
        interval_minutes = 60
    elif score >= 0.20:
        priority = "LOW"
        interval_minutes = 360
    else:
        priority = "MINIMAL"
        interval_minutes = 1440

    return {
        "backup_score": round(score, 4),
        "priority": priority,
        "interval_minutes": interval_minutes,
        "interval_hours": interval_minutes / 60,
    }


def evaluate_backup_policy(metadata: dict) -> dict:
    """Evaluate a file's backup policy without copying the file yet."""

    required_fields = {
        "file_id",
        "file_path",
        "importance",
        "changes_per_day",
        "cloud_name",
        "risk_score",
    }

    if not isinstance(metadata, dict):
        raise ValueError("Metadata must be a dictionary.")

    missing_fields = required_fields - metadata.keys()

    if missing_fields:
        raise ValueError(
            f"Missing metadata fields: {', '.join(sorted(missing_fields))}"
        )

    for field in ("file_id", "file_path", "cloud_name"):
        if not isinstance(metadata[field], str) or not metadata[field].strip():
            raise ValueError(f"{field} must be a non-empty string.")

    score = calculate_backup_score(
        importance=metadata["importance"],
        changes_per_day=metadata["changes_per_day"],
        risk_score=metadata["risk_score"],
    )

    policy = recommend_backup_policy(score)

    return {
        "file_id": metadata["file_id"],
        "file_path": metadata["file_path"],
        "cloud_name": metadata["cloud_name"],
        **policy,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }


if __name__ == "__main__":
    sample_file = {
        "file_id": "FILE-001",
        "file_path": "data/important_report.txt",
        "importance": 5,
        "changes_per_day": 8,
        "cloud_name": "Cloud A",
        "risk_score": 85,
    }

    result = evaluate_backup_policy(sample_file)

    print("\n=== Frequency-Based Backup Recommendation ===")
    for key, value in result.items():
        print(f"{key}: {value}")
