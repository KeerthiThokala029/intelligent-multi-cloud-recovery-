
"""Safely restore the primary cloud after a successful failover."""

import argparse

from app.monitoring import run_monitoring_cycle
from app.failure_prediction import predict_cloud_condition
from app.main import (
    ensure_model_exists,
    get_cloud_name,
    get_prediction_condition,
    SAFE_CONDITIONS,
    MAX_BACKUP_DESTINATION_RISK,
)
from app.synchronization import synchronize_backup
from app.active_cloud import get_active_cloud, set_active_cloud


def perform_failback(file_id, scenario="normal"):
    """Synchronize Cloud B to Cloud A and safely restore the primary."""

    print("\n" + "=" * 65)
    print(" MULTI-CLOUD PRIMARY RESTORATION / FAILBACK")
    print("=" * 65)

    # 1. Check which cloud is currently active.
    active_cloud = get_active_cloud()
    print(f"\nCurrently active cloud: {active_cloud}")

    if active_cloud == "Cloud A":
        return {
            "status": "NOT_REQUIRED",
            "message": "Cloud A is already the active cloud.",
        }

    if active_cloud != "Cloud B":
        return {
            "status": "BLOCKED",
            "message": "Unexpected active cloud. Failback was not attempted.",
        }

    # 2. Ensure the prediction model is available.
    ensure_model_exists()

    # 3. Monitor both clouds.
    print("\n[1/4] Checking cloud health...")

    metrics_list = run_monitoring_cycle(
        scenario=scenario,
        save_to_csv=True,
    )

    cloud_results = {}

    for index, metrics in enumerate(metrics_list):
        cloud_name = get_cloud_name(metrics, index)
        prediction = predict_cloud_condition(metrics)

        condition = get_prediction_condition(prediction)
        risk_score = float(prediction["risk_score"])

        if not 0 <= risk_score <= 100:
            raise ValueError(
                f"Invalid risk score for {cloud_name}: {risk_score}"
            )

        cloud_results[cloud_name] = {
            "condition": condition,
            "risk_score": risk_score,
        }

        print(f"\n{cloud_name}")
        print(f"  Condition: {condition}")
        print(f"  Risk score: {risk_score:.2f}/100")

    primary = cloud_results.get("Cloud A")
    secondary = cloud_results.get("Cloud B")

    if primary is None or secondary is None:
        return {
            "status": "BLOCKED",
            "message": "Monitoring did not return both clouds.",
        }

    # 4. Both clouds must be safe before switching.
    print("\n[2/4] Validating cloud recovery readiness...")

    for cloud_name, cloud in (
        ("Cloud A", primary),
        ("Cloud B", secondary),
    ):
        safe = (
            cloud["condition"] in SAFE_CONDITIONS
            and cloud["risk_score"] < MAX_BACKUP_DESTINATION_RISK
        )

        print(
            f"  {cloud_name}: "
            f"{'READY' if safe else 'NOT READY'}"
        )

        if not safe:
            return {
                "status": "BLOCKED",
                "message": (
                    f"{cloud_name} is not sufficiently healthy. "
                    "Failback was prevented."
                ),
                "cloud_results": cloud_results,
            }

    # 5. Synchronize the latest backup from B to A.
    print("\n[3/4] Synchronizing secondary to primary...")

    sync_result = synchronize_backup(
        source_cloud="Cloud B",
        target_cloud="Cloud A",
        file_id=file_id,
    )

    print(f"  Synchronization: {sync_result.get('status')}")

    if sync_result.get("message"):
        print(f"  Details: {sync_result['message']}")

    if str(sync_result.get("status", "")).upper() != "SUCCESS":
        return {
            "status": "FAILED",
            "message": (
                "Synchronization failed. Active cloud remains Cloud B."
            ),
            "synchronization": sync_result,
            "cloud_results": cloud_results,
        }

    # 6. Switch only after successful synchronization.
    print("\n[4/4] Restoring primary-cloud operation...")

    set_active_cloud("Cloud A")

    verified_active_cloud = get_active_cloud()

    if verified_active_cloud != "Cloud A":
        return {
            "status": "FAILED",
            "message": "Could not verify Cloud A as the active cloud.",
            "synchronization": sync_result,
        }

    print("  Data synchronization: SUCCESS")
    print("  Active cloud: Cloud A")
    print("\nFAILBACK SUCCESSFUL")

    return {
        "status": "FAILBACK_SUCCESS",
        "previous_active_cloud": "Cloud B",
        "active_cloud": verified_active_cloud,
        "synchronization": sync_result,
        "cloud_results": cloud_results,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Restore primary-cloud operation after failover."
    )

    parser.add_argument(
        "--scenario",
        choices=["normal", "high_load", "degraded", "primary_degraded"],
        default="normal",
    )

    parser.add_argument(
        "--file-id",
        required=True,
        help="File ID of the backup to synchronize from Cloud B.",
    )

    args = parser.parse_args()

    result = perform_failback(
        file_id=args.file_id,
        scenario=args.scenario,
    )

    print("\n" + "=" * 65)
    print(f" FINAL STATUS: {result['status']}")
    print("=" * 65)


if __name__ == "__main__":
    main()
