
"""Frequency-based automatic backup scheduler.

Supports automatic scheduling of all ingested files.
A specific file can still be processed through the existing CLI options.
Scheduled execution times are persisted across scheduler restarts.
Newly uploaded files are discovered while the scheduler is running.
"""

import argparse
import json
import math
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.data_ingestion import (
    list_ingested_files,
    process_ingested_file,
)
from app.main import run_system


RETRY_INTERVAL_SECONDS = 60
DISCOVERY_INTERVAL_SECONDS = 10

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEDULER_STATE_PATH = (
    PROJECT_ROOT / "data" / "backup_scheduler_state.json"
)


def _get_next_interval(workflow_result: dict) -> float:
    """Get and validate the recommended backup interval."""
    policy = workflow_result.get("policy", {})
    interval_minutes = float(policy.get("interval_minutes", 0))

    if not math.isfinite(interval_minutes) or interval_minutes <= 0:
        raise ValueError("Invalid recommended backup interval.")

    return interval_minutes * 60


def _load_scheduler_state() -> dict:
    """Load persisted next-run timestamps for uploaded files."""
    if not SCHEDULER_STATE_PATH.is_file():
        return {}

    try:
        with SCHEDULER_STATE_PATH.open("r", encoding="utf-8") as file:
            state = json.load(file)

        if not isinstance(state, dict):
            raise ValueError("Invalid scheduler state format.")

        files = state.get("files", {})

        if not isinstance(files, dict):
            raise ValueError("Invalid scheduler file state.")

        return files

    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Warning: Could not load scheduler state: {error}")
        print("Eligible files will be scheduled immediately.")
        return {}


def _save_scheduler_state(state: dict) -> None:
    """Save next-run timestamps safely using an atomic file replacement."""
    try:
        SCHEDULER_STATE_PATH.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary_path = SCHEDULER_STATE_PATH.with_suffix(".tmp")

        payload = {
            "version": 1,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "files": state,
        }

        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, indent=4)

        temporary_path.replace(SCHEDULER_STATE_PATH)

    except OSError as error:
        print(f"Warning: Could not save scheduler state: {error}")


def _get_remaining_seconds(saved_timestamp, current_time) -> float:
    """Convert a saved UTC timestamp into remaining seconds."""
    if not isinstance(saved_timestamp, str):
        return 0

    try:
        scheduled_time = datetime.fromisoformat(saved_timestamp)

        if scheduled_time.tzinfo is None:
            scheduled_time = scheduled_time.replace(
                tzinfo=timezone.utc
            )

        scheduled_time = scheduled_time.astimezone(timezone.utc)

        return max(
            0,
            (scheduled_time - current_time).total_seconds(),
        )

    except (ValueError, TypeError):
        return 0


def _get_ingested_files() -> list[dict]:
    """Return valid staged files from the ingestion catalog."""
    records = list_ingested_files()
    available_files = []

    for record in records:
        file_id = record.get("file_id")
        staged_path = record.get("staged_path")

        if not file_id or not staged_path:
            continue

        if str(record.get("ingestion_status", "STAGED")).upper() != "STAGED":
            continue

        if not Path(staged_path).is_file():
            print(
                f"Skipping missing staged file: "
                f"{record.get('file_name', file_id)}"
            )
            continue

        available_files.append(record)

    return available_files


def _process_one_ingested_file(
    record: dict,
    scenario: str,
) -> tuple[bool, float]:
    """Process one uploaded file and return success and wait time."""
    file_id = record["file_id"]
    file_name = record.get("file_name", file_id)

    print("\n" + "-" * 65)
    print(f"File: {file_name}")
    print(f"File ID: {file_id}")
    print("Execution time:", datetime.now(timezone.utc).isoformat())

    try:
        result = process_ingested_file(
            file_id,
            scenario=scenario,
            simulate_failover=False,
        )

        workflow = result.get("workflow", {})
        backup = workflow.get("backup", {})
        status = str(backup.get("status", "")).upper()

        if status != "SUCCESS":
            print(f"Backup status: {status or 'UNKNOWN'}")
            print(
                f"Retrying this file in "
                f"{RETRY_INTERVAL_SECONDS} seconds."
            )
            return False, RETRY_INTERVAL_SECONDS

        wait_seconds = _get_next_interval(workflow)

        print("Backup status: SUCCESS")
        print(
            f"Backup destination: "
            f"{workflow.get('backup_destination_cloud', 'UNKNOWN')}"
        )

        synchronization = workflow.get("synchronization", {})
        print(
            "Synchronization:",
            synchronization.get("status", "UNKNOWN"),
        )

        print(
            f"Next backup for this file in "
            f"{wait_seconds / 60:g} minutes."
        )

        return True, wait_seconds

    except Exception as error:
        print(f"Backup cycle error for {file_name}: {error}")
        print(
            f"Retrying this file in "
            f"{RETRY_INTERVAL_SECONDS} seconds."
        )
        return False, RETRY_INTERVAL_SECONDS


def run_multi_file_scheduler(
    scenario: str = "normal",
    max_cycles: int | None = None,
) -> None:
    """Schedule ingested files and discover new uploads dynamically."""

    if max_cycles is not None and (
        isinstance(max_cycles, bool)
        or not isinstance(max_cycles, int)
        or max_cycles < 1
    ):
        raise ValueError("max_cycles must be a positive integer.")

    records = _get_ingested_files()

    if not records:
        print("No valid ingested files were found.")
        return

    print("\n" + "=" * 65)
    print("MULTI-FILE AUTOMATIC BACKUP SCHEDULER")
    print("=" * 65)
    print(f"Files found: {len(records)}")
    print("Each file will follow its own recommended backup interval.")
    print("Persistent scheduling is enabled.")
    print("Dynamic file discovery is enabled.")
    print(
        f"New uploads are checked every "
        f"{DISCOVERY_INTERVAL_SECONDS} seconds."
    )
    print(f"Scheduler state: {SCHEDULER_STATE_PATH}")
    print("Press Ctrl+C to stop the scheduler.")

    saved_state = _load_scheduler_state()
    current_time = datetime.now(timezone.utc)
    current_monotonic = time.monotonic()

    # Keep records and schedules indexed by unique file ID.
    records_by_id = {}
    next_run = {}

    for record in records:
        file_id = record["file_id"]
        records_by_id[file_id] = record

        remaining_seconds = _get_remaining_seconds(
            saved_state.get(file_id),
            current_time,
        )

        next_run[file_id] = (
            current_monotonic + remaining_seconds
        )

        if remaining_seconds > 0:
            print(
                f"Restored schedule for "
                f"{record.get('file_name', file_id)}: "
                f"next backup in {remaining_seconds / 60:.1f} minutes."
            )
        else:
            print(
                f"No future schedule found for "
                f"{record.get('file_name', file_id)}. "
                f"It is due for processing."
            )

    cycle = 0

    try:
        while max_cycles is None or cycle < max_cycles:
            cycle += 1

            print("\n" + "=" * 65)
            print(f"SCHEDULER CYCLE: {cycle}")
            print("=" * 65)

            # Refresh the ingestion catalog to discover new uploads.
            latest_records = _get_ingested_files()
            discovered_count = 0

            current_time = datetime.now(timezone.utc)
            current_monotonic = time.monotonic()

            for record in latest_records:
                file_id = record["file_id"]

                if file_id in records_by_id:
                    # Refresh the record without changing its schedule.
                    records_by_id[file_id] = record
                    continue

                records_by_id[file_id] = record
                discovered_count += 1

                remaining_seconds = _get_remaining_seconds(
                    saved_state.get(file_id),
                    current_time,
                )

                next_run[file_id] = (
                    current_monotonic + remaining_seconds
                )

                print("\nNEW FILE DETECTED")
                print(
                    f"File: {record.get('file_name', file_id)}"
                )
                print(f"File ID: {file_id}")

                if remaining_seconds > 0:
                    print(
                        f"Restored saved schedule: "
                        f"{remaining_seconds / 60:.1f} minutes remaining."
                    )
                else:
                    print(
                        "No saved schedule found. "
                        "The new file is due for processing."
                    )

            if discovered_count:
                print(
                    f"\nNew files added to scheduler: "
                    f"{discovered_count}"
                )
                print(
                    f"Total scheduled files: "
                    f"{len(records_by_id)}"
                )

            now = time.monotonic()

            due_records = [
                record
                for file_id, record in records_by_id.items()
                if next_run[file_id] <= now
            ]

            for record in due_records:
                file_id = record["file_id"]

                success, wait_seconds = _process_one_ingested_file(
                    record,
                    scenario,
                )

                next_run[file_id] = (
                    time.monotonic() + wait_seconds
                )

                saved_state[file_id] = (
                    datetime.now(timezone.utc)
                    + timedelta(seconds=wait_seconds)
                ).isoformat()

                _save_scheduler_state(saved_state)

            if max_cycles is not None and cycle >= max_cycles:
                break

            # Wake periodically to discover new files instead of
            # sleeping until the next backup is due.
            next_execution = min(next_run.values())
            seconds_until_backup = max(
                1,
                next_execution - time.monotonic(),
            )

            wait_seconds = min(
                seconds_until_backup,
                DISCOVERY_INTERVAL_SECONDS,
            )

            print(
                f"\nNext file discovery check in "
                f"{wait_seconds:.0f} seconds."
            )

            time.sleep(wait_seconds)

    except KeyboardInterrupt:
        print("\nAutomatic multi-file scheduler stopped by user.")

    print("\nMulti-file scheduler stopped.")


def run_single_file_scheduler(
    file_path=None,
    importance=5,
    changes_per_day=10,
    file_id="important-file",
    scenario="normal",
    max_cycles=None,
):
    """Preserve the existing single-file scheduling workflow."""

    if max_cycles is not None and (
        isinstance(max_cycles, bool)
        or not isinstance(max_cycles, int)
        or max_cycles < 1
    ):
        raise ValueError("max_cycles must be a positive integer.")

    cycle = 0

    print("\n" + "=" * 65)
    print("AUTOMATIC FREQUENCY-BASED BACKUP SCHEDULER")
    print("=" * 65)
    print(f"File ID: {file_id}")
    print("Press Ctrl+C to stop the scheduler.")

    try:
        while max_cycles is None or cycle < max_cycles:
            cycle += 1

            print("\n" + "-" * 65)
            print(f"Scheduled backup cycle: {cycle}")
            print(
                "Execution time:",
                datetime.now(timezone.utc).isoformat(),
            )

            try:
                result = run_system(
                    scenario=scenario,
                    file_path=file_path,
                    importance=importance,
                    changes_per_day=changes_per_day,
                    file_id=file_id,
                    simulate_failover=False,
                )

                backup_status = str(
                    result.get("backup", {}).get("status", "")
                ).upper()

                if backup_status == "SUCCESS":
                    wait_seconds = _get_next_interval(result)

                    print("\nScheduled backup completed successfully.")
                    print(
                        f"Next backup in "
                        f"{wait_seconds / 60:g} minutes."
                    )
                else:
                    wait_seconds = RETRY_INTERVAL_SECONDS
                    print("\nBackup was not successful.")
                    print(
                        f"Retrying in {RETRY_INTERVAL_SECONDS} seconds."
                    )

            except Exception as error:
                wait_seconds = RETRY_INTERVAL_SECONDS
                print(f"\nBackup cycle error: {error}")
                print(
                    f"Retrying in {RETRY_INTERVAL_SECONDS} seconds."
                )

            if max_cycles is not None and cycle >= max_cycles:
                break

            print(f"Waiting {wait_seconds:g} seconds...")
            time.sleep(wait_seconds)

    except KeyboardInterrupt:
        print("\nAutomatic backup scheduler stopped by user.")

    print("\nScheduler stopped.")


def main():
    parser = argparse.ArgumentParser(
        description="Run automatic frequency-based backups."
    )

    parser.add_argument("--file", default=None)
    parser.add_argument("--file-id", default=None)

    parser.add_argument(
        "--importance",
        type=int,
        choices=range(1, 6),
        default=5,
    )

    parser.add_argument(
        "--changes-per-day",
        type=float,
        default=10,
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

    parser.add_argument(
        "--cycles",
        type=int,
        default=None,
        help="Optional number of scheduler cycles.",
    )

    args = parser.parse_args()

    try:
        if args.cycles is not None and args.cycles < 1:
            parser.error("--cycles must be at least 1.")

        # Explicit file arguments preserve single-file behavior.
        if args.file is not None or args.file_id is not None:
            run_single_file_scheduler(
                file_path=args.file,
                importance=args.importance,
                changes_per_day=args.changes_per_day,
                file_id=args.file_id or "important-file",
                scenario=args.scenario,
                max_cycles=args.cycles,
            )
        else:
            records = _get_ingested_files()

            if records:
                run_multi_file_scheduler(
                    scenario=args.scenario,
                    max_cycles=args.cycles,
                )
            else:
                print(
                    "No uploaded files found. "
                    "Using the existing default single-file workflow."
                )
                run_single_file_scheduler(
                    scenario=args.scenario,
                    max_cycles=args.cycles,
                )

    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
