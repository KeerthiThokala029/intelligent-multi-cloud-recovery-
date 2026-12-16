
import json
import os
from pathlib import Path
from datetime import datetime, timezone

from app.cloud_manager import ALLOWED_CLOUDS, list_backups, calculate_checksum


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ACTIVE_CLOUD_FILE = PROJECT_ROOT / "data" / "active_cloud.json"


def get_active_cloud() -> str:
    """Return the currently active cloud, defaulting to Cloud A."""
    if not ACTIVE_CLOUD_FILE.exists():
        return "Cloud A"

    try:
        with ACTIVE_CLOUD_FILE.open("r", encoding="utf-8") as file:
            state = json.load(file)

        cloud = state.get("active_cloud")

        if cloud not in ALLOWED_CLOUDS:
            raise ValueError("Invalid active cloud configuration.")

        return cloud

    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(
            f"Unable to read active cloud configuration: {exc}"
        ) from exc


def set_active_cloud(cloud_name: str) -> dict:
    """Persist the active cloud selection safely."""
    if cloud_name not in ALLOWED_CLOUDS:
        raise ValueError("Cloud must be 'Cloud A' or 'Cloud B'.")

    ACTIVE_CLOUD_FILE.parent.mkdir(parents=True, exist_ok=True)

    state = {
        "active_cloud": cloud_name,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    temporary_file = ACTIVE_CLOUD_FILE.with_suffix(".tmp")

    with temporary_file.open("w", encoding="utf-8") as file:
        json.dump(state, file, indent=4)
        file.flush()
        os.fsync(file.fileno())

    os.replace(temporary_file, ACTIVE_CLOUD_FILE)

    return state


def verify_cloud_backup(cloud_name: str, file_id: str) -> dict:
    """Verify that the latest registered backup exists and matches its checksum."""
    if cloud_name not in ALLOWED_CLOUDS:
        raise ValueError("Invalid cloud name.")

    if not isinstance(file_id, str) or not file_id.strip():
        raise ValueError("file_id must not be empty.")

    backups = list_backups(cloud_name=cloud_name, file_id=file_id)

    if not backups:
        return {
            "verified": False,
            "message": f"No backup found in {cloud_name}.",
        }

    backup = backups[0]
    backup_path = Path(backup["backup_path"])

    if not backup_path.is_file():
        return {
            "verified": False,
            "message": "Backup file is missing.",
        }

    actual_checksum = calculate_checksum(backup_path)
    expected_checksum = backup.get("checksum_sha256")

    if actual_checksum != expected_checksum:
        return {
            "verified": False,
            "message": "Backup checksum verification failed.",
        }

    return {
        "verified": True,
        "cloud_name": cloud_name,
        "file_id": file_id,
        "backup_path": str(backup_path),
        "checksum_sha256": actual_checksum,
        "message": "Backup integrity verified.",
    }


def switch_active_cloud(
    secondary_cloud: str,
    file_id: str,
) -> dict:
    """
    Switch active storage to the secondary cloud only after
    verifying that its backup is available and intact.
    """
    current_cloud = get_active_cloud()

    if secondary_cloud not in ALLOWED_CLOUDS:
        raise ValueError("Invalid secondary cloud.")

    if secondary_cloud == current_cloud:
        return {
            "status": "ALREADY_ACTIVE",
            "active_cloud": current_cloud,
            "message": f"{current_cloud} is already active.",
        }

    verification = verify_cloud_backup(secondary_cloud, file_id)

    if not verification["verified"]:
        return {
            "status": "BLOCKED",
            "active_cloud": current_cloud,
            "message": verification["message"],
        }

    set_active_cloud(secondary_cloud)

    return {
        "status": "ACTIVE_CLOUD_SWITCHED",
        "previous_cloud": current_cloud,
        "active_cloud": secondary_cloud,
        "verification": verification,
        "message": (
            f"Active cloud switched from {current_cloud} "
            f"to {secondary_cloud}. Backup integrity verified."
        ),
    }
