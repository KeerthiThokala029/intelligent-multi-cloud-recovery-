
import pytest

from app import active_cloud, health_monitor
from app.cloud_manager import create_backup


@pytest.fixture
def isolated_environment(tmp_path, monkeypatch):
    backup_root = tmp_path / "backups"

    monkeypatch.setattr(
        "app.cloud_manager.BACKUP_ROOT",
        backup_root,
    )

    monkeypatch.setattr(
        active_cloud,
        "ACTIVE_CLOUD_FILE",
        tmp_path / "data" / "active_cloud.json",
    )

    monkeypatch.setattr(
        health_monitor,
        "AVAILABILITY_FILE",
        tmp_path / "data" / "cloud_availability.json",
    )

    active_cloud.set_active_cloud("Cloud A")

    source = tmp_path / "important.txt"
    source.write_text("Important project data", encoding="utf-8")

    create_backup(
        source_path=source,
        cloud_name="Cloud B",
        file_id="important-file",
    )

    health_monitor.set_cloud_availability("Cloud A", True)
    health_monitor.set_cloud_availability("Cloud B", True)

    return source


def test_both_clouds_are_available(isolated_environment):
    health = health_monitor.check_all_clouds()

    assert health["Cloud A"]["available"] is True
    assert health["Cloud B"]["available"] is True


def test_unavailable_cloud_is_detected(isolated_environment):
    health_monitor.set_cloud_availability("Cloud A", False)

    result = health_monitor.check_cloud_health("Cloud A")

    assert result["available"] is False
    assert result["status"] == "UNAVAILABLE"


def test_no_failover_when_active_cloud_is_available(isolated_environment):
    result = health_monitor.monitor_and_failover("important-file")

    assert result["status"] == "NO_FAILOVER_REQUIRED"
    assert active_cloud.get_active_cloud() == "Cloud A"


def test_automatic_failover_to_cloud_b(isolated_environment):
    health_monitor.set_cloud_availability("Cloud A", False)

    result = health_monitor.monitor_and_failover("important-file")

    assert result["status"] == "AUTOMATIC_FAILOVER_SUCCESS"
    assert result["previous_cloud"] == "Cloud A"
    assert result["active_cloud"] == "Cloud B"
    assert active_cloud.get_active_cloud() == "Cloud B"


def test_failover_blocked_when_both_clouds_are_unavailable(
    isolated_environment,
):
    health_monitor.set_cloud_availability("Cloud A", False)
    health_monitor.set_cloud_availability("Cloud B", False)

    result = health_monitor.monitor_and_failover("important-file")

    assert result["status"] == "FAILOVER_BLOCKED"
    assert active_cloud.get_active_cloud() == "Cloud A"


def test_failover_blocked_when_secondary_backup_is_missing(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        active_cloud,
        "ACTIVE_CLOUD_FILE",
        tmp_path / "active_cloud.json",
    )

    monkeypatch.setattr(
        health_monitor,
        "AVAILABILITY_FILE",
        tmp_path / "availability.json",
    )

    active_cloud.set_active_cloud("Cloud A")
    health_monitor.set_cloud_availability("Cloud A", False)

    result = health_monitor.monitor_and_failover("missing-file")

    assert result["status"] == "FAILOVER_BLOCKED"
    assert active_cloud.get_active_cloud() == "Cloud A"


def test_invalid_cloud_name_is_rejected():
    with pytest.raises(ValueError):
        health_monitor.check_cloud_health("Cloud C")


def test_invalid_availability_value_is_rejected():
    with pytest.raises(ValueError):
        health_monitor.set_cloud_availability("Cloud A", "offline")
