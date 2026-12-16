
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from app.cloud_manager import ALLOWED_CLOUDS
from app.active_cloud import (
    get_active_cloud,
    switch_active_cloud,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
AVAILABILITY_FILE = PROJECT_ROOT / "data" / "cloud_availability.json"


def _read_availability_state() -> dict:
    """Read simulated cloud availability states."""
    if not AVAILABILITY_FILE.exists():
        return {}

    try:
        with AVAILABILITY_FILE.open("r", encoding="utf-8") as file:
            state = json.load(file)

        if not isinstance(state, dict):
            raise ValueError("Availability configuration must be a JSON object.")

        return state

    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(
            f"Unable to read cloud availability: {exc}"
        ) from exc


def set_cloud_availability(cloud_name: str, available: bool) -> dict:
    """
    Set simulated availability for a cloud.

    This is a fault-injection control for local testing.
    It does not shut down an actual cloud provider.
    """
    if cloud_name not in ALLOWED_CLOUDS:
        raise ValueError("Cloud must be 'Cloud A' or 'Cloud B'.")

    if not isinstance(available, bool):
        raise ValueError("Availability must be True or False.")

    state = _read_availability_state()

    state[cloud_name] = {
        "available": available,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    AVAILABILITY_FILE.parent.mkdir(parents=True, exist_ok=True)

    temporary_file = AVAILABILITY_FILE.with_suffix(".tmp")

    with temporary_file.open("w", encoding="utf-8") as file:
        json.dump(state, file, indent=4)
        file.flush()
        os.fsync(file.fileno())

    os.replace(temporary_file, AVAILABILITY_FILE)

    return state[cloud_name]


def check_cloud_health(cloud_name: str) -> dict:
    """Return the configured availability status of a cloud."""
    if cloud_name not in ALLOWED_CLOUDS:
        raise ValueError("Cloud must be 'Cloud A' or 'Cloud B'.")

    state = _read_availability_state()
    cloud_state = state.get(cloud_name, {})

    available = cloud_state.get("available", True)

    return {
        "cloud_name": cloud_name,
        "available": available,
        "status": "AVAILABLE" if available else "UNAVAILABLE",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


def check_all_clouds() -> dict:
    """Check the availability of both configured clouds."""
    return {
        cloud_name: check_cloud_health(cloud_name)
        for cloud_name in ALLOWED_CLOUDS
    }


def monitor_and_failover(file_id: str) -> dict:
    """
    Check the active cloud and switch to the secondary cloud
    when the active cloud becomes unavailable.

    The switch occurs only if the secondary backup passes
    the integrity verification in active_cloud.py.
    """
    active_cloud = get_active_cloud()
    health = check_all_clouds()

    active_health = health[active_cloud]

    if active_health["available"]:
        return {
            "status": "NO_FAILOVER_REQUIRED",
            "active_cloud": active_cloud,
            "health": health,
            "message": f"{active_cloud} is available. No failover required.",
        }

    secondary_cloud = next(
        cloud
        for cloud in ALLOWED_CLOUDS
        if cloud != active_cloud
    )

    secondary_health = health[secondary_cloud]

    if not secondary_health["available"]:
        return {
            "status": "FAILOVER_BLOCKED",
            "active_cloud": active_cloud,
            "health": health,
            "message": (
                "Both clouds are unavailable. "
                "Automatic failover cannot proceed."
            ),
        }

    result = switch_active_cloud(
        secondary_cloud=secondary_cloud,
        file_id=file_id,
    )

    if result["status"] != "ACTIVE_CLOUD_SWITCHED":
        return {
            "status": "FAILOVER_BLOCKED",
            "active_cloud": get_active_cloud(),
            "health": health,
            "switch_result": result,
            "message": result["message"],
        }

    return {
        "status": "AUTOMATIC_FAILOVER_SUCCESS",
        "previous_cloud": active_cloud,
        "active_cloud": get_active_cloud(),
        "health": health,
        "switch_result": result,
        "message": (
            f"{active_cloud} is unavailable. "
            f"System automatically switched to {secondary_cloud}."
        ),
    }
