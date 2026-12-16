
"""Integration tests for the main multi-cloud workflow."""

import app.main as main


def setup_workflow(monkeypatch, tmp_path, risk_by_cloud=None):
    """Set up an isolated workflow with mocked cloud operations."""
    risk_by_cloud = risk_by_cloud or {
        "Cloud A": ("NORMAL", 10.0),
        "Cloud B": ("NORMAL", 15.0),
    }

    source = tmp_path / "sample_data.txt"
    monkeypatch.setattr(main, "DEFAULT_FILE", source)
    monkeypatch.setattr(main, "RECOVERY_DIR", tmp_path / "recovered")
    monkeypatch.setattr(main, "ensure_model_exists", lambda: None)

    monkeypatch.setattr(
        main,
        "run_monitoring_cycle",
        lambda scenario, save_to_csv: [
            {"cloud_name": "Cloud A", "cpu_usage": 30},
            {"cloud_name": "Cloud B", "cpu_usage": 35},
        ],
    )

    def fake_prediction(metrics):
        condition, risk_score = risk_by_cloud[metrics["cloud_name"]]
        return {
            "predicted_condition": condition,
            "risk_score": risk_score,
        }

    monkeypatch.setattr(main, "predict_cloud_condition", fake_prediction)

    monkeypatch.setattr(
        main,
        "evaluate_backup_policy",
        lambda metadata: {
            "file_id": metadata["file_id"],
            "backup_score": 0.9,
            "priority": "CRITICAL",
            "interval_minutes": 5,
        },
    )

    monkeypatch.setattr(
        main,
        "create_backup",
        lambda source_path, cloud_name, file_id: {
            "status": "SUCCESS",
            "backup_path": f"/mock/{cloud_name}/{file_id}.bak",
            "checksum_sha256": "test-checksum",
        },
    )

    monkeypatch.setattr(
        main,
        "synchronize_backup",
        lambda source_cloud, target_cloud, file_id: {
            "status": "SUCCESS",
            "message": "Mock synchronization completed.",
        },
    )

    failover_calls = []

    def fake_failover(**kwargs):
        failover_calls.append(kwargs)
        return {
            "status": "SUCCESS",
            "message": "Mock recovery completed.",
        }

    monkeypatch.setattr(main, "perform_failover", fake_failover)

    return failover_calls


def test_normal_workflow_creates_backup_and_synchronizes(
    monkeypatch, tmp_path
):
    setup_workflow(monkeypatch, tmp_path)

    result = main.run_system()

    assert result["backup"]["status"] == "SUCCESS"
    assert result["synchronization"]["status"] == "SUCCESS"
    assert result["failover"]["status"] == "SKIPPED"
    assert result["backup_destination_cloud"] == "Cloud A"


def test_simulated_failover_uses_synchronized_secondary(
    monkeypatch, tmp_path
):
    failover_calls = setup_workflow(monkeypatch, tmp_path)

    result = main.run_system(simulate_failover=True)

    assert result["backup"]["status"] == "SUCCESS"
    assert result["synchronization"]["status"] == "SUCCESS"
    assert result["failover"]["status"] == "SUCCESS"
    assert len(failover_calls) == 1

    call = failover_calls[0]
    assert call["primary_cloud"] == "Cloud A"
    assert call["secondary_cloud"] == "Cloud B"

    # The simulated failure is an explicit test override, not an ML result.
    assert call["primary_condition"] == "SEVERE_RISK"
    assert call["primary_risk_score"] == 100.0

    # The actual secondary-cloud prediction remains unchanged.
    assert call["secondary_condition"] == "NORMAL"
    assert call["secondary_risk_score"] == 15.0


def test_degraded_clouds_block_backup_and_failover(
    monkeypatch, tmp_path
):
    failover_calls = setup_workflow(
        monkeypatch,
        tmp_path,
        risk_by_cloud={
            "Cloud A": ("SEVERE_RISK", 95.0),
            "Cloud B": ("SEVERE_RISK", 92.0),
        },
    )

    result = main.run_system(simulate_failover=True)

    assert result["backup"]["status"] == "BLOCKED"
    assert result["synchronization"]["status"] == "SKIPPED"
    assert result["failover"]["status"] == "SKIPPED"
    assert result["backup_destination_cloud"] is None
    assert failover_calls == []


def test_failover_is_skipped_if_synchronization_fails(
    monkeypatch, tmp_path
):
    failover_calls = setup_workflow(monkeypatch, tmp_path)

    monkeypatch.setattr(
        main,
        "synchronize_backup",
        lambda source_cloud, target_cloud, file_id: {
            "status": "FAILED",
            "message": "Mock synchronization failure.",
        },
    )

    result = main.run_system(simulate_failover=True)

    assert result["backup"]["status"] == "SUCCESS"
    assert result["synchronization"]["status"] == "FAILED"
    assert result["failover"]["status"] == "SKIPPED"
    assert failover_calls == []

def test_both_unhealthy_clouds_never_attempt_backup(
    monkeypatch, tmp_path
):
    failover_calls = setup_workflow(
        monkeypatch,
        tmp_path,
        risk_by_cloud={
            "Cloud A": ("SEVERE_RISK", 95.0),
            "Cloud B": ("SEVERE_RISK", 98.0),
        },
    )

    backup_calls = []

    def unexpected_backup(source_path, cloud_name, file_id):
        backup_calls.append(cloud_name)
        raise AssertionError(
            "Backup must not be attempted when both clouds are unsafe."
        )

    monkeypatch.setattr(main, "create_backup", unexpected_backup)

    result = main.run_system(simulate_failover=True)

    assert result["backup"]["status"] == "BLOCKED"
    assert result["backup_destination_cloud"] is None
    assert result["synchronization"]["status"] == "SKIPPED"
    assert result["failover"]["status"] == "SKIPPED"

    assert backup_calls == []
    assert failover_calls == []

def test_primary_degraded_triggers_predictive_failover(
    monkeypatch, tmp_path
):
    failover_calls = setup_workflow(
        monkeypatch,
        tmp_path,
        risk_by_cloud={
            "Cloud A": ("SEVERE_RISK", 95.0),
            "Cloud B": ("NORMAL", 10.0),
        },
    )

    monitoring_calls = []

    def fake_monitoring(scenario, save_to_csv):
        monitoring_calls.append({
            "scenario": scenario,
            "save_to_csv": save_to_csv,
        })

        return [
            {"cloud_name": "Cloud A", "cpu_usage": 95},
            {"cloud_name": "Cloud B", "cpu_usage": 35},
        ]

    monkeypatch.setattr(
        main,
        "run_monitoring_cycle",
        fake_monitoring,
    )

    result = main.run_system(
        scenario="primary_degraded",
        file_id="predictive-failover-test",
    )

    assert monitoring_calls == [{
        "scenario": "primary_degraded",
        "save_to_csv": True,
    }]

    assert result["highest_risk_cloud"] == "Cloud A"
    assert result["backup_destination_cloud"] == "Cloud B"
    assert result["backup"]["status"] == "SUCCESS"

    # Cloud A is unsafe, so synchronization to it must be skipped.
    assert result["synchronization"]["status"] == "SKIPPED"

    # Predictive failover must happen without fault injection.
    assert result["failover"]["status"] == "SUCCESS"
    assert len(failover_calls) == 1

    call = failover_calls[0]

    assert call["primary_cloud"] == "Cloud A"
    assert call["secondary_cloud"] == "Cloud B"
    assert call["primary_condition"] == "SEVERE_RISK"
    assert call["primary_risk_score"] == 95.0
    assert call["secondary_condition"] == "NORMAL"
    assert call["secondary_risk_score"] == 10.0

