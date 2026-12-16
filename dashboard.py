"""Faculty-friendly dashboard for Intelligent Multi-Cloud Data Recovery."""

from __future__ import annotations

import csv
import io
import random
import tempfile
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from app.data_ingestion import (
    ingest_stream,
    list_ingested_files,
    process_ingested_file,
)
from app.chunk_upload_service import (
    build_upload_ui,
    start_upload_service,
)
from app.failure_prediction import predict_cloud_condition
from app.monitoring import run_monitoring_cycle
from app.active_cloud import get_active_cloud


# =========================================================
# 1. PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Intelligent Multi-Cloud Recovery",
    page_icon="☁️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =========================================================
# 2. SESSION STATE
# =========================================================

DEFAULTS = {
    "monitoring_data": None,
    "prediction_results": None,
    "workflow_results": {},
    "last_processed_file_id": None,
    "last_monitoring_scenario": None,
    "last_ingestion_results": [],
    "failover_cloud_transitions": {},
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


IMPORTANCE_LEVELS = {
    "Low": 1,
    "Medium": 3,
    "High": 5,
}


@st.cache_resource
def get_chunk_upload_token():
    return start_upload_service()


# =========================================================
# 3. RECORDED LOCAL BENCHMARK RESULTS
# =========================================================

# These are recorded local synthetic-data measurements.
# They are not live Azure/AWS network measurements.

BENCHMARK_RESULTS = [
    {
        "Test": "10 MB",
        "Size_MB": 10,
        "Ingestion_Time": 0.027,
        "Workflow_Time": 2.982,
        "Run": "Initial",
    },
    {
        "Test": "50 MB",
        "Size_MB": 50,
        "Ingestion_Time": 0.083,
        "Workflow_Time": 20.198,
        "Run": "Initial",
    },
    {
        "Test": "100 MB",
        "Size_MB": 100,
        "Ingestion_Time": 0.193,
        "Workflow_Time": 3.964,
        "Run": "Initial",
    },
    {
        "Test": "200 MB",
        "Size_MB": 200,
        "Ingestion_Time": 0.486,
        "Workflow_Time": 4.547,
        "Run": "Initial",
    },
    {
        "Test": "500 MB",
        "Size_MB": 500,
        "Ingestion_Time": 0.753,
        "Workflow_Time": 6.189,
        "Run": "Initial",
    },
    {
        "Test": "500 MB",
        "Size_MB": 500,
        "Ingestion_Time": 0.790,
        "Workflow_Time": 6.228,
        "Run": "Repeat 1",
    },
    {
        "Test": "500 MB",
        "Size_MB": 500,
        "Ingestion_Time": 0.907,
        "Workflow_Time": 6.049,
        "Run": "Repeat 2",
    },
    {
        "Test": "500 MB",
        "Size_MB": 500,
        "Ingestion_Time": 1.345,
        "Workflow_Time": 6.444,
        "Run": "Repeat 3",
    },
]


# =========================================================
# 4. HELPER FUNCTIONS
# =========================================================

def refresh_catalog() -> list[dict]:
    try:
        return list_ingested_files()
    except Exception as error:
        st.error(f"Unable to read ingestion catalog: {error}")
        return []


def format_size(size_bytes: int | float) -> str:
    size = float(size_bytes or 0)

    if size >= 1024 ** 3:
        return f"{size / (1024 ** 3):.2f} GB"
    if size >= 1024 ** 2:
        return f"{size / (1024 ** 2):.2f} MB"
    if size >= 1024:
        return f"{size / 1024:.2f} KB"

    return f"{size:.0f} bytes"


def display_file_name(item: dict) -> str:
    """Display the original filename without modifying its metadata."""
    return str(item.get("file_name") or "Unnamed file")


def normalize_workflow_status(item: dict) -> str:
    """Return a recognized workflow status without assuming success."""

    status = str(
        item.get("workflow_status") or "NOT_PROCESSED"
    ).strip().upper()

    if not status or status in {"NONE", "NULL"}:
        return "NOT_PROCESSED"

    recognized = {
        "SUCCESS",
        "FAILED",
        "BLOCKED",
        "NOT_PROCESSED",
    }

    if status in recognized:
        return status

    return "UNKNOWN"


def get_workflow_counts(catalog: list[dict]) -> dict:
    counts = {
        "SUCCESS": 0,
        "FAILED": 0,
        "BLOCKED": 0,
        "NOT_PROCESSED": 0,
        "UNKNOWN": 0,
    }

    for item in catalog:
        status = normalize_workflow_status(item)
        counts[status] += 1

    return counts


def get_processed_file_count(catalog: list[dict]) -> int:
    """Count records with a recognized completed workflow result."""

    completed_statuses = {"SUCCESS", "FAILED", "BLOCKED"}

    return sum(
        normalize_workflow_status(item) in completed_statuses
        for item in catalog
    )


def get_latest_workflow(file_id: str | None = None):
    results = st.session_state.workflow_results

    if file_id:
        return results.get(file_id)

    last_id = st.session_state.last_processed_file_id

    if last_id:
        return results.get(last_id)

    if results:
        return list(results.values())[-1]

    return None


def get_active_cloud_safely() -> str:
    try:
        return get_active_cloud()
    except Exception as error:
        st.warning(f"Unable to read active cloud: {error}")
        return "Status unavailable"


def display_cloud_metrics(records: list[dict]) -> None:
    if not records:
        st.info("No monitoring records are available.")
        return

    frame = pd.DataFrame(records)

    columns = [
        "cloud_name",
        "cpu_usage",
        "memory_usage",
        "storage_usage",
        "network_usage",
        "response_time_ms",
        "health_status",
    ]

    available = [column for column in columns if column in frame.columns]

    st.dataframe(
        frame[available],
        use_container_width=True,
        hide_index=True,
    )


def display_cloud_charts(records: list[dict]) -> None:
    if not records:
        st.info("Run a monitoring cycle to generate cloud charts.")
        return

    frame = pd.DataFrame(records)

    metric_columns = [
        "cpu_usage",
        "memory_usage",
        "storage_usage",
        "network_usage",
    ]

    available = [
        column for column in metric_columns
        if column in frame.columns
    ]

    if available and "cloud_name" in frame.columns:
        chart_data = frame.set_index("cloud_name")[available]
        st.subheader("Cloud Resource Utilization")
        st.bar_chart(chart_data)

    if (
        "response_time_ms" in frame.columns
        and "cloud_name" in frame.columns
    ):
        response_data = frame.set_index("cloud_name")[
            ["response_time_ms"]
        ]
        st.subheader("Cloud Response Time")
        st.bar_chart(response_data)


def display_workflow_summary(result: dict) -> None:
    workflow = result.get("workflow", {})
    backup = workflow.get("backup", {})
    policy = workflow.get("policy", {})
    synchronization = workflow.get("synchronization", {})
    failover = workflow.get("failover", {})

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Backup Status",
        str(backup.get("status", "UNKNOWN")).upper(),
    )
    col2.metric(
        "Backup Priority",
        policy.get("priority", "N/A"),
    )
    col3.metric(
        "Synchronization",
        str(synchronization.get("status", "UNKNOWN")).upper(),
    )
    col4.metric(
        "Failover",
        str(failover.get("status", "UNKNOWN")).upper(),
    )

    st.write(
        "**Backup destination:**",
        workflow.get("backup_destination_cloud") or "Not selected",
    )

    # Targeted improvement:
    # Compare the actual cloud risk scores.
    # If both scores are equal, display Equal Risk instead of
    # incorrectly identifying one cloud as the highest-risk cloud.
    cloud_results = workflow.get("cloud_results", [])

    risk_scores = {}

    for cloud in cloud_results:
        cloud_name = cloud.get("cloud_name")
        risk_score = cloud.get("risk_score")

        if cloud_name is not None and risk_score is not None:
            try:
                risk_scores[cloud_name] = float(risk_score)
            except (TypeError, ValueError):
                continue

    if len(risk_scores) >= 2:
        highest_score = max(risk_scores.values())
        lowest_score = min(risk_scores.values())

        if highest_score == lowest_score:
            risk_display = (
                f"Equal Risk — Both clouds: {highest_score:.2f}"
            )
        else:
            highest_risk_cloud = max(
                risk_scores,
                key=risk_scores.get,
            )
            risk_display = (
                f"{highest_risk_cloud} ({highest_score:.2f})"
            )
    else:
        risk_display = workflow.get(
            "highest_risk_cloud",
            "N/A",
        )

    st.write("**Highest-risk comparison:**", risk_display)

    if policy:
        st.write(
            f"**Backup score:** {policy.get('backup_score', 'N/A')} "
            f"| **Recommended interval:** "
            f"{policy.get('interval_minutes', 'N/A')} minutes"
        )

    if backup.get("checksum_sha256"):
        st.write("**Backup SHA-256:**")
        st.code(backup["checksum_sha256"])

    remote = backup.get("remote_storage", {})

    if remote:
        st.write("**Remote storage details:**")
        st.json(remote)

    with st.expander("View complete workflow result"):
        st.json(workflow)


def generate_synthetic_csv(row_count: int):
    temporary_file = tempfile.TemporaryFile(mode="w+b")

    text_stream = io.TextIOWrapper(
        temporary_file,
        encoding="utf-8",
        newline="",
    )

    writer = csv.writer(text_stream)

    writer.writerow([
        "record_id",
        "timestamp",
        "cloud_name",
        "cpu_usage",
        "memory_usage",
        "storage_usage",
        "network_usage",
        "response_time_ms",
        "health_status",
    ])

    rng = random.Random()

    for index in range(row_count):
        cloud_name = "Cloud A" if index % 2 == 0 else "Cloud B"

        scenario = rng.choices(
            ["normal", "high_load", "degraded"],
            weights=[0.65, 0.25, 0.10],
            k=1,
        )[0]

        if scenario == "normal":
            cpu = rng.uniform(20, 60)
            memory = rng.uniform(25, 65)
            storage = rng.uniform(20, 70)
            network = rng.uniform(15, 60)
            response = rng.uniform(50, 180)

        elif scenario == "high_load":
            cpu = rng.uniform(75, 98)
            memory = rng.uniform(75, 95)
            storage = rng.uniform(60, 90)
            network = rng.uniform(70, 98)
            response = rng.uniform(200, 700)

        else:
            cpu = rng.uniform(90, 100)
            memory = rng.uniform(90, 100)
            storage = rng.uniform(85, 100)
            network = rng.uniform(85, 100)
            response = rng.uniform(700, 2000)

        if cpu >= 90 or memory >= 95 or response >= 1000:
            health = "CRITICAL"
        elif cpu >= 75 or memory >= 80 or response >= 300:
            health = "WARNING"
        else:
            health = "HEALTHY"

        writer.writerow([
            index + 1,
            datetime.now(timezone.utc).isoformat(),
            cloud_name,
            round(cpu, 2),
            round(memory, 2),
            round(storage, 2),
            round(network, 2),
            round(response, 2),
            health,
        ])

    text_stream.flush()
    text_stream.detach()
    temporary_file.seek(0)

    return temporary_file


def get_sync_location(synchronization: dict, candidates: tuple) -> str:
    """Read a synchronization location only when the workflow provides it."""

    for key in candidates:
        value = synchronization.get(key)
        if value:
            return str(value)

    return "Not provided by workflow"


# =========================================================
# 5. CUSTOM STYLING
# =========================================================

st.markdown(
    """
    <style>
    .stApp {
        background-color: #F4F7FC;
        color: #263B5B;
    }

    [data-testid="stHeader"] {
        background-color: #F4F7FC;
    }

    [data-testid="stSidebar"] {
        background-color: #252832;
    }

    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: #FFFFFF;
    }

    [data-testid="stMain"] h1,
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3,
    [data-testid="stMain"] h4 {
        color: #173765;
    }

    [data-testid="stMain"] p,
    [data-testid="stMain"] label {
        color: #263B5B;
    }

    .main-title {
        background: linear-gradient(100deg, #142D59, #2457A6);
        padding: 28px 30px;
        border-radius: 15px;
        margin-bottom: 24px;
    }

    .main-title h1 {
        color: #FFFFFF !important;
        font-size: 32px;
        margin-bottom: 8px;
    }

    .main-title p {
        color: #E1EAFE !important;
        font-size: 15px;
    }

    .section-heading {
        color: #18345F !important;
        font-size: 23px;
        font-weight: 700;
        margin-top: 12px;
        margin-bottom: 16px;
    }

    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        padding: 14px;
        border-radius: 10px;
    }

    div.stButton > button {
        border-radius: 8px;
        font-weight: 600;
    }

    [data-testid="stDataFrame"],
    [data-testid="stExpander"] {
        background-color: #FFFFFF;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 6. HEADER
# =========================================================

st.markdown(
    """
    <div class="main-title">
        <h1>Intelligent Multi-Cloud Recovery</h1>
        <p>
            Intelligent Failure Prediction |
            Frequency-Based Backup |
            Automated Data Recovery
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 7. SIDEBAR
# =========================================================

st.sidebar.markdown(
    """
    <h2 style="color:white; font-size:21px;">
        MULTI-CLOUD SYSTEM
    </h2>
    <p style="color:#B9C7DC; font-size:12px;">
        Cloud Protection and Recovery Platform
    </p>
    """,
    unsafe_allow_html=True,
)

st.sidebar.markdown("---")

selected_page = st.sidebar.radio(
    "NAVIGATION",
    [
        "Overview",
        "Data Upload",
        "Cloud Monitoring",
        "Failure Prediction",
        "Intelligent Backup",
        "Cloud Migration",
        "Failover & Recovery",
        "Data Integrity",
        "Performance & Benchmarks",
        "Activity Logs",
    ],
)

st.sidebar.markdown("---")

active_cloud = get_active_cloud_safely()

st.sidebar.markdown("### Active Cloud")
st.sidebar.info(active_cloud)

st.sidebar.caption("Intelligent Multi-Cloud Recovery")

catalog = refresh_catalog()


# =========================================================
# 8. OVERVIEW
# =========================================================

if selected_page == "Overview":

    st.markdown(
        '<div class="section-heading">System Overview</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Monitor both cloud environments, predict potential failures, "
        "and manage intelligent data protection."
    )

    total_files = len(catalog)

    total_bytes = sum(
        int(item.get("size_bytes", 0) or 0)
        for item in catalog
    )

    processed_files = get_processed_file_count(catalog)

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Cloud Environments", "2")
    col2.metric("Ingested Files", total_files)
    col3.metric("Processed Files", processed_files)
    col4.metric("Ingested Data", format_size(total_bytes))

    st.markdown("---")
    st.subheader("Current Cloud Status")

    cloud1, cloud2 = st.columns(2)

    with cloud1:
        st.markdown(
            """
            <div style="background:white;border:1px solid #E2E8F0;
            padding:20px;border-radius:12px;">
                <b>PRIMARY CLOUD</b>
                <h2 style="color:#18345F;">Cloud A</h2>
                <span>Main storage environment</span>
                <p>Configured adapter: Azure Blob Storage</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with cloud2:
        st.markdown(
            """
            <div style="background:white;border:1px solid #E2E8F0;
            padding:20px;border-radius:12px;">
                <b>SECONDARY CLOUD</b>
                <h2 style="color:#18345F;">Cloud B</h2>
                <span>Backup and recovery environment</span>
                <p>Configured adapter: S3-compatible storage</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.metric("Currently Active Cloud", active_cloud)

    st.markdown("---")
    st.subheader("Latest Monitoring Results")

    if st.session_state.monitoring_data:
        display_cloud_metrics(st.session_state.monitoring_data)
        display_cloud_charts(st.session_state.monitoring_data)
    else:
        st.info("Run Cloud Monitoring to view current resource metrics.")

    st.markdown("---")
    st.subheader("Backup Workflow Summary")

    workflow_counts = get_workflow_counts(catalog)

    a, b, c, d, e = st.columns(5)

    a.metric("Successful", workflow_counts["SUCCESS"])
    b.metric("Failed", workflow_counts["FAILED"])
    c.metric("Blocked", workflow_counts["BLOCKED"])
    d.metric("Not Processed", workflow_counts["NOT_PROCESSED"])
    e.metric("Unknown", workflow_counts["UNKNOWN"])

    st.markdown("---")
    st.subheader("Latest Ingested Files")

    if catalog:
        overview_rows = [
            {
                "File": display_file_name(item),
                "Size": format_size(item.get("size_bytes", 0)),
                "Importance": item.get("importance"),
                "Workflow": normalize_workflow_status(item),
            }
            for item in catalog[:8]
        ]

        st.dataframe(
            pd.DataFrame(overview_rows),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No files have been ingested yet.")

    st.caption(
        "Cloud metrics are generated by the current monitoring module. "
        "Live provider telemetry and remote storage require production "
        "cloud configuration."
    )
# =========================================================
# 9. DATA UPLOAD
# =========================================================

elif selected_page == "Data Upload":

    st.markdown(
        '<div class="section-heading">Data Ingestion Centre</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Upload multiple files or generate a synthetic cloud dataset. "
        "Files are streamed into the ingestion staging area and catalogued."
    )

    st.markdown("---")
    st.subheader("A. Upload Your Files")

    upload_col1, upload_col2 = st.columns(2)

    with upload_col1:
        upload_importance_label = st.selectbox(
            "Data Importance",
            ["Low", "Medium", "High"],
            index=1,
            key="upload_importance",
        )

    with upload_col2:
        upload_changes = st.number_input(
            "Expected Modifications Per Day",
            min_value=0.0,
            max_value=1000000.0,
            value=1.0,
            step=1.0,
            key="upload_changes",
        )

    st.write(
        "Select files for chunk-based uploading. "
        "Files are transferred in smaller parts and streamed "
        "into the existing ingestion pipeline."
    )

    try:
        upload_token = get_chunk_upload_token()

        upload_html = build_upload_ui(
            token=upload_token,
            importance=IMPORTANCE_LEVELS[upload_importance_label],
            changes_per_day=upload_changes,
        )

        components.html(
            upload_html,
            height=450,
            scrolling=True,
        )

    except Exception as error:
        st.error(f"Upload service error: {error}")

    if st.button(
        "Refresh Ingestion Catalog",
        use_container_width=True,
        key="refresh_chunk_upload_catalog",
    ):
        st.rerun()

    st.markdown("---")
    st.subheader("B. Generate Synthetic Big-Data Dataset")

    st.write(
        "Generate a CSV dataset containing simulated cloud resource metrics. "
        "Rows are written incrementally to a temporary file before ingestion."
    )

    generation_col1, generation_col2 = st.columns(2)

    with generation_col1:
        synthetic_rows = st.number_input(
            "Number of records",
            min_value=100,
            max_value=500000,
            value=10000,
            step=1000,
            key="synthetic_rows",
        )

    with generation_col2:
        synthetic_importance_label = st.selectbox(
            "Synthetic Dataset Importance",
            ["Low", "Medium", "High"],
            index=1,
            key="synthetic_importance",
        )

    synthetic_changes = st.number_input(
        "Expected Dataset Modifications Per Day",
        min_value=0.0,
        max_value=1000000.0,
        value=10.0,
        step=1.0,
        key="synthetic_changes",
    )

    if st.button(
        "Generate and Ingest Dataset",
        type="primary",
        use_container_width=True,
    ):
        temporary_file = None

        try:
            with st.spinner(
                f"Generating {int(synthetic_rows):,} records..."
            ):
                temporary_file = generate_synthetic_csv(
                    int(synthetic_rows)
                )

                result = ingest_stream(
                    temporary_file,
                    filename=(
                        f"synthetic_cloud_metrics_"
                        f"{int(synthetic_rows)}_records.csv"
                    ),
                    importance=IMPORTANCE_LEVELS[
                        synthetic_importance_label
                    ],
                    changes_per_day=synthetic_changes,
                )

            st.success("Synthetic dataset generated and ingested.")
            st.write("**File ID:**", result["file_id"])
            st.write("**Records:**", f"{int(synthetic_rows):,}")
            st.write("**File size:**", format_size(result["size_bytes"]))
            st.write("**SHA-256:**")
            st.code(result["sha256"])

            st.rerun()

        except Exception as error:
            st.error(f"Dataset generation failed: {error}")

        finally:
            if temporary_file is not None:
                temporary_file.close()

    st.markdown("---")
    st.subheader("C. Ingestion Catalog")

    if catalog:
        catalog_rows = [
            {
                "File ID": item.get("file_id", "")[:8],
                "File Name": display_file_name(item),
                "Size": format_size(item.get("size_bytes", 0)),
                "Importance": item.get("importance"),
                "Changes / Day": item.get("changes_per_day"),
                "Ingestion": item.get("ingestion_status"),
                "Workflow": normalize_workflow_status(item),
            }
            for item in catalog
        ]

        st.dataframe(
            pd.DataFrame(catalog_rows),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No ingested files are available yet.")


# =========================================================
# 10. CLOUD MONITORING
# =========================================================

elif selected_page == "Cloud Monitoring":

    st.markdown(
        '<div class="section-heading">Cloud Monitoring</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Collect CPU, memory, storage, network utilization "
        "and response time across both cloud environments."
    )

    scenario = st.selectbox(
        "Monitoring Scenario",
        ["normal", "high_load", "degraded"],
        format_func=lambda value: {
            "normal": "Normal Conditions",
            "high_load": "High Load",
            "degraded": "Degraded Conditions",
        }[value],
    )

    if st.button("Run Monitoring Cycle", type="primary"):
        try:
            with st.spinner("Collecting cloud metrics..."):
                records = run_monitoring_cycle(
                    scenario=scenario,
                    save_to_csv=True,
                )

            st.session_state.monitoring_data = records
            st.session_state.last_monitoring_scenario = scenario

            st.success("Monitoring cycle completed.")

        except Exception as error:
            st.error(f"Monitoring error: {error}")

    if st.session_state.monitoring_data:
        st.subheader("Latest Monitoring Results")
        display_cloud_metrics(st.session_state.monitoring_data)
        display_cloud_charts(st.session_state.monitoring_data)
# =========================================================
# 11. FAILURE PREDICTION
# =========================================================

elif selected_page == "Failure Prediction":

    st.markdown(
        '<div class="section-heading">ML Failure Prediction</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Predict cloud conditions using the saved Random Forest model."
    )

    scenario_labels = {
        "normal": "Normal",
        "high_load": "High Load",
        "degraded": "Degraded",
        "primary_degraded": "Primary Degraded",
    }

    selected_scenario = st.selectbox(
        "Monitoring Scenario",
        options=list(scenario_labels.keys()),
        format_func=lambda value: scenario_labels[value],
        key="failure_prediction_scenario",
    )

    st.caption(
        "Choose a scenario to simulate cloud conditions before "
        "running the Random Forest prediction."
    )

    if st.button("Collect Metrics and Predict", type="primary"):
        try:
            with st.spinner("Collecting metrics and predicting risk..."):
                records = run_monitoring_cycle(
                    scenario=selected_scenario,
                    save_to_csv=True,
                )

                predictions = []

                for record in records:
                    prediction = predict_cloud_condition(record)

                    predictions.append({
                        "cloud_name": record["cloud_name"],
                        "health_status": record["health_status"],
                        "predicted_condition": prediction[
                            "predicted_condition"
                        ],
                        "risk_score": prediction["risk_score"],
                        "class_probabilities": prediction[
                            "class_probabilities"
                        ],
                    })

                st.session_state.monitoring_data = records
                st.session_state.prediction_results = predictions
                st.session_state.prediction_scenario = selected_scenario

            st.success("Failure predictions completed.")

        except FileNotFoundError:
            st.error(
                "The trained model was not found. "
                "Run `python -m app.failure_prediction` in PowerShell "
                "to generate and train the model."
            )

        except Exception as error:
            st.error(f"Prediction error: {error}")

    predictions = st.session_state.prediction_results

    if predictions:
        previous_scenario = st.session_state.get(
            "prediction_scenario",
            "normal",
        )

        st.info(
            f"Prediction results for: "
            f"{scenario_labels.get(previous_scenario, previous_scenario)}"
        )

        for prediction in predictions:
            st.markdown(f"### {prediction['cloud_name']}")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Predicted Condition",
                prediction["predicted_condition"],
            )

            col2.metric(
                "Failure Risk Index",
                f"{prediction['risk_score']:.2f}/100",
            )

            col3.metric(
                "Monitoring Health",
                prediction["health_status"],
            )

            st.write("**Class probabilities:**")
            st.json(prediction["class_probabilities"])

        st.caption(
            "The risk score is a model-derived index from synthetic training "
            "conditions. It is not a calibrated probability of real-world failure."
        )


# =========================================================
# 12. INTELLIGENT BACKUP
# =========================================================

elif selected_page == "Intelligent Backup":

    st.markdown(
        '<div class="section-heading">Intelligent Backup Processing</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Process ingested files through the existing backup policy, "
        "cloud-risk selection and storage workflow."
    )

    available_files = [
        item for item in catalog
        if item.get("ingestion_status") == "STAGED"
    ]

    if not available_files:
        st.info("Ingest at least one file before starting backup processing.")

    else:
        file_lookup = {
            item["file_id"]: item for item in available_files
        }

        selected_file_id = st.selectbox(
            "Choose an ingested file",
            list(file_lookup.keys()),
            format_func=lambda file_id: (
                f"{display_file_name(file_lookup[file_id])} "
                f"({format_size(file_lookup[file_id]['size_bytes'])})"
            ),
        )

        selected_file = file_lookup[selected_file_id]

        st.write("**Importance:**", selected_file["importance"], "/5")
        st.write(
            "**Expected changes per day:**",
            selected_file["changes_per_day"],
        )
        st.write("**Original SHA-256:**")
        st.code(selected_file["sha256"])

        backup_scenario = st.selectbox(
            "Cloud monitoring scenario for this workflow",
            ["normal", "high_load", "degraded"],
            key="backup_scenario",
        )

        if st.button(
            "Run Intelligent Backup",
            type="primary",
            use_container_width=True,
        ):
            try:
                with st.spinner(
                    "Running monitoring, prediction, backup and synchronization..."
                ):
                    result = process_ingested_file(
                        selected_file_id,
                        scenario=backup_scenario,
                        simulate_failover=False,
                    )

                st.session_state.workflow_results[
                    selected_file_id
                ] = result

                st.session_state.last_processed_file_id = selected_file_id

                st.success("Backup workflow execution finished.")

            except Exception as error:
                st.error(f"Backup workflow failed: {error}")

        workflow_result = get_latest_workflow(selected_file_id)

        if workflow_result:
            st.markdown("---")
            st.subheader("Workflow Results")
            display_workflow_summary(workflow_result)


# =========================================================
# 13. CLOUD MIGRATION
# =========================================================

elif selected_page == "Cloud Migration":

    st.markdown(
        '<div class="section-heading">Cross-Cloud Synchronization</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Review synchronization results returned by the backup workflow. "
        "The system synchronizes only when the other cloud meets its safety criteria."
    )

    workflow_result = get_latest_workflow()

    if workflow_result:
        workflow = workflow_result.get("workflow", {})
        synchronization = workflow.get("synchronization", {})

        st.subheader("Backup Destination")
        st.metric(
            "Initial Backup Stored In",
            workflow.get("backup_destination_cloud") or "Not provided",
        )

        st.markdown("---")
        st.subheader("Synchronization Details")

        st.metric(
            "Synchronization Status",
            str(synchronization.get("status", "UNKNOWN")).upper(),
        )

        st.write(
            synchronization.get(
                "message",
                "No synchronization message was returned.",
            )
        )

        source_cloud = get_sync_location(
            synchronization,
            ("source_cloud", "source", "from_cloud"),
        )

        target_cloud = get_sync_location(
            synchronization,
            ("target_cloud", "destination_cloud", "target", "to_cloud"),
        )

        col1, col2 = st.columns(2)

        col1.metric("Synchronization Source", source_cloud)
        col2.metric("Synchronization Target", target_cloud)

        st.caption(
            "The backup destination and synchronization source/target "
            "are separate workflow details."
        )

        with st.expander("View complete synchronization details"):
            st.json(synchronization)

    else:
        st.info(
            "Run an intelligent backup first. Synchronization results "
            "will appear here after the workflow executes."
        )


# =========================================================
# 14. FAILOVER AND RECOVERY
# =========================================================

elif selected_page == "Failover & Recovery":

    st.markdown(
        '<div class="section-heading">Failover & Recovery</div>',
        unsafe_allow_html=True,
    )

    st.metric("Currently Active Cloud", get_active_cloud_safely())

    st.warning(
        "This action runs a simulated failover test. It performs a new "
        "backup and synchronization workflow before injecting a simulated "
        "primary-cloud failure. Use a test file."
    )

    available_files = [
        item for item in catalog
        if item.get("ingestion_status") == "STAGED"
    ]

    if not available_files:
        st.info("Ingest a test file before running failover.")

    else:
        file_lookup = {
            item["file_id"]: item for item in available_files
        }

        failover_file_id = st.selectbox(
            "Select test file",
            list(file_lookup.keys()),
            format_func=lambda file_id: display_file_name(
                file_lookup[file_id]
            ),
            key="failover_file",
        )

        failover_scenario = st.selectbox(
            "Monitoring scenario",
            ["normal", "high_load"],
            key="failover_scenario",
        )

        confirm_failover = st.checkbox(
            "I understand this runs a simulated failover test."
        )

        if st.button(
            "Run Failover Test",
            type="primary",
            disabled=not confirm_failover,
            use_container_width=True,
        ):
            try:
                # Capture the active cloud immediately before the test.
                active_cloud_before = get_active_cloud_safely()

                with st.spinner(
                    "Running backup, synchronization and failover test..."
                ):
                    result = process_ingested_file(
                        failover_file_id,
                        scenario=failover_scenario,
                        simulate_failover=True,
                    )

                # Capture the active cloud immediately after the test.
                active_cloud_after = get_active_cloud_safely()

                # Save the transition so it remains visible after reruns.
                st.session_state.failover_cloud_transitions[
                    failover_file_id
                ] = {
                    "before": active_cloud_before,
                    "after": active_cloud_after,
                }

                st.session_state.workflow_results[
                    failover_file_id
                ] = result

                st.session_state.last_processed_file_id = failover_file_id

                failover_result = result["workflow"].get("failover", {})

                # The actual failover function returns FAILOVER_SUCCESS.
                # Accept both successful status values.
                if str(failover_result.get("status", "")).upper() in {
                    "SUCCESS",
                    "FAILOVER_SUCCESS",
                }:
                    st.success("Simulated failover completed successfully.")
                else:
                    st.warning(
                        "Failover did not complete successfully. "
                        "Review the returned workflow status."
                    )

            except Exception as error:
                st.error(f"Failover test failed: {error}")

        # Display the saved active-cloud transition.
        transition = st.session_state.failover_cloud_transitions.get(
            failover_file_id
        )

        if transition:
            st.markdown("---")
            st.subheader("Active Cloud Transition")

            before_cloud = transition["before"]
            after_cloud = transition["after"]

            col1, col2 = st.columns(2)

            col1.metric(
                "Active Cloud Before Test",
                before_cloud,
            )

            col2.metric(
                "Active Cloud After Test",
                after_cloud,
                delta=(
                    after_cloud
                    if before_cloud != after_cloud
                    else None
                ),
            )

            if before_cloud != after_cloud:
                st.success(
                    f"Cloud transition: {before_cloud} → {after_cloud}"
                )
            else:
                st.info(
                    f"No active-cloud change. {after_cloud} remained active."
                )

        workflow_result = get_latest_workflow(failover_file_id)

        if workflow_result:
            st.markdown("---")
            st.subheader("Failover Test Result")
            display_workflow_summary(workflow_result)


# =========================================================
# 15. DATA INTEGRITY
# =========================================================

elif selected_page == "Data Integrity":

    st.markdown(
        '<div class="section-heading">SHA-256 Data Integrity</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Compare the SHA-256 checksum calculated during ingestion "
        "with the checksum returned by the backup storage workflow."
    )

    processed_files = [
        item for item in catalog
        if item.get("file_id") in st.session_state.workflow_results
    ]

    if not processed_files:
        st.info(
            "Process an ingested file through Intelligent Backup first. "
            "Its checksum comparison will appear here."
        )

    else:
        integrity_lookup = {
            item["file_id"]: item for item in processed_files
        }

        integrity_file_id = st.selectbox(
            "Select a processed file",
            list(integrity_lookup.keys()),
            format_func=lambda file_id: display_file_name(
                integrity_lookup[file_id]
            ),
        )

        original_record = integrity_lookup[integrity_file_id]

        stored_result = st.session_state.workflow_results[
            integrity_file_id
        ]

        backup = stored_result.get("workflow", {}).get("backup", {})

        original_hash = original_record.get("sha256")
        backup_hash = backup.get("checksum_sha256")

        st.write("**Original ingestion checksum:**")
        st.code(original_hash or "Not available")

        st.write("**Backup checksum:**")
        st.code(backup_hash or "Not available")

        if original_hash and backup_hash:
            if original_hash.lower() == backup_hash.lower():
                st.success(
                    "SHA-256 checksums match. The backup workflow returned "
                    "the same checksum as the ingested source."
                )
            else:
                st.error(
                    "Checksum mismatch detected. Do not treat this "
                    "backup as verified."
                )

        else:
            st.warning(
                "Both checksums are not available. "
                "A complete integrity comparison cannot be performed."
            )

        st.caption(
            "This page compares recorded checksums. The comparison alone "
            "does not perform a fresh physical reread of the backup file."
        )


# =========================================================
# 16. PERFORMANCE AND BENCHMARKS
# =========================================================

elif selected_page == "Performance & Benchmarks":

    st.markdown(
        '<div class="section-heading">Performance & Benchmarks</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Recorded large-data ingestion and workflow measurements "
        "from local synthetic-data tests."
    )

    st.info(
        "Test environment: local application and storage workflow. "
        "Remote cloud upload was disabled during these measurements. "
        "These results are not Azure/AWS network throughput measurements."
    )

    benchmark_frame = pd.DataFrame(BENCHMARK_RESULTS)

    benchmark_frame["Size_MB"] = pd.to_numeric(
        benchmark_frame["Size_MB"], errors="coerce"
    )

    benchmark_frame["Ingestion_Time"] = pd.to_numeric(
        benchmark_frame["Ingestion_Time"], errors="coerce"
    )

    benchmark_frame["Workflow_Time"] = pd.to_numeric(
        benchmark_frame["Workflow_Time"], errors="coerce"
    )

    st.subheader("Recorded Test Results")

    display_benchmarks = benchmark_frame.sort_values(
        ["Size_MB", "Run"],
        kind="stable",
    )

    st.dataframe(
        display_benchmarks[
            [
                "Test",
                "Run",
                "Ingestion_Time",
                "Workflow_Time",
            ]
        ].rename(
            columns={
                "Ingestion_Time": "Ingestion Time (seconds)",
                "Workflow_Time": "Workflow Time (seconds)",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("---")
    st.subheader("Ingestion Time by Dataset Size")

    initial_runs = benchmark_frame[
        benchmark_frame["Run"] == "Initial"
    ].copy()

    initial_runs = initial_runs.dropna(
        subset=["Size_MB", "Ingestion_Time", "Workflow_Time"]
    )

    initial_runs = initial_runs.sort_values(
        "Size_MB",
        kind="stable",
    )

    if not initial_runs.empty:

        ingestion_chart = initial_runs[
            ["Test", "Ingestion_Time"]
        ].rename(
            columns={
                "Test": "Dataset Size",
                "Ingestion_Time": "Ingestion Time (seconds)",
            }
        )

        st.bar_chart(
            ingestion_chart,
            x="Dataset Size",
            y="Ingestion Time (seconds)",
        )

        st.markdown("---")
        st.subheader("Complete Workflow Time by Dataset Size")

        workflow_chart = initial_runs[
            ["Test", "Workflow_Time"]
        ].rename(
            columns={
                "Test": "Dataset Size",
                "Workflow_Time": "Workflow Time (seconds)",
            }
        )

        st.bar_chart(
            workflow_chart,
            x="Dataset Size",
            y="Workflow Time (seconds)",
        )

    else:
        st.warning(
            "No valid initial benchmark measurements are available."
        )

    st.markdown("---")
    st.subheader("Repeated 500 MB Tests")

    repeated_runs = benchmark_frame[
        benchmark_frame["Run"].isin(
            ["Repeat 1", "Repeat 2", "Repeat 3"]
        )
    ].copy()

    repeated_runs = repeated_runs.dropna(
        subset=["Ingestion_Time", "Workflow_Time"]
    )

    run_order = {
        "Repeat 1": 1,
        "Repeat 2": 2,
        "Repeat 3": 3,
    }

    repeated_runs["_run_order"] = repeated_runs["Run"].map(run_order)

    repeated_runs = repeated_runs.sort_values(
        "_run_order",
        kind="stable",
    )

    if not repeated_runs.empty:

        average_ingestion = repeated_runs["Ingestion_Time"].mean()
        average_workflow = repeated_runs["Workflow_Time"].mean()

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Repeated Runs",
            len(repeated_runs),
        )

        col2.metric(
            "Average Ingestion Time",
            f"{average_ingestion:.3f} sec",
        )

        col3.metric(
            "Average Workflow Time",
            f"{average_workflow:.3f} sec",
        )

        st.dataframe(
            repeated_runs[
                ["Run", "Ingestion_Time", "Workflow_Time"]
            ].rename(
                columns={
                    "Ingestion_Time": "Ingestion Time (seconds)",
                    "Workflow_Time": "Workflow Time (seconds)",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

        if len(repeated_runs) < 3:
            st.caption(
                "The average currently uses the available measured repeated runs. "
                "The remaining run will be included after it is measured."
            )
        else:
            st.success(
                "Average calculated from all three measured repeated runs."
            )

        repeated_chart = repeated_runs[
            ["Run", "Ingestion_Time", "Workflow_Time"]
        ].rename(
            columns={
                "Run": "Test Run",
                "Ingestion_Time": "Ingestion Time (seconds)",
                "Workflow_Time": "Workflow Time (seconds)",
            }
        )

        st.subheader("500 MB Repeated Run Comparison")

        st.bar_chart(
            repeated_chart,
            x="Test Run",
            y=[
                "Ingestion Time (seconds)",
                "Workflow Time (seconds)",
            ],
        )

    else:
        st.info("No repeated 500 MB measurements are available.")

    st.markdown("---")
    st.subheader("Benchmark Interpretation")

    st.write(
        "- Ingestion time measures the local streaming and staging operation."
    )
    st.write(
        "- Workflow time includes the local backup and synchronization workflow."
    )
    st.write(
        "- The 50 MB workflow measurement is an observed outlier and should "
        "not be treated as representative without further repeated tests."
    )
    st.write(
        "- The synthetic PatternStream and filesystem caching can affect "
        "measured ingestion rates."
    )
    st.write(
        "- More repeated runs are needed for reliable statistical conclusions."
    )


# =========================================================
# 17. ACTIVITY LOGS
# =========================================================

elif selected_page == "Activity Logs":

    st.markdown(
        '<div class="section-heading">Ingestion and Workflow Activity</div>',
        unsafe_allow_html=True,
    )

    st.write(
        "Review the persistent ingestion catalog and its latest workflow status."
    )

    if catalog:
        for item in catalog:
            with st.expander(display_file_name(item)):
                st.write("**File ID:**", item.get("file_id"))
                st.write("**Stored filename:**", item.get("file_name"))
                st.write("**Actual size:**", format_size(item.get("size_bytes", 0)))
                st.write("**Importance:**", item.get("importance"))
                st.write(
                    "**Changes per day:**",
                    item.get("changes_per_day"),
                )
                st.write(
                    "**Ingestion status:**",
                    item.get("ingestion_status"),
                )
                st.write(
                    "**Workflow status:**",
                    normalize_workflow_status(item),
                )
                st.write("**Ingested at:**", item.get("ingested_at"))
                st.write("**SHA-256:**")
                st.code(item.get("sha256", "N/A"))

                if item.get("backup_destination_cloud"):
                    st.write(
                        "**Backup destination:**",
                        item["backup_destination_cloud"],
                    )

                if item.get("workflow_error"):
                    st.error(item["workflow_error"])

    else:
        st.info("No ingestion activity is available yet.")

    if st.button("Refresh Activity Catalog"):
        st.rerun()


# =========================================================
# 18. FOOTER
# =========================================================

st.markdown("---")

st.markdown(
    """
    <div style="text-align:center; color:#718096; padding:10px;">
        Intelligent Multi-Cloud Data Recovery System
        <br>
        Machine Learning | Frequency-Based Backup |
        Multi-Cloud Synchronization | Data Integrity
    </div>
    """,
    unsafe_allow_html=True,
)