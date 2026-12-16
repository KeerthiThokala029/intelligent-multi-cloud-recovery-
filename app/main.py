
"""Orchestrate the intelligent multi-cloud backup workflow."""

import argparse
from datetime import datetime, timezone
from pathlib import Path

from app.monitoring import run_monitoring_cycle
from app.failure_prediction import (
    predict_cloud_condition,
    train_failure_model,
)
from app.backup_engine import evaluate_backup_policy
from app.storage_router import write_to_cloud as _write_to_cloud
from app.synchronization import synchronize_backup
from app.failover import perform_failover


PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = PROJECT_ROOT / "models" / "failure_prediction_model.joblib"
DEFAULT_FILE = PROJECT_ROOT / "data" / "sample_important_data.txt"
RECOVERY_DIR = PROJECT_ROOT / "data" / "recovered"

MAX_BACKUP_DESTINATION_RISK = 80.0
SAFE_CONDITIONS = {"NORMAL", "ELEVATED_RISK"}


def create_backup(source_path, cloud_name, file_id=None):
    """Create a backup through the storage router."""
    return _write_to_cloud(
        source_path=source_path,
        cloud_name=cloud_name,
        file_id=file_id,
    )


def ensure_model_exists():
    """Train the prediction model if it has not been saved yet."""
    if not MODEL_PATH.is_file():
        print("Training the failure prediction model...")
        train_failure_model()

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Failure prediction model was not saved at {MODEL_PATH}"
        )


def get_cloud_name(metrics, index):
    """Return the cloud name recorded in its metrics."""
    return metrics.get("cloud_name") or metrics.get(
        "cloud", f"Cloud {'AB'[index]}"
    )


def get_prediction_condition(prediction):
    """Normalize the predicted condition from a model result."""
    condition = prediction.get(
        "predicted_condition",
        prediction.get("predicted_label", "UNKNOWN"),
    )
    return str(condition).strip().upper()


def select_backup_destination(cloud_results):
    """Select the lowest-risk eligible cloud, or None if none is safe."""
    eligible_clouds = [
        cloud
        for cloud in cloud_results
        if cloud["condition"] in SAFE_CONDITIONS
        and cloud["risk_score"] < MAX_BACKUP_DESTINATION_RISK
    ]

    if not eligible_clouds:
        return None

    return min(eligible_clouds, key=lambda cloud: cloud["risk_score"])


def get_other_cloud(cloud_name, cloud_results):
    """Find the other monitored cloud."""
    for cloud in cloud_results:
        if cloud["cloud_name"] != cloud_name:
            return cloud
    return None


def get_cloud_by_name(cloud_name, cloud_results):
    """Find a monitored cloud by its configured name."""
    for cloud in cloud_results:
        if cloud["cloud_name"] == cloud_name:
            return cloud
    return None


def is_cloud_safe(cloud):
    """Check whether a cloud is eligible for backup or recovery."""
    return (
        cloud is not None
        and cloud["condition"] in SAFE_CONDITIONS
        and cloud["risk_score"] < MAX_BACKUP_DESTINATION_RISK
    )


def create_recovery_path(source):
    """Create a unique recovery destination path."""
    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    RECOVERY_DIR.mkdir(parents=True, exist_ok=True)

    return RECOVERY_DIR / (
        f"{source.stem}_{timestamp}{source.suffix}"
    )


def run_system(
    scenario="normal",
    file_path=None,
    importance=5,
    changes_per_day=10,
    file_id="important-file",
    simulate_failover=False,
):
    """Monitor, predict, back up, synchronize, and recover."""

    print("\n" + "=" * 65)
    print(" INTELLIGENT MULTI-CLOUD DATA RECOVERY SYSTEM")
    print("=" * 65)

    ensure_model_exists()

    # 1. Collect cloud metrics.
    print("\n[1/6] Collecting cloud metrics...")

    cloud_metrics = run_monitoring_cycle(
        scenario=scenario,
        save_to_csv=True,
    )

    if not cloud_metrics:
        raise RuntimeError("Monitoring returned no cloud metrics.")

    # 2. Predict risk for each cloud.
    print("\n[2/6] Predicting cloud failure risk...")

    cloud_results = []

    for index, metrics in enumerate(cloud_metrics):
        cloud_name = get_cloud_name(metrics, index)
        prediction = predict_cloud_condition(metrics)

        risk_score = float(prediction["risk_score"])

        if not 0 <= risk_score <= 100:
            raise ValueError(
                f"Invalid risk score for {cloud_name}: {risk_score}"
            )

        condition = get_prediction_condition(prediction)

        result = {
            "cloud_name": cloud_name,
            "risk_score": risk_score,
            "condition": condition,
            "prediction": prediction,
        }

        cloud_results.append(result)

        print(f"\n{cloud_name}")
        print(f"  Predicted condition: {condition}")
        print(f"  Risk score: {risk_score:.2f}/100")

    highest_risk_cloud = max(
        cloud_results,
        key=lambda cloud: cloud["risk_score"],
    )

    primary_cloud = get_cloud_by_name(
        "Cloud A",
        cloud_results,
    )

    secondary_cloud = get_cloud_by_name(
        "Cloud B",
        cloud_results,
    )

    # 3. Evaluate backup policy.
    print("\n[3/6] Evaluating the backup policy...")

    source = Path(file_path) if file_path else DEFAULT_FILE

    if not source.is_absolute():
        source = (Path.cwd() / source).resolve()

    policy = evaluate_backup_policy({
        "file_id": file_id,
        "file_path": str(source),
        "importance": importance,
        "changes_per_day": changes_per_day,
        "cloud_name": highest_risk_cloud["cloud_name"],
        "risk_score": highest_risk_cloud["risk_score"],
    })

    print(f"  File ID: {policy['file_id']}")
    print(f"  Importance: {importance}/5")
    print(f"  Changes per day: {changes_per_day}")
    print(f"  Backup score: {policy['backup_score']}")
    print(f"  Backup priority: {policy['priority']}")
    print(
        f"  Recommended interval: "
        f"{policy['interval_minutes']} minutes"
    )
    print(
        f"  Highest-risk cloud: "
        f"{highest_risk_cloud['cloud_name']}"
    )

    safest_cloud = select_backup_destination(cloud_results)

    # Block backup if neither cloud is safe.
    if safest_cloud is None:
        message = "No eligible backup destination is available."

        print("\n[4/6] Backup creation blocked.")
        print(
            "Neither cloud meets the configured destination "
            "safety criteria."
        )
        print(
            "Required condition: NORMAL or ELEVATED_RISK; "
            f"risk below {MAX_BACKUP_DESTINATION_RISK:.0f}."
        )

        return {
            "cloud_results": cloud_results,
            "policy": policy,
            "backup": {
                "status": "BLOCKED",
                "reason": message,
            },
            "synchronization": {
                "status": "SKIPPED",
                "message": "No safe backup destination is available.",
            },
            "failover": {
                "status": "SKIPPED",
                "message": "No safe secondary cloud is available.",
            },
            "highest_risk_cloud": highest_risk_cloud["cloud_name"],
            "backup_destination_cloud": None,
        }

    print(
        f"  Selected backup destination: "
        f"{safest_cloud['cloud_name']}"
    )

    # Create a demonstration file only when no explicit file was supplied.
    if not source.is_file():
        if file_path:
            raise FileNotFoundError(
                f"The specified input file does not exist: {source}"
            )

        source.parent.mkdir(parents=True, exist_ok=True)

        source.write_text(
            "Sample critical project data for backup and recovery testing.\n",
            encoding="utf-8",
        )

        print(f"Created demonstration file: {source}")

    # 4. Create backup in the safest eligible cloud.
    print("\n[4/6] Creating the backup...")

    backup_result = create_backup(
        source_path=str(source),
        cloud_name=safest_cloud["cloud_name"],
        file_id=file_id,
    )

    print(
        f"  Backup status: "
        f"{backup_result.get('status', 'UNKNOWN')}"
    )

    if backup_result.get("backup_path"):
        print(f"  Backup path: {backup_result['backup_path']}")

    if backup_result.get("checksum_sha256"):
        print(f"  SHA-256: {backup_result['checksum_sha256']}")

    remote_storage = backup_result.get("remote_storage", {})

    if remote_storage.get("enabled"):
        print(
            f"  Remote provider: "
            f"{remote_storage.get('provider', 'UNKNOWN')}"
        )
        print(
            f"  Remote upload: "
            f"{remote_storage.get('status', 'UNKNOWN')}"
        )
    else:
        print("  Remote upload: Disabled")

    synchronization_result = {
        "status": "SKIPPED",
        "message": "Synchronization was not attempted.",
    }

    failover_result = {
        "status": "SKIPPED",
        "message": "Failover was not requested or required.",
    }

    # Continue only after successful backup creation.
    if str(backup_result.get("status", "")).upper() != "SUCCESS":
        print("\n[5/6] Synchronization skipped because backup failed.")
        print("[6/6] Failover skipped because backup failed.")

        synchronization_result = {
            "status": "SKIPPED",
            "message": "The backup operation did not succeed.",
        }

        failover_result = {
            "status": "SKIPPED",
            "message": "The backup operation did not succeed.",
        }

    else:
        # 5. Synchronize only to another safe cloud.
        print("\n[5/6] Checking cross-cloud synchronization...")

        other_cloud = get_other_cloud(
            safest_cloud["cloud_name"],
            cloud_results,
        )

        if is_cloud_safe(other_cloud):
            synchronization_result = synchronize_backup(
                source_cloud=safest_cloud["cloud_name"],
                target_cloud=other_cloud["cloud_name"],
                file_id=file_id,
            )
        else:
            synchronization_result = {
                "status": "SKIPPED",
                "message": (
                    "Synchronization skipped because the other "
                    "cloud is unsafe or unavailable."
                ),
            }

        print(
            f"  Synchronization: "
            f"{synchronization_result['status']}"
        )
        print(
            f"  Details: "
            f"{synchronization_result.get('message', '')}"
        )

        # 6. Predictive failover or explicit fault-injection test.
        print("\n[6/6] Checking failover...")

        primary_is_unsafe = (
            primary_cloud is not None
            and not is_cloud_safe(primary_cloud)
        )

        # Predictive failover:
        # Cloud A is unsafe, and the backup was created in healthy Cloud B.
        if (
            primary_is_unsafe
            and is_cloud_safe(secondary_cloud)
            and safest_cloud["cloud_name"] == "Cloud B"
        ):
            print("  Predictive failover triggered.")
            print("  Primary Cloud A is unsafe.")
            print("  Recovering data from secondary Cloud B.")

            recovery_path = create_recovery_path(source)

            failover_result = perform_failover(
                primary_cloud="Cloud A",
                secondary_cloud="Cloud B",
                file_id=file_id,
                destination_path=str(recovery_path),
                primary_condition=primary_cloud["condition"],
                primary_risk_score=primary_cloud["risk_score"],
                secondary_condition=secondary_cloud["condition"],
                secondary_risk_score=secondary_cloud["risk_score"],
            )

        # Explicit fault-injection test:
        # Simulate primary failure only after successful synchronization.
        elif simulate_failover:

            if synchronization_result.get("status") != "SUCCESS":
                failover_result = {
                    "status": "SKIPPED",
                    "message": (
                        "Simulated failover requires successful "
                        "cross-cloud synchronization."
                    ),
                }

            elif not is_cloud_safe(secondary_cloud):
                failover_result = {
                    "status": "BLOCKED",
                    "message": (
                        "The secondary cloud does not meet "
                        "safety criteria."
                    ),
                }

            else:
                print("  DEMO: Simulating failure of Cloud A.")
                print(
                    "  Original ML predictions are not being changed."
                )

                recovery_path = create_recovery_path(source)

                failover_result = perform_failover(
                    primary_cloud="Cloud A",
                    secondary_cloud="Cloud B",
                    file_id=file_id,
                    destination_path=str(recovery_path),
                    primary_condition="SEVERE_RISK",
                    primary_risk_score=100.0,
                    secondary_condition=secondary_cloud["condition"],
                    secondary_risk_score=secondary_cloud["risk_score"],
                )

        else:
            failover_result = {
                "status": "SKIPPED",
                "message": (
                    "Primary Cloud A is not critically degraded. "
                    "Use --simulate-failover to test fault injection."
                ),
            }

        print(f"  Failover: {failover_result['status']}")
        print(
            f"  Details: "
            f"{failover_result.get('message', '')}"
        )

    print("\n" + "=" * 65)
    print(" WORKFLOW COMPLETED")
    print("=" * 65)

    return {
        "cloud_results": cloud_results,
        "policy": policy,
        "backup": backup_result,
        "synchronization": synchronization_result,
        "failover": failover_result,
        "highest_risk_cloud": highest_risk_cloud["cloud_name"],
        "backup_destination_cloud": safest_cloud["cloud_name"],
    }


def main():
    parser = argparse.ArgumentParser(
        description="Run the intelligent multi-cloud backup workflow."
    )

    parser.add_argument(
        "--scenario",
        choices=[
            "normal",
            "high_load",
            "degraded",
            "primary_degraded",
        ],
        default="normal",
    )

    parser.add_argument("--file", default=None)

    parser.add_argument(
        "--importance",
        type=int,
        choices=range(1, 6),
        default=5,
        help="Data importance from 1 to 5.",
    )

    parser.add_argument(
        "--changes-per-day",
        type=float,
        default=10,
        help="Expected number of data changes per day.",
    )

    parser.add_argument(
        "--file-id",
        default="important-file",
        help="Identifier used to group backup versions.",
    )

    parser.add_argument(
        "--simulate-failover",
        action="store_true",
        help=(
            "Simulate primary-cloud failure and test recovery "
            "from a synchronized secondary cloud."
        ),
    )

    args = parser.parse_args()

    run_system(
        scenario=args.scenario,
        file_path=args.file,
        importance=args.importance,
        changes_per_day=args.changes_per_day,
        file_id=args.file_id,
        simulate_failover=args.simulate_failover,
    )


if __name__ == "__main__":
    main()
