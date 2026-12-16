# ☁️ Intelligent Multi-Cloud Data Recovery and Failure Prediction System with Frequency-Based Backup

An intelligent multi-cloud data protection system that combines machine learning-based failure prediction, frequency-based backup prioritization, cloud storage management, and automated data recovery.

The system is designed to improve data availability, monitor cloud resource conditions, identify potential failures, and support reliable data recovery across primary and secondary cloud storage.

---

## 📌 Project Overview

The **Intelligent Multi-Cloud Data Recovery and Failure Prediction System with Frequency-Based Backup** is a Python-based project that integrates cloud monitoring, machine learning, intelligent backup scheduling, and recovery mechanisms.

The system monitors important cloud resource parameters, including CPU usage, memory usage, storage usage, network activity, and response time. A Random Forest machine learning model is used to predict potential cloud failures and estimate risk levels.

Based on data importance, modification frequency, and predicted failure risk, the system prioritizes backup operations. It also incorporates multi-cloud storage management, synchronization, failover, failback, and data integrity verification using SHA-256 hashing.

A Streamlit dashboard provides an interface for monitoring system activity and interacting with the implemented functionalities.

---

## 🏗️ System Architecture

The following architecture illustrates the major components of the proposed system and their interactions, including data ingestion, cloud monitoring, failure prediction, intelligent backup, multi-cloud storage, and recovery operations.

![System Architecture](docs/architecture/system-architecture.jpeg)

---

## ✨ Key Features

### 📊 1. Cloud Resource Monitoring
- Monitors CPU usage.
- Tracks memory utilization.
- Observes storage usage.
- Monitors network activity.
- Tracks response time.
- Evaluates cloud resource conditions.

### 🤖 2. Machine Learning-Based Failure Prediction
- Uses the Random Forest algorithm.
- Analyzes cloud resource parameters.
- Estimates potential failure risk.
- Classifies cloud conditions based on risk levels.

### 🔄 3. Intelligent Frequency-Based Backup
- Considers data importance.
- Evaluates file modification frequency.
- Incorporates predicted failure risk.
- Prioritizes backup operations using the calculated backup priority.

### ☁️ 4. Multi-Cloud Storage Management
- Supports Azure Blob Storage through the Azure storage adapter.
- Supports S3-compatible storage through the S3 storage adapter.
- Uses a storage router to select the appropriate storage adapter.
- Maintains primary and secondary cloud storage roles.

### 🚨 5. Failover and Recovery
- Supports cloud failover operations.
- Implements synchronization between storage locations.
- Supports failback operations.
- Provides data recovery functionality.
- Includes cloud migration and storage management workflows.

### 🔐 6. Data Integrity Verification
- Uses SHA-256 hashing.
- Verifies file integrity.
- Supports integrity checking during data handling and recovery workflows.

### 📈 7. Interactive Streamlit Dashboard
The dashboard provides the following sections:

- Overview
- Data Upload
- Cloud Monitoring
- Failure Prediction
- Intelligent Backup
- Cloud Migration
- Failover & Recovery
- Data Integrity
- Performance & Benchmarks
- Activity Logs

---

## 🛠️ Technologies Used

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Dashboard | Streamlit |
| Machine Learning | Scikit-learn, Random Forest |
| Data Processing | Pandas, NumPy |
| Model Storage | Joblib |
| Primary Cloud Adapter | Azure Blob Storage |
| Secondary Cloud Adapter | S3-compatible storage |
| Cloud Testing | Azurite, Moto |
| Data Integrity | SHA-256 |
| Testing | Pytest |
| Frontend / Upload Support | HTML, JavaScript |

---

## 📂 Project Structure

```text
intelligent-multicloud-recover/
│
├── app/
│   ├── storage_adapters/
│   │   ├── azure_adapter.py
│   │   ├── s3_adapter.py
│   │   ├── base.py
│   │   └── factory.py
│   │
│   ├── active_cloud.py
│   ├── backup_engine.py
│   ├── backup_scheduler.py
│   ├── chunk_upload_service.py
│   ├── cloud_manager.py
│   ├── data_ingestion.py
│   ├── failback.py
│   ├── failover.py
│   ├── failure_prediction.py
│   ├── health_monitor.py
│   ├── main.py
│   ├── monitor_service.py
│   ├── monitoring.py
│   ├── recovery.py
│   ├── storage_router.py
│   └── synchronization.py
│
├── data/
│   ├── cloud_metrics.csv
│   ├── failure_training.csv
│   └── sample_important_data.txt
│
├── docs/
│   └── architecture/
│       └── system-architecture.jpeg
│
├── models/
│   └── failure_prediction_model.joblib
│
├── tests/
│   ├── test_active_cloud.py
│   ├── test_backup_engine.py
│   ├── test_cloud_manager.py
│   ├── test_data_ingestion.py
│   ├── test_failback.py
│   ├── test_failover.py
│   ├── test_failure_prediction.py
│   ├── test_health_monitor.py
│   ├── test_main.py
│   ├── test_monitor_service.py
│   ├── test_monitoring.py
│   ├── test_recovery.py
│   ├── test_storage_adapters.py
│   ├── test_storage_router.py
│   └── test_synchronization.py
│
├── .streamlit/
│   └── config.toml
│
├── dashboard.py
├── batch_test.py
├── large_data_test.py
├── requirements.txt
├── package.json
├── package-lock.json
└── README.md
```

---

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/KeerthiThokala029/intelligent-multi-cloud-recovery-.git
```

### 2. Navigate to the Project Directory

```bash
cd intelligent-multi-cloud-recovery-
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate the Virtual Environment

**Windows PowerShell:**

```powershell
.\venv\Scripts\Activate.ps1
```

### 5. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 6. Install Node.js Dependencies

Node.js is used for the Azurite storage emulator.

```bash
npm install
```

---

## ▶️ Running the Application

Start the Streamlit dashboard:

```bash
streamlit run dashboard.py
```

The dashboard will open in your default browser.

---

## 🧪 Testing

The project includes automated unit and integration tests using Pytest.

Run the complete test suite:

```bash
python -m pytest -q tests
```

**Verified test result:**

- Total tests passed: **103**
- Failed tests: **0**

The complete test suite was successfully executed in the local test environment with the Azurite and Moto storage emulators running.

---

## 🔒 Data Integrity and Security

The system incorporates SHA-256 hashing to support data integrity verification.

Sensitive configuration files, local credentials, virtual environments, temporary uploads, and runtime files should not be committed to the public repository.

Cloud credentials should be configured securely in the local environment. Never publish access keys, secret keys, or connection strings.

---

## 🎯 Project Objectives

1. To monitor cloud resource parameters such as CPU, memory, storage, network activity, and response time to identify potential failures.
2. To apply machine learning techniques, particularly the Random Forest algorithm, to predict cloud failures and estimate risk levels.
3. To develop an intelligent frequency-based backup mechanism using data importance, modification frequency, and predicted failure risk.
4. To implement proactive data migration, automatic failover, and recovery mechanisms across primary and secondary cloud storage.
5. To verify data integrity using SHA-256 hashing and support synchronization between cloud storage locations.

---

## 🚀 Future Enhancements

- Integration with additional cloud storage providers.
- Enhanced failure prediction using larger and more diverse datasets.
- Advanced backup scheduling and optimization.
- Expanded cloud performance analytics.
- Deployment and evaluation in live cloud environments.

---

## 👩‍💻 Author

**Keerthi Thokala**

GitHub: [KeerthiThokala029](https://github.com/KeerthiThokala029)

---

## 📄 License

No open-source license has currently been added to this repository.

---

⭐ If you find this project interesting, consider giving the repository a star!