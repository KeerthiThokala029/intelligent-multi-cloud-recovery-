
import pytest

from app.monitoring import (
    CLOUD_NAMES,
    collect_all_cloud_metrics,
    generate_cloud_metrics,
    run_monitoring_cycle,
)


def test_generates_valid_cloud_metrics():
    record = generate_cloud_metrics("Cloud A")

    assert record["cloud_name"] == "Cloud A"
    assert 0 <= record["cpu_usage"] <= 100
    assert 0 <= record["memory_usage"] <= 100
    assert 0 <= record["storage_usage"] <= 100
    assert 0 <= record["network_usage"] <= 100
    assert record["response_time_ms"] > 0
    assert record["health_status"] in {
        "HEALTHY", "WARNING", "CRITICAL"
    }


def test_collects_both_clouds():
    records = collect_all_cloud_metrics()

    assert len(records) == 2
    assert {r["cloud_name"] for r in records} == set(CLOUD_NAMES)


def test_degraded_scenario_has_high_load():
    record = generate_cloud_metrics("Cloud A", "degraded")

    assert record["cpu_usage"] >= 90
    assert record["memory_usage"] >= 90
    assert record["storage_usage"] >= 85
    assert record["network_usage"] >= 85
    assert record["response_time_ms"] >= 700


def test_invalid_cloud_is_rejected():
    with pytest.raises(ValueError):
        generate_cloud_metrics("Cloud Z")


def test_invalid_scenario_is_rejected():
    with pytest.raises(ValueError):
        generate_cloud_metrics("Cloud A", "unknown")


def test_monitoring_cycle_can_run_without_saving():
    records = run_monitoring_cycle(save_to_csv=False)

    assert len(records) == 2
    assert all("timestamp" in record for record in records)

def test_primary_degraded_scenario_identifies_cloud_a_as_critical():
    records = collect_all_cloud_metrics("primary_degraded")

    cloud_a = next(
        record for record in records
        if record["cloud_name"] == "Cloud A"
    )

    cloud_b = next(
        record for record in records
        if record["cloud_name"] == "Cloud B"
    )

    assert cloud_a["scenario"] == "primary_degraded"
    assert cloud_a["health_status"] == "CRITICAL"
    assert cloud_a["cpu_usage"] >= 90
    assert cloud_a["memory_usage"] >= 90

    assert cloud_b["scenario"] == "primary_degraded"
    assert cloud_b["health_status"] == "HEALTHY"


def test_primary_degraded_scenario_preserves_both_cloud_records():
    records = collect_all_cloud_metrics("primary_degraded")

    assert len(records) == 2
    assert {record["cloud_name"] for record in records} == {
        "Cloud A",
        "Cloud B",
    }


def test_monitoring_cycle_supports_primary_degraded_without_saving():
    records = run_monitoring_cycle(
        scenario="primary_degraded",
        save_to_csv=False,
    )

    assert len(records) == 2
    assert all(
        record["scenario"] == "primary_degraded"
        for record in records
    )
