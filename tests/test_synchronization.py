
from unittest.mock import patch

import pytest

from app.synchronization import synchronize_backup


CHECKSUM = "a" * 64


def source_backup():
    return {
        "file_id": "important-file",
        "backup_path": "fake/source/backup.txt",
        "checksum_sha256": CHECKSUM,
        "status": "SUCCESS",
    }


def target_backup(checksum=CHECKSUM, status="SUCCESS"):
    return {
        "file_id": "important-file",
        "backup_path": "fake/target/backup.txt",
        "checksum_sha256": checksum,
        "status": status,
    }


@patch("app.synchronization.create_backup")
@patch("app.synchronization.list_backups")
def test_synchronization_succeeds(mock_list, mock_create):
    mock_list.return_value = [source_backup()]
    mock_create.return_value = target_backup()

    result = synchronize_backup("Cloud A", "Cloud B", "important-file")

    assert result["status"] == "SUCCESS"
    assert result["source_checksum"] == result["target_checksum"]
    mock_create.assert_called_once_with(
        "fake/source/backup.txt",
        cloud_name="Cloud B",
        file_id="important-file",
    )


@patch("app.synchronization.create_backup")
@patch("app.synchronization.list_backups")
def test_synchronization_fails_when_source_backup_missing(
    mock_list, mock_create
):
    mock_list.return_value = []

    result = synchronize_backup("Cloud A", "Cloud B", "important-file")

    assert result["status"] == "FAILED"
    assert "No registered backup" in result["message"]
    mock_create.assert_not_called()


@patch("app.synchronization.create_backup")
@patch("app.synchronization.list_backups")
def test_synchronization_detects_checksum_mismatch(
    mock_list, mock_create
):
    mock_list.return_value = [source_backup()]
    mock_create.return_value = target_backup(checksum="b" * 64)

    result = synchronize_backup("Cloud A", "Cloud B", "important-file")

    assert result["status"] == "FAILED"
    assert "Checksum mismatch" in result["message"]


@patch("app.synchronization.create_backup")
@patch("app.synchronization.list_backups")
def test_synchronization_handles_backup_creation_error(
    mock_list, mock_create
):
    mock_list.return_value = [source_backup()]
    mock_create.side_effect = OSError("Disk unavailable")

    result = synchronize_backup("Cloud A", "Cloud B", "important-file")

    assert result["status"] == "FAILED"
    assert "Could not create target backup" in result["message"]


@patch("app.synchronization.list_backups")
def test_synchronization_rejects_same_cloud(mock_list):
    with pytest.raises(ValueError, match="must be different"):
        synchronize_backup("Cloud A", "Cloud A", "important-file")

    mock_list.assert_not_called()


@patch("app.synchronization.list_backups")
def test_synchronization_rejects_invalid_cloud(mock_list):
    with pytest.raises(ValueError, match="Unsupported source cloud"):
        synchronize_backup("Cloud X", "Cloud B", "important-file")

    mock_list.assert_not_called()
