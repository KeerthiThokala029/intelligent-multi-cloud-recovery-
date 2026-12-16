
import hashlib
import json
from pathlib import Path

import pytest

from app import storage_router


class FakeAdapter:
    def __init__(self, content=b"test backup content"):
        self.content = content

    def object_exists(self, object_key):
        return True

    def download_file(self, object_key, destination_path):
        Path(destination_path).write_bytes(self.content)

        return {
            "status": "success",
            "provider": "AWS S3",
            "checksum_sha256": hashlib.sha256(
                self.content
            ).hexdigest(),
        }


@pytest.fixture
def setup_router(monkeypatch, tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(storage_router, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(
        storage_router,
        "REMOTE_HISTORY_PATH",
        data_dir / "remote_backup_history.jsonl",
    )
    monkeypatch.setattr(
        storage_router,
        "_remote_storage_enabled",
        lambda: False,
    )

    return tmp_path


def make_backup_record(file_id="test-001", cloud_name="Cloud A"):
    content = b"sample backup content"

    return {
        "status": "success",
        "file_id": file_id,
        "cloud_name": cloud_name,
        "backup_path": "backups/sample.txt",
        "checksum_sha256": hashlib.sha256(content).hexdigest(),
        "created_at": "2026-11-04T10:00:00",
        "size_bytes": len(content),
    }


def test_write_uses_cloud_a_when_cloud_a_is_active(
    monkeypatch, setup_router
):
    record = make_backup_record()

    monkeypatch.setattr(
        storage_router, "get_active_cloud", lambda: "Cloud A"
    )
    monkeypatch.setattr(
        storage_router, "create_backup", lambda **kwargs: record
    )

    result = storage_router.write_to_active_cloud(
        "sample.txt", file_id="test-001"
    )

    assert result["status"] == "success"
    assert result["active_cloud"] == "Cloud A"
    assert result["file_id"] == "test-001"
    assert result["remote_storage"]["enabled"] is False


def test_write_uses_cloud_b_after_failover(
    monkeypatch, setup_router
):
    record = make_backup_record("test-002", "Cloud B")

    monkeypatch.setattr(
        storage_router, "get_active_cloud", lambda: "Cloud B"
    )
    monkeypatch.setattr(
        storage_router, "create_backup", lambda **kwargs: record
    )

    result = storage_router.write_to_active_cloud(
        "sample.txt", file_id="test-002"
    )

    assert result["active_cloud"] == "Cloud B"
    assert result["file_id"] == "test-002"


def test_read_restores_from_current_active_cloud(
    monkeypatch, setup_router
):
    restore_record = {
        "status": "success",
        "restored_path": "restored.txt",
        "sha256": "abc123",
    }

    monkeypatch.setattr(
        storage_router, "get_active_cloud", lambda: "Cloud A"
    )
    monkeypatch.setattr(
        storage_router, "restore_backup", lambda **kwargs: restore_record.copy()
    )

    result = storage_router.read_from_active_cloud(
        file_id="test-003",
        destination_path="restored.txt",
    )

    assert result["status"] == "success"
    assert result["active_cloud"] == "Cloud A"
    assert result["restored_path"] == "restored.txt"
    assert result["source"] == "LOCAL"


def test_read_does_not_hide_missing_backup(
    monkeypatch, setup_router
):
    monkeypatch.setattr(
        storage_router, "get_active_cloud", lambda: "Cloud A"
    )
    monkeypatch.setattr(
        storage_router, "restore_backup",
        lambda **kwargs: (_ for _ in ()).throw(
            FileNotFoundError("Backup not found")
        ),
    )

    with pytest.raises(FileNotFoundError):
        storage_router.read_from_active_cloud(
            file_id="missing-file",
            destination_path="restored.txt",
        )


def test_write_propagates_backup_errors(
    monkeypatch, setup_router
):
    monkeypatch.setattr(
        storage_router, "get_active_cloud", lambda: "Cloud A"
    )
    monkeypatch.setattr(
        storage_router, "create_backup",
        lambda **kwargs: (_ for _ in ()).throw(
            RuntimeError("Backup failed")
        ),
    )

    with pytest.raises(RuntimeError, match="Backup failed"):
        storage_router.write_to_active_cloud(
            "sample.txt", file_id="test-005"
        )


def test_router_uses_active_cloud_at_operation_time(
    monkeypatch, setup_router
):
    active = {"cloud": "Cloud A"}
    captured = []

    def fake_create_backup(**kwargs):
        captured.append(kwargs["cloud_name"])
        return make_backup_record(
            "test-006", kwargs["cloud_name"]
        )

    monkeypatch.setattr(
        storage_router, "get_active_cloud",
        lambda: active["cloud"],
    )
    monkeypatch.setattr(
        storage_router, "create_backup", fake_create_backup
    )

    storage_router.write_to_active_cloud("sample.txt", "test-006")

    active["cloud"] = "Cloud B"

    storage_router.write_to_active_cloud("sample.txt", "test-006")

    assert captured == ["Cloud A", "Cloud B"]


def write_remote_record(history_path, file_id, content, checksum=None):
    actual_checksum = hashlib.sha256(content).hexdigest()

    record = {
        "status": "SUCCESS",
        "cloud_name": "Cloud B",
        "file_id": file_id,
        "object_key": f"backups/{file_id}/sample.txt",
        "checksum_sha256": checksum or actual_checksum,
        "provider": "AWS S3",
        "created_at": "2026-11-04T10:00:00",
    }

    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(
        json.dumps(record) + "\n",
        encoding="utf-8",
    )


def configure_remote_recovery(monkeypatch, adapter):
    monkeypatch.setattr(
        storage_router, "_remote_storage_enabled", lambda: True
    )
    monkeypatch.setattr(
        storage_router, "get_active_cloud", lambda: "Cloud B"
    )
    monkeypatch.setattr(
        storage_router, "restore_backup",
        lambda **kwargs: (_ for _ in ()).throw(
            FileNotFoundError("Local backup missing")
        ),
    )
    monkeypatch.setattr(
        storage_router, "get_storage_adapter",
        lambda cloud_name: adapter,
    )


def test_remote_only_recovery_when_local_backup_is_missing(
    monkeypatch, setup_router
):
    content = b"remote recovery test content"
    adapter = FakeAdapter(content)

    write_remote_record(
        storage_router.REMOTE_HISTORY_PATH,
        "remote-test-001",
        content,
    )

    configure_remote_recovery(monkeypatch, adapter)

    destination = setup_router / "restored.txt"

    result = storage_router.read_from_active_cloud(
        file_id="remote-test-001",
        destination_path=destination,
    )

    assert result["status"] == "success"
    assert result["source"] == "REMOTE"
    assert result["provider"] == "AWS S3"
    assert destination.read_bytes() == content
    assert result["sha256"] == hashlib.sha256(content).hexdigest()


def test_remote_recovery_rejects_checksum_mismatch(
    monkeypatch, setup_router
):
    content = b"actual remote content"
    incorrect_checksum = hashlib.sha256(
        b"different content"
    ).hexdigest()

    adapter = FakeAdapter(content)

    write_remote_record(
        storage_router.REMOTE_HISTORY_PATH,
        "remote-test-002",
        content,
        checksum=incorrect_checksum,
    )

    configure_remote_recovery(monkeypatch, adapter)

    destination = setup_router / "checksum_failure.txt"

    with pytest.raises(ValueError, match="checksum"):
        storage_router.read_from_active_cloud(
            file_id="remote-test-002",
            destination_path=destination,
        )

    assert not destination.exists()


def test_remote_recovery_does_not_overwrite_existing_destination(
    monkeypatch, setup_router
):
    content = b"remote backup content"
    adapter = FakeAdapter(content)

    write_remote_record(
        storage_router.REMOTE_HISTORY_PATH,
        "remote-test-003",
        content,
    )

    configure_remote_recovery(monkeypatch, adapter)

    destination = setup_router / "existing.txt"
    destination.write_text("original content", encoding="utf-8")

    with pytest.raises(FileExistsError):
        storage_router.read_from_active_cloud(
            file_id="remote-test-003",
            destination_path=destination,
        )

    assert destination.read_text(encoding="utf-8") == "original content"


def test_write_to_explicit_cloud_b(
    monkeypatch, setup_router
):
    record = make_backup_record("explicit-001", "Cloud B")
    captured = {}

    def fake_create_backup(**kwargs):
        captured.update(kwargs)
        return record

    monkeypatch.setattr(
        storage_router, "create_backup", fake_create_backup
    )

    result = storage_router.write_to_cloud(
        source_path="sample.txt",
        cloud_name="Cloud B",
        file_id="explicit-001",
    )

    assert result["status"] == "success"
    assert result["cloud_name"] == "Cloud B"
    assert captured["cloud_name"] == "Cloud B"


def test_write_to_explicit_cloud_a(
    monkeypatch, setup_router
):
    record = make_backup_record("explicit-002", "Cloud A")
    captured = {}

    def fake_create_backup(**kwargs):
        captured.update(kwargs)
        return record

    monkeypatch.setattr(
        storage_router, "create_backup", fake_create_backup
    )

    result = storage_router.write_to_cloud(
        source_path="sample.txt",
        cloud_name="Cloud A",
        file_id="explicit-002",
    )

    assert result["status"] == "success"
    assert result["cloud_name"] == "Cloud A"
    assert captured["cloud_name"] == "Cloud A"


def test_write_to_explicit_cloud_rejects_invalid_cloud(
    setup_router,
):
    with pytest.raises(ValueError, match="Unsupported cloud"):
        storage_router.write_to_cloud(
            source_path="sample.txt",
            cloud_name="Cloud C",
            file_id="explicit-003",
        )