
import argparse
import json
import time
from datetime import datetime, timezone

from app.health_monitor import monitor_and_failover


def monitor_once(file_id: str) -> dict:
    """Perform one health check and automatic failover evaluation."""
    result = monitor_and_failover(file_id)

    print("\n" + "=" * 65)
    print("MULTI-CLOUD AUTOMATIC MONITORING")
    print("=" * 65)
    print("Time:", datetime.now(timezone.utc).isoformat())
    print("Status:", result["status"])
    print("Active cloud:", result["active_cloud"])

    for cloud_name, health in result["health"].items():
        print(
            f"{cloud_name}: "
            f"{health['status']}"
        )

    print("Message:", result["message"])
    print("=" * 65)

    return result


def run_monitoring_service(
    file_id: str,
    interval_seconds: int = 5,
    max_cycles: int | None = None,
) -> None:
    """
    Continuously monitor cloud availability.

    max_cycles=None means continue until manually stopped.
    """
    if not isinstance(file_id, str) or not file_id.strip():
        raise ValueError("file_id must not be empty.")

    if (
        isinstance(interval_seconds, bool)
        or not isinstance(interval_seconds, int)
        or interval_seconds < 1
    ):
        raise ValueError("Monitoring interval must be at least 1 second.")

    if (
        max_cycles is not None
        and (
            isinstance(max_cycles, bool)
            or not isinstance(max_cycles, int)
            or max_cycles < 1
        )
    ):
        raise ValueError("max_cycles must be a positive integer.")

    cycle = 0

    print("\nStarting automatic multi-cloud monitoring...")
    print(f"Monitoring interval: {interval_seconds} seconds")
    print(f"File ID: {file_id}")
    print("Press Ctrl+C to stop monitoring.\n")

    try:
        while max_cycles is None or cycle < max_cycles:
            cycle += 1

            print(f"\nMonitoring cycle: {cycle}")

            monitor_once(file_id)

            if max_cycles is not None and cycle >= max_cycles:
                break

            time.sleep(interval_seconds)

    except KeyboardInterrupt:
        print("\nMonitoring service stopped by user.")

    print("\nMonitoring service finished.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Continuous multi-cloud health monitoring and failover."
    )

    parser.add_argument(
        "--file-id",
        default="important-file",
        help="ID of the file whose secondary backup must be verified.",
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Monitoring interval in seconds (minimum 1).",
    )

    parser.add_argument(
        "--cycles",
        type=int,
        default=None,
        help="Optional number of monitoring cycles. Runs continuously by default.",
    )

    args = parser.parse_args()

    try:
        run_monitoring_service(
            file_id=args.file_id,
            interval_seconds=args.interval,
            max_cycles=args.cycles,
        )
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
