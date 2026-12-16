
"""Reliability tests for primary-cloud failback."""

import app.failback as failback


def setup_failback(monkeypatch, primary=("NORMAL", 10.0),
                   secondary=("NORMAL", 15.0),
                   sync_status="SUCCESS"):
    """Create an isolated failback scenario."""

    active_cloud = {"value": "Cloud B"}
    switch_calls = []
    sync_calls = []

    monkeypatch.setattr(
        failback,
        "get_active_cloud",
        lambda: active_cloud["value"],
    )

    def fake_set_active_cloud(cloud_name):
        switch_calls.append(cloud_name)
        active_cloud["value"] = cloud_name

    monkeypatch.setattr(
        failback,
        "set_active_cloud",
        fake_set_active_cloud,
    )

    monkeypatch.setattr(
        failback,
        "ensure_model_exists",
        lambda: None,
    )

    monkeypatch.setattr(
        failback,
        "run_monitoring_cycle",
        lambda scenario, save_to_csv: [
            {"cloud_name": "Cloud A"},
            {"cloud_name": "Cloud B"},
        ],
    )

    predictions = {
        "Cloud A": primary,
        "Cloud B": secondary,
    }

    def fake_prediction(metrics):
        condition, risk_score = predictions[metrics["cloud_name"]]
        return {
            "predicted_condition": condition,
            "risk_score": risk_score,
        }

    monkeypatch.setattr(
        failback,
        "predict_cloud_condition",
        fake_prediction,
    )

    def fake_synchronize(source_cloud, target_cloud, file_id):
        sync_calls.append({
            "source": source_cloud,
            "target": target_cloud,
            "file_id": file_id,
        })

        return {
            "status": sync_status,
            "message": "Mock synchronization result.",
        }

    monkeypatch.setattr(
        failback,
        "synchronize_backup",
        fake_synchronize,
    )

    return active_cloud, switch_calls, sync_calls


def test_failback_succeeds_and_switches_to_cloud_a(monkeypatch):
    active, switch_calls, sync_calls = setup_failback(monkeypatch)

    result = failback.perform_failback(
        file_id="test-file",
        scenario="normal",
    )

    assert result["status"] == "FAILBACK_SUCCESS"
    assert active["value"] == "Cloud A"
    assert switch_calls == ["Cloud A"]

    assert sync_calls == [{
        "source": "Cloud B",
        "target": "Cloud A",
        "file_id": "test-file",
    }]


def test_failed_synchronization_keeps_cloud_b_active(monkeypatch):
    active, switch_calls, sync_calls = setup_failback(
        monkeypatch,
        sync_status="FAILED",
    )

    result = failback.perform_failback(
        file_id="test-file",
        scenario="normal",
    )

    assert result["status"] == "FAILED"
    assert active["value"] == "Cloud B"
    assert switch_calls == []
    assert len(sync_calls) == 1


def test_unhealthy_primary_blocks_failback(monkeypatch):
    active, switch_calls, sync_calls = setup_failback(
        monkeypatch,
        primary=("SEVERE_RISK", 95.0),
    )

    result = failback.perform_failback(
        file_id="test-file",
        scenario="normal",
    )

    assert result["status"] == "BLOCKED"
    assert active["value"] == "Cloud B"
    assert switch_calls == []
    assert sync_calls == []


def test_failback_not_required_when_cloud_a_is_active(monkeypatch):
    active, switch_calls, sync_calls = setup_failback(monkeypatch)
    active["value"] = "Cloud A"

    result = failback.perform_failback(
        file_id="test-file",
        scenario="normal",
    )

    assert result["status"] == "NOT_REQUIRED"
    assert active["value"] == "Cloud A"
    assert switch_calls == []
    assert sync_calls == []
