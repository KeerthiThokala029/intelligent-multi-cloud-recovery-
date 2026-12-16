
import pytest

from app.cloud_manager import create_backup
from app.recovery import restore_backup


@pytest.fixture
def source_file(tmp_path):
    """Create a sample file for backup and recovery tests."""
    source = tmp_path / "sample.txt"
    source.write_text("Original test content", encoding="utf-8")
    return source


def test_restore_backup_success(tmp_path, source_file, monkeypatch):
    import app.cloud_manager as cloud_manager

    monkeypatch.setattr(
        cloud_manager,
        "BACKUP_ROOT",
        tmp_path / "backups",
    )

    create_backup(source_file, cloud_name="Cloud A", file_id="test-file")

    destination = tmp_path / "restored.txt"

    result = restore_backup(
        cloud_name="Cloud A",
        file_id="test-file",
        destination_path=str(destination),
    )

    assert destination.read_text(encoding="utf-8") == "Original test content"
    assert result["status"] == "success"
    assert result["cloud_name"] == "Cloud A"


def test_restore_latest_backup_version(tmp_path, source_file, monkeypatch):
    import app.cloud_manager as cloud_manager

    monkeypatch.setattr(
        cloud_manager,
        "BACKUP_ROOT",
        tmp_path / "backups",
    )

    create_backup(source_file, "Cloud A", "latest-test")

    source_file.write_text("Version two", encoding="utf-8")
    create_backup(source_file, "Cloud A", "latest-test")

    destination = tmp_path / "latest.txt"

    restore_backup(
        cloud_name="Cloud A",
        file_id="latest-test",
        destination_path=str(destination),
    )

    assert destination.read_text(encoding="utf-8") == "Version two"


def test_restore_does_not_overwrite_existing_file(
    tmp_path, source_file, monkeypatch
):
    import app.cloud_manager as cloud_manager

    monkeypatch.setattr(
        cloud_manager,
        "BACKUP_ROOT",
        tmp_path / "backups",
    )

    create_backup(source_file, "Cloud A", "existing-test")

    destination = tmp_path / "existing.txt"
    destination.write_text("Keep this content", encoding="utf-8")

    with pytest.raises(FileExistsError):
        restore_backup(
            cloud_name="Cloud A",
            file_id="existing-test",
            destination_path=str(destination),
        )

    assert destination.read_text(encoding="utf-8") == "Keep this content"


def test_restore_unknown_cloud(tmp_path):
    with pytest.raises(ValueError):
        restore_backup(
            cloud_name="Cloud C",
            file_id="unknown",
            destination_path=str(tmp_path / "restored.txt"),
        )


def test_restore_missing_backup(tmp_path, monkeypatch):
    import app.cloud_manager as cloud_manager

    monkeypatch.setattr(
        cloud_manager,
        "BACKUP_ROOT",
        tmp_path / "empty_backups",
    )

    with pytest.raises(FileNotFoundError):
        restore_backup(
            cloud_name="Cloud A",
            file_id="missing-file",
            destination_path=str(tmp_path / "restored.txt"),
        )


def test_restore_rejects_tampered_backup(
    tmp_path, source_file, monkeypatch
):
    import app.cloud_manager as cloud_manager

    monkeypatch.setattr(
        cloud_manager,
        "BACKUP_ROOT",
        tmp_path / "backups",
    )

    record = create_backup(
        source_file,
        cloud_name="Cloud A",
        file_id="tampered-test",
    )

    backup_file = record["backup_path"]
    with open(backup_file, "w", encoding="utf-8") as file:
        file.write("Tampered content")

    with pytest.raises(ValueError, match="integrity check failed"):
        restore_backup(
            cloud_name="Cloud A",
            file_id="tampered-test",
            destination_path=str(tmp_path / "restored.txt"),
        )
