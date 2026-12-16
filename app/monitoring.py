
from __future__ import annotations

import random
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
METRICS_FILE = DATA_DIR / "cloud_metrics.csv"

CLOUD_NAMES = ["Cloud A", "Cloud B"]

SCENARIOS = {
    "normal",
    "high_load",
    "degraded",
    "primary_degraded",
}


def generate_cloud_metrics(
    cloud_name: str,
    scenario: str = "normal",
) -> dict:
    """Generate simulated resource metrics for a cloud provider."""

    if cloud_name not in CLOUD_NAMES:
        raise ValueError(
            f"Unknown cloud: {cloud_name}. "
            f"Choose one of {CLOUD_NAMES}."
        )

    if scenario not in {"normal", "high_load", "degraded"}:
        raise ValueError(
            "Scenario must be normal, high_load, or degraded."
        )

    if scenario == "normal":
        cpu = random.uniform(20, 60)
        memory = random.uniform(25, 65)
        storage = random.uniform(20, 70)
        network = random.uniform(15, 60)
        response_time = random.uniform(50, 180)

    elif scenario == "high_load":
        cpu = random.uniform(75, 98)
        memory = random.uniform(75, 95)
        storage = random.uniform(60, 90)
        network = random.uniform(70, 98)
        response_time = random.uniform(200, 700)

    else:
        cpu = random.uniform(90, 100)
        memory = random.uniform(90, 100)
        storage = random.uniform(85, 100)
        network = random.uniform(85, 100)
        response_time = random.uniform(700, 2000)

    if (
        cpu >= 90
        or memory >= 95
        or response_time >= 1000
    ):
        health_status = "CRITICAL"

    elif (
        cpu >= 75
        or memory >= 80
        or response_time >= 300
    ):
        health_status = "WARNING"

    else:
        health_status = "HEALTHY"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cloud_name": cloud_name,
        "cpu_usage": round(cpu, 2),
        "memory_usage": round(memory, 2),
        "storage_usage": round(storage, 2),
        "network_usage": round(network, 2),
        "response_time_ms": round(response_time, 2),
        "health_status": health_status,
        "scenario": scenario,
    }


def collect_all_cloud_metrics(
    scenario: str = "normal",
) -> list[dict]:
    """
    Collect metrics from both cloud environments.

    normal:
        Cloud A = Normal
        Cloud B = Normal

    high_load:
        Cloud A = High load
        Cloud B = High load

    degraded:
        Cloud A = Degraded
        Cloud B = Normal

    primary_degraded:
        Cloud A = Degraded
        Cloud B = Normal
        Used to demonstrate safe backup/migration to Cloud B.
    """

    if scenario not in SCENARIOS:
        raise ValueError(
            "Scenario must be normal, high_load, degraded, "
            "or primary_degraded."
        )

    records = []

    for cloud_name in CLOUD_NAMES:
        if (
            scenario in {"degraded", "primary_degraded"}
            and cloud_name == "Cloud A"
        ):
            cloud_scenario = "degraded"
        elif scenario in {"degraded", "primary_degraded"}:
            cloud_scenario = "normal"
        else:
            cloud_scenario = scenario

        record = generate_cloud_metrics(
            cloud_name,
            cloud_scenario,
        )

        # Retain the selected overall scenario in the record.
        record["scenario"] = scenario
        records.append(record)

    return records


def save_metrics(records: list[dict]) -> Path:
    """Append cloud metrics to the CSV dataset."""

    if not records:
        raise ValueError("Cannot save an empty metrics list.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    new_data = pd.DataFrame(records)

    if METRICS_FILE.exists() and METRICS_FILE.stat().st_size > 0:
        existing_data = pd.read_csv(METRICS_FILE)

        combined_data = pd.concat(
            [existing_data, new_data],
            ignore_index=True,
        )
    else:
        combined_data = new_data

    combined_data.to_csv(METRICS_FILE, index=False)

    return METRICS_FILE


def run_monitoring_cycle(
    scenario: str = "normal",
    save_to_csv: bool = True,
) -> list[dict]:
    """Collect metrics and optionally save them to CSV."""

    records = collect_all_cloud_metrics(scenario)

    if save_to_csv:
        save_metrics(records)

    return records


if __name__ == "__main__":
    metrics = run_monitoring_cycle("primary_degraded")

    print("\nCLOUD MONITORING RESULTS")
    print("=" * 65)

    for record in metrics:
        print(
            f"{record['cloud_name']}: "
            f"CPU={record['cpu_usage']}%, "
            f"Memory={record['memory_usage']}%, "
            f"Response={record['response_time_ms']} ms, "
            f"Status={record['health_status']}"
        )

    print(f"\nMetrics saved to: {METRICS_FILE}")
