
import argparse
import math
from pathlib import Path

from app.active_cloud import set_active_cloud
from app.cloud_manager import ALLOWED_CLOUDS
from app.recovery import restore_backup
from app.storage_router import (
    _remote_storage_enabled,
    read_from_cloud,
)


SAFE_CONDITIONS = {"NORMAL", "ELEVATED_RISK"}
MAX_SAFE_RISK_SCORE = 80.0

VALID_CONDITIONS = {
    "NORMAL",
    "ELEVATED_RISK",
    "SEVERE_RISK",
}


def _validate_cloud(cloud_name: str) -> None:
    if cloud_name not in ALLOWED_CLOUDS:
        raise ValueError(
            "Cloud must be 'Cloud A' or 'Cloud B'."
        )


def _validate_risk_score(risk_score: float) -> None:
    if (
        isinstance(risk_score, bool)
        or not isinstance(risk_score, (int, float))
        or not math.isfinite(risk_score)
        or not 0 <= risk_score <= 100
    ):
        raise ValueError(
            "Risk score must be a finite number from 0 to 100."
        )


def _is_cloud_safe(condition: str, risk_score: float) -> bool:
    return (
        condition in SAFE_CONDITIONS
        and risk_score < MAX_SAFE_RISK_SCORE
    )


def _restore_secondary_backup(
    secondary_cloud: str,
    file_id: str,
    destination_path: str | Path,
) -> dict:
    """
    Restore from local backup first.

    If the local backup is unavailable and remote storage is enabled,
    use storage_router for remote fallback recovery.
    """
    try:
        return restore_backup(
            cloud_name=secondary_cloud,
            file_id=file_id,
            destination_path=str(destination_path),
        )

    except FileNotFoundError as local_error:
        if not _remote_storage_enabled():
            raise

        try:
            return read_from_cloud(
                cloud_name=secondary_cloud,
                file_id=file_id,
                destination_path=str(destination_path),
            )

        except FileNotFoundError:
            # Preserve the original local error when remote recovery
            # is unavailable too.
            raise local_error


def perform_failover(
    primary_cloud: str,
    secondary_cloud: str,
    file_id: str,
    destination_path: str | Path,
    primary_condition: str,
    primary_risk_score: float,
    secondary_condition: str,
    secondary_risk_score: float,
) -> dict:
    """
    Recover data from a safe secondary cloud and activate it.

    The active cloud is changed only after successful recovery.
    Local recovery is attempted first, followed by remote recovery
    when remote storage is enabled.
    """
    _validate_cloud(primary_cloud)
    _validate_cloud(secondary_cloud)

    if primary_cloud == secondary_cloud:
        raise ValueError(
            "Primary and secondary clouds must be different."
        )

    if not isinstance(file_id, str) or not file_id.strip():
        raise ValueError("file_id must not be empty.")

    if (
        not isinstance(primary_condition, str)
        or primary_condition not in VALID_CONDITIONS
    ):
        raise ValueError("Invalid primary cloud condition.")

    if (
        not isinstance(secondary_condition, str)
        or secondary_condition not in VALID_CONDITIONS
    ):
        raise ValueError("Invalid secondary cloud condition.")

    _validate_risk_score(primary_risk_score)
    _validate_risk_score(secondary_risk_score)

    primary_safe = _is_cloud_safe(
        primary_condition,
        primary_risk_score,
    )

    secondary_safe = _is_cloud_safe(
        secondary_condition,
        secondary_risk_score,
    )

    if primary_safe:
        return {
            "status": "NOT_REQUIRED",
            "primary_cloud": primary_cloud,
            "secondary_cloud": secondary_cloud,
            "message": (
                "The primary cloud is within the configured "
                "safety limits. Failover is not required."
            ),
        }

    if not secondary_safe:
        return {
            "status": "BLOCKED",
            "primary_cloud": primary_cloud,
            "secondary_cloud": secondary_cloud,
            "message": (
                "Failover blocked: the primary cloud is unsafe "
                "and the secondary cloud does not meet the "
                "configured safety criteria."
            ),
        }

    try:
        recovery_result = _restore_secondary_backup(
            secondary_cloud=secondary_cloud,
            file_id=file_id,
            destination_path=destination_path,
        )

        if not isinstance(recovery_result, dict):
            raise ValueError(
                "Recovery returned an invalid result."
            )

        if str(recovery_result.get("status", "")).lower() != "success":
            raise ValueError(
                "Secondary cloud recovery was not successful."
            )

        # Activate the secondary cloud only after recovery succeeds.
        active_cloud_result = set_active_cloud(secondary_cloud)

    except (
        FileNotFoundError,
        FileExistsError,
        ValueError,
        OSError,
    ) as exc:
        return {
            "status": "FAILED",
            "primary_cloud": primary_cloud,
            "secondary_cloud": secondary_cloud,
            "message": str(exc),
        }

    return {
        "status": "FAILOVER_SUCCESS",
        "primary_cloud": primary_cloud,
        "secondary_cloud": secondary_cloud,
        "active_cloud": active_cloud_result["active_cloud"],
        "recovery": recovery_result,
        "message": (
            f"Failover completed successfully. Data was recovered "
            f"from {secondary_cloud}, and {secondary_cloud} is now "
            f"the active cloud."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Simulate multi-cloud failover and recovery."
    )

    parser.add_argument(
        "--primary-cloud",
        choices=["Cloud A", "Cloud B"],
        default="Cloud A",
    )
    parser.add_argument(
        "--secondary-cloud",
        choices=["Cloud A", "Cloud B"],
        default="Cloud B",
    )
    parser.add_argument(
        "--file-id",
        default="important-file",
    )
    parser.add_argument(
        "--destination",
        default="data/recovered/sample_important_data.txt",
    )
    parser.add_argument(
        "--primary-condition",
        choices=sorted(VALID_CONDITIONS),
        default="SEVERE_RISK",
    )
    parser.add_argument(
        "--primary-risk",
        type=float,
        default=100.0,
    )
    parser.add_argument(
        "--secondary-condition",
        choices=sorted(VALID_CONDITIONS),
        default="NORMAL",
    )
    parser.add_argument(
        "--secondary-risk",
        type=float,
        default=0.0,
    )

    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    destination = Path(args.destination)

    if not destination.is_absolute():
        destination = project_root / destination

    print("\n" + "=" * 60)
    print(" AUTOMATIC MULTI-CLOUD FAILOVER AND RECOVERY")
    print("=" * 60)

    print(f"\nPrimary cloud:   {args.primary_cloud}")
    print(
        f"Primary status:  {args.primary_condition} "
        f"({args.primary_risk:.2f}/100)"
    )
    print(f"Secondary cloud: {args.secondary_cloud}")
    print(
        f"Secondary status: {args.secondary_condition} "
        f"({args.secondary_risk:.2f}/100)"
    )

    print("\nEvaluating failover conditions...")

    try:
        result = perform_failover(
            primary_cloud=args.primary_cloud,
            secondary_cloud=args.secondary_cloud,
            file_id=args.file_id,
            destination_path=destination,
            primary_condition=args.primary_condition,
            primary_risk_score=args.primary_risk,
            secondary_condition=args.secondary_condition,
            secondary_risk_score=args.secondary_risk,
        )
    except ValueError as exc:
        parser.error(str(exc))

    print(f"\nResult: {result['status']}")
    print(result["message"])

    if result["status"] == "FAILOVER_SUCCESS":
        recovery = result["recovery"]
        print(f"Active cloud:  {result['active_cloud']}")
        print(f"Restored file: {recovery['restored_path']}")
        print(f"SHA-256:       {recovery['sha256']}")
        print(f"Recovery source: {recovery.get('source', 'LOCAL')}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
