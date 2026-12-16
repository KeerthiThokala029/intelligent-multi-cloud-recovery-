
from pathlib import Path

import pytest

import app.failover as failover


def test_failover_restores_from_safe_secondary_cloud(
    tmp_path, monkeypatch
):
    destination = tmp_path / "restored.txt"

    def fake_restore_backup(
        cloud_name, file_id, destination_path
    ):
        Path(destination_path).write_text(
            "recovered data",
            encoding="utf-8",
        )
        return {
            "status": "success",
            "cloud_name": cloud_name,
            "file_id": file_id,
            "restored_path": str(destination_path),
            "sha256": "test-checksum",
        }

    monkeypatch.setattr(
        failover,
        "restore_backup",
        fake_restore_backup,
    )

    result = failover.perform_failover(
        primary_cloud="Cloud A",
        secondary_cloud="Cloud B",
        file_id="important-file",
        destination_path=destination,
        primary_condition="SEVERE_RISK",
        primary_risk_score=100,
        secondary_condition="NORMAL",
        secondary_risk_score=10,
    )

    assert result["status"] == "FAILOVER_SUCCESS"
    assert result["secondary_cloud"] == "Cloud B"
    assert destination.read_text(encoding="utf-8") == "recovered data"


def test_failover_not_required_when_primary_is_safe(
    monkeypatch, tmp_path
):
    def unexpected_restore(**kwargs):
        pytest.fail("Recovery should not be called.")

    monkeypatch.setattr(
        failover,
        "restore_backup",
        unexpected_restore,
    )

    result = failover.perform_failover(
        primary_cloud="Cloud A",
        secondary_cloud="Cloud B",
        file_id="important-file",
        destination_path=tmp_path / "restored.txt",
        primary_condition="NORMAL",
        primary_risk_score=10,
        secondary_condition="NORMAL",
        secondary_risk_score=5,
    )

    assert result["status"] == "NOT_REQUIRED"


def test_failover_blocked_when_secondary_is_unsafe(
    monkeypatch, tmp_path
):
    def unexpected_restore(**kwargs):
        pytest.fail("Unsafe secondary cloud must not be used.")

    monkeypatch.setattr(
        failover,
        "restore_backup",
        unexpected_restore,
    )

    result = failover.perform_failover(
        primary_cloud="Cloud A",
        secondary_cloud="Cloud B",
        file_id="important-file",
        destination_path=tmp_path / "restored.txt",
        primary_condition="SEVERE_RISK",
        primary_risk_score=100,
        secondary_condition="SEVERE_RISK",
        secondary_risk_score=100,
    )

    assert result["status"] == "BLOCKED"


def test_failover_rejects_same_primary_and_secondary_cloud(
    tmp_path
):
    with pytest.raises(ValueError, match="must be different"):
        failover.perform_failover(
            primary_cloud="Cloud A",
            secondary_cloud="Cloud A",
            file_id="important-file",
            destination_path=tmp_path / "restored.txt",
            primary_condition="SEVERE_RISK",
            primary_risk_score=100,
            secondary_condition="NORMAL",
            secondary_risk_score=0,
        )


def test_failover_rejects_invalid_risk_score(tmp_path):
    with pytest.raises(ValueError, match="Risk score"):
        failover.perform_failover(
            primary_cloud="Cloud A",
            secondary_cloud="Cloud B",
            file_id="important-file",
            destination_path=tmp_path / "restored.txt",
            primary_condition="SEVERE_RISK",
            primary_risk_score=101,
            secondary_condition="NORMAL",
            secondary_risk_score=0,
        )



def test_failover_reports_missing_secondary_backup(
    monkeypatch, tmp_path
):
    def missing_backup(**kwargs):
        raise FileNotFoundError("No registered backup found.")

    monkeypatch.setattr(
        failover,
        "restore_backup",
        missing_backup,
    )

    # Isolate this test from actual remote storage.
    monkeypatch.setattr(
        failover,
        "_remote_storage_enabled",
        lambda: False,
    )

    result = failover.perform_failover(
        primary_cloud="Cloud A",
        secondary_cloud="Cloud B",
        file_id="important-file",
        destination_path=tmp_path / "restored.txt",
        primary_condition="SEVERE_RISK",
        primary_risk_score=100,
        secondary_condition="NORMAL",
        secondary_risk_score=0,
    )

    assert result["status"] == "FAILED"
    assert "No registered backup found" in result["message"]

def test_failed_recovery_keeps_primary_cloud_active(
    monkeypatch, tmp_path
):
    from app import active_cloud

    monkeypatch.setattr(
        active_cloud,
        "ACTIVE_CLOUD_FILE",
        tmp_path / "active_cloud.json",
    )

    active_cloud.set_active_cloud("Cloud A")

    def failed_recovery(**kwargs):
        raise OSError("Simulated recovery failure.")

    monkeypatch.setattr(
        failover,
        "restore_backup",
        failed_recovery,
    )

    monkeypatch.setattr(
        failover,
        "_remote_storage_enabled",
        lambda: False,
    )

    result = failover.perform_failover(
        primary_cloud="Cloud A",
        secondary_cloud="Cloud B",
        file_id="important-file",
        destination_path=tmp_path / "restored.txt",
        primary_condition="SEVERE_RISK",
        primary_risk_score=100,
        secondary_condition="NORMAL",
        secondary_risk_score=10,
    )

    assert result["status"] == "FAILED"
    assert "Simulated recovery failure" in result["message"]

    # Failed recovery must never activate the secondary cloud.
    assert active_cloud.get_active_cloud() == "Cloud A"
