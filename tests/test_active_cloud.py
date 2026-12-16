
import json

import pytest

from app import active_cloud
from app.cloud_manager import create_backup


@pytest.fixture
def isolated_environment(tmp_path, monkeypatch):
    """Use temporary storage so tests never modify project data."""
    backup_root = tmp_path / "backups"
    active_file = tmp_path / "data" / "active_cloud.json"

    monkeypatch.setattr(
        "app.cloud_manager.BACKUP_ROOT",
        backup_root,
    )

    monkeypatch.setattr(
        active_cloud,
        "ACTIVE_CLOUD_FILE",
        active_file,
    )

    active_cloud.set_active_cloud("Cloud A")

    source = tmp_path / "important.txt"
    source.write_text("Important project data", encoding="utf-8")

    create_backup(
        source_path=source,
        cloud_name="Cloud B",
        file_id="important-file",
    )

    return source, active_file


def test_initial_active_cloud_is_cloud_a(isolated_environment):
    assert active_cloud.get_active_cloud() == "Cloud A"


def test_successful_switch_to_cloud_b(isolated_environment):
    result = active_cloud.switch_active_cloud(
        secondary_cloud="Cloud B",
        file_id="important-file",
    )

    assert result["status"] == "ACTIVE_CLOUD_SWITCHED"
    assert result["active_cloud"] == "Cloud B"
    assert active_cloud.get_active_cloud() == "Cloud B"


def test_switch_is_blocked_when_secondary_backup_missing(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        active_cloud,
        "ACTIVE_CLOUD_FILE",
        tmp_path / "active_cloud.json",
    )

    active_cloud.set_active_cloud("Cloud A")

    result = active_cloud.switch_active_cloud(
        secondary_cloud="Cloud B",
        file_id="missing-file",
    )

    assert result["status"] == "BLOCKED"
    assert active_cloud.get_active_cloud() == "Cloud A"


def test_active_cloud_selection_persists(isolated_environment):
    active_cloud.set_active_cloud("Cloud B")

    assert active_cloud.get_active_cloud() == "Cloud B"

    with active_cloud.ACTIVE_CLOUD_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:
        state = json.load(file)

    assert state["active_cloud"] == "Cloud B"
    assert "updated_at" in state


def test_switch_rejects_invalid_cloud(isolated_environment):
    with pytest.raises(ValueError):
        active_cloud.switch_active_cloud(
            secondary_cloud="Cloud C",
            file_id="important-file",
        )


def test_corrupted_backup_blocks_switch(isolated_environment):
    backups = active_cloud.list_backups(
        cloud_name="Cloud B",
        file_id="important-file",
    )

    backup_path = backups[0]["backup_path"]

    with open(backup_path, "w", encoding="utf-8") as file:
        file.write("Corrupted data")

    result = active_cloud.switch_active_cloud(
        secondary_cloud="Cloud B",
        file_id="important-file",
    )

    assert result["status"] == "BLOCKED"
    assert active_cloud.get_active_cloud() == "Cloud A"
