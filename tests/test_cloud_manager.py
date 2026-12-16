
import pytest

from app.cloud_manager import (
    create_backup,
    list_backups,
    calculate_checksum,
)


def test_backup_creates_copy_and_preserves_original(tmp_path, monkeypatch):
    import app.cloud_manager as cloud_manager

    monkeypatch.setattr(
        cloud_manager,
        "BACKUP_ROOT",
        tmp_path / "backups",
    )

    source = tmp_path / "important.txt"
    source.write_text("Original project data", encoding="utf-8")

    result = create_backup(source, "Cloud A", "test-file")

    backup = result["backup_path"]

    assert source.exists()
    assert source.read_text(encoding="utf-8") == "Original project data"
    assert result["status"] == "SUCCESS"
    assert result["cloud_name"] == "Cloud A"
    assert result["checksum_sha256"] == calculate_checksum(backup)


def test_backup_versions_are_preserved(tmp_path, monkeypatch):
    import app.cloud_manager as cloud_manager

    monkeypatch.setattr(
        cloud_manager,
        "BACKUP_ROOT",
        tmp_path / "backups",
    )

    source = tmp_path / "report.txt"
    source.write_text("Version one", encoding="utf-8")

    first = create_backup(source, "Cloud A", "report")

    source.write_text("Version two", encoding="utf-8")
    second = create_backup(source, "Cloud A", "report")

    assert first["backup_path"] != second["backup_path"]

    assert len(list_backups("Cloud A", "report")) == 2
    assert open(first["backup_path"], encoding="utf-8").read() == "Version one"
    assert open(second["backup_path"], encoding="utf-8").read() == "Version two"


def test_backup_can_be_created_in_cloud_b(tmp_path, monkeypatch):
    import app.cloud_manager as cloud_manager

    monkeypatch.setattr(
        cloud_manager,
        "BACKUP_ROOT",
        tmp_path / "backups",
    )

    source = tmp_path / "data.txt"
    source.write_text("Cloud B test", encoding="utf-8")

    result = create_backup(source, "Cloud B", "data")

    assert result["cloud_name"] == "Cloud B"
    assert len(list_backups("Cloud B", "data")) == 1


def test_missing_source_file_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        create_backup(tmp_path / "missing.txt")


def test_invalid_cloud_name_is_rejected(tmp_path):
    source = tmp_path / "data.txt"
    source.write_text("test", encoding="utf-8")

    with pytest.raises(ValueError):
        create_backup(source, "Cloud C")


def test_invalid_file_id_is_rejected(tmp_path):
    source = tmp_path / "data.txt"
    source.write_text("test", encoding="utf-8")

    with pytest.raises(ValueError):
        create_backup(source, "Cloud A", "../unsafe")
