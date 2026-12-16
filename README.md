# ☁️ Intelligent Multi-Cloud Data Recovery and Failure Prediction System with Frequency-Based Backup

An intelligent multi-cloud data protection system that combines machine learning-based failure prediction, frequency-based backup prioritization, cloud storage management, and automated data recovery.

The system is designed to improve data availability, monitor cloud resource conditions, identify potential failures, and support reliable data recovery across primary and secondary cloud storage.

---

## 📑 Table of Contents

1. [📌 Project Overview](#-project-overview)
2. [🏗️ System Architecture and Workflow](#️-system-architecture-and-workflow)
3. [✨ Key Features](#-key-features)
4. [🛠️ Technologies Used](#️-technologies-used)
5. [📂 Project Structure](#-project-structure)
6. [⚙️ Installation and Setup](#️-installation-and-setup)
7. [▶️ Running the Application](#️-running-the-application)
8. [🧪 Testing](#-testing)
9. [📸 Dashboard Screenshots](#-dashboard-screenshots)
10. [📊 Results and Performance](#-results-and-performance)
11. [🔒 Data Integrity and Security](#-data-integrity-and-security)
12. [🎯 Project Objectives](#-project-objectives)
13. [🚀 Future Enhancements](#-future-enhancements)
14. [👩‍💻 Author](#-author)
15. [📄 License](#-license)

---

## 📌 Project Overview

The **Intelligent Multi-Cloud Data Recovery and Failure Prediction System with Frequency-Based Backup** is a Python-based project that integrates cloud monitoring, machine learning, intelligent backup scheduling, and recovery mechanisms.

The system monitors important cloud resource parameters, including CPU usage, memory usage, storage usage, network activity, and response time. A Random Forest machine learning model is used to predict potential cloud failures and estimate risk levels.

Based on data importance, modification frequency, and predicted failure risk, the system prioritizes backup operations. It also incorporates multi-cloud storage management, synchronization, failover, failback, and data integrity verification using SHA-256 hashing.

A Streamlit dashboard provides a centralized interface for monitoring system activity and interacting with the implemented functionalities.

## 🏗️ System Architecture and Workflow

The system follows a modular multi-cloud architecture that integrates data ingestion, cloud resource monitoring, machine learning-based failure prediction, intelligent backup scheduling, cloud storage management, synchronization, and recovery operations.

### 🖼️ System Architecture Diagram

![Intelligent Multi-Cloud System Architecture](docs/architecture/system-architecture.jpeg)

### 🔍 Architecture Components

**1. Data Ingestion Module**

This module accepts files from users and prepares them for backup processing.

- Supports chunk-based file ingestion.
- Records file metadata.
- Calculates SHA-256 checksums.
- Maintains ingestion information for subsequent backup processing.

**2. Cloud Resource Monitoring Module**

This module monitors important cloud resource parameters to evaluate the condition of the storage environment.

The monitored parameters include:

- CPU usage
- Memory usage
- Storage usage
- Network activity
- Response time

The collected metrics help identify potential performance problems and provide input for failure prediction.

**3. Failure Prediction Module**

The failure prediction module uses a trained Random Forest machine learning model to analyze cloud resource metrics.

- Processes the selected resource parameters.
- Estimates potential failure risk.
- Classifies cloud conditions into risk levels.
- Provides prediction information for backup and recovery decisions.

**4. Intelligent Frequency-Based Backup Module**

This module determines backup priority using three important factors:

- Data importance.
- File modification frequency.
- Predicted cloud failure risk.

The backup scheduling mechanism uses these factors to prioritize files and determine suitable backup operations.

**5. Multi-Cloud Storage Management Module**

The system manages two cloud storage locations:

- **Cloud A – Primary Storage:** Uses the Azure Blob Storage adapter.
- **Cloud B – Secondary Storage:** Uses an S3-compatible storage adapter.

A storage router selects the appropriate storage adapter for storage operations. This modular design separates storage management from the main application logic.

**6. Data Synchronization Module**

This module supports synchronization between primary and secondary storage locations.

It helps maintain backup copies and supports data consistency during relevant storage and recovery operations.

**7. Failover, Failback, and Recovery Module**

This module supports data availability when the primary cloud experiences a degraded condition.

- Supports failover to secondary storage.
- Provides data recovery functionality.
- Supports failback operations.
- Synchronizes data between storage locations.
- Includes cloud migration workflows.

Failover and recovery operations are performed according to the implemented system conditions and safety checks.

**8. Data Integrity Verification Module**

The system uses SHA-256 hashing to verify file integrity during relevant data handling and recovery operations.

This helps identify unintended modifications or data corruption.

**9. Streamlit Dashboard**

The dashboard provides a centralized interface for interacting with the implemented system functionalities.

It includes:

- System overview.
- Data upload.
- Cloud monitoring.
- Failure prediction.
- Intelligent backup.
- Cloud migration.
- Failover and recovery.
- Data integrity.
- Performance and benchmarks.
- Activity logs.

### 🔄 Overall System Workflow

The system operates through the following sequence:

1. Users upload files through the dashboard.
2. The data ingestion module processes the files and records their metadata.
3. Cloud monitoring collects resource metrics from the storage environment.
4. The Random Forest model analyzes the metrics and estimates failure risk.
5. The intelligent backup module calculates backup priority using data importance, modification frequency, and predicted risk.
6. The storage router directs backup operations to the selected cloud storage adapter.
7. Data synchronization supports maintaining backup copies across storage locations.
8. When required, failover and recovery mechanisms support access to available data.
9. SHA-256 verification helps validate data integrity.
10. The Streamlit dashboard displays relevant system activity, monitoring information, and results.

### 🧩 Architecture Design Approach

The system follows a modular design in which monitoring, prediction, backup, storage, synchronization, and recovery functions are maintained as separate components.

The Azure Blob Storage and S3-compatible adapters provide a common storage interface, while the storage router manages storage destination selection.

This separation improves maintainability and allows individual modules to be tested independently.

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
| Package Management | pip, npm |

---

## 📂 Project Structure

```text
intelligent-multi-cloud-recovery-/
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
│   ├── architecture/
│   │   └── system-architecture.jpeg
│   │
│   └── screenshots/
│       ├── Activity-logs.png.jpeg
│       ├── Cloud-migration1.png.jpeg
│       ├── Cloud-migration2.png.jpeg
│       ├── Cloud-monitoring1.png.jpeg
│       ├── Cloud-monitoring2.png.jpeg
│       ├── Dashboard-overview1.png.jpeg
│       ├── Dashboard-overview2.png.jpeg
│       ├── Data-integrity.png.jpeg
│       ├── Data-upload1.png.jpeg
│       ├── Data-upload2.png.jpeg
│       ├── Failover-Recovery1.png.jpeg
│       ├── Failover-Recovery2.png.jpeg
│       ├── Failure-prediction1.png.jpeg
│       ├── Failure-prediction2.png.jpeg
│       ├── Intelligent-backup1.png.jpeg
│       ├── Intelligent-backup2.png.jpeg
│       ├── Performace-Bench mark3.png.jpeg
│       ├── Performance-Bench mark1.png.jpeg
│       └── Performance-Bench mark2.png.jpeg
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

Follow these steps to set up the project locally.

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

Node.js and npm are used to install the Azurite storage emulator dependencies.

```bash
npm install
```

### 7. Configure the Storage Testing Environment

Azurite and Moto are used as local storage emulators for testing the cloud storage adapters.

Start the required emulators before running the storage adapter integration tests.

---

## ▶️ Running the Application

Start the Streamlit dashboard from the project directory:

```bash
streamlit run dashboard.py
```

The dashboard will open in your default browser.

---

## 🧪 Testing

The project includes automated unit and integration tests using Pytest.

### Run the Complete Test Suite

```bash
python -m pytest -q tests
```

### ✅ Verified Test Results

| Test Result | Count |
|---|---:|
| Total Tests Passed | 103 |
| Failed Tests | 0 |

The complete test suite was successfully executed in the local test environment with the Azurite and Moto storage emulators running.

---

## 📸 Dashboard Screenshots

The following screenshots illustrate the implemented dashboard sections and their interfaces.

### 🏠 1. Dashboard Overview

The overview section provides a summary of the system's current activity and status.

![Dashboard Overview 1](docs/screenshots/Dashboard-overview1.png.jpeg)

![Dashboard Overview 2](docs/screenshots/Dashboard-overview2.png.jpeg)

### 📤 2. Data Upload

The data upload section provides the interface for submitting files for ingestion and backup processing.

![Data Upload 1](docs/screenshots/Data-upload1.png.jpeg)

![Data Upload 2](docs/screenshots/Data-upload2.png.jpeg)

### 📊 3. Cloud Monitoring

The cloud monitoring section displays resource information and cloud condition details.

![Cloud Monitoring 1](docs/screenshots/Cloud-monitoring1.png.jpeg)

![Cloud Monitoring 2](docs/screenshots/Cloud-monitoring2.png.jpeg)

### 🤖 4. Failure Prediction

The failure prediction section presents the machine learning-based risk estimation and cloud condition information.

![Failure Prediction 1](docs/screenshots/Failure-prediction1.png.jpeg)

![Failure Prediction 2](docs/screenshots/Failure-prediction2.png.jpeg)

### 🔄 5. Intelligent Backup

The intelligent backup section displays backup prioritization based on data importance, modification frequency, and predicted failure risk.

![Intelligent Backup 1](docs/screenshots/Intelligent-backup1.png.jpeg)

![Intelligent Backup 2](docs/screenshots/Intelligent-backup2.png.jpeg)

### ☁️ 6. Cloud Migration

The cloud migration section provides the interface for managing data movement between storage locations.

![Cloud Migration 1](docs/screenshots/Cloud-migration1.png.jpeg)

![Cloud Migration 2](docs/screenshots/Cloud-migration2.png.jpeg)

### 🚨 7. Failover and Recovery

The failover and recovery section presents the operations used to support data availability and recovery.

![Failover and Recovery 1](docs/screenshots/Failover-Recovery1.png.jpeg)

![Failover and Recovery 2](docs/screenshots/Failover-Recovery2.png.jpeg)

### 🔐 8. Data Integrity

The data integrity section presents file integrity verification functionality using SHA-256 hashing.

![Data Integrity](docs/screenshots/Data-integrity.png.jpeg)

### 📈 9. Performance and Benchmarks

The performance section presents benchmark information from the local test environment.

![Performance Benchmark 1](docs/screenshots/Performance-Bench%20mark1.png.jpeg)

![Performance Benchmark 2](docs/screenshots/Performance-Bench%20mark2.png.jpeg)

![Performance Benchmark 3](docs/screenshots/Performace-Bench%20mark3.png.jpeg)

### 📋 10. Activity Logs

The activity logs section provides information about recorded system operations.

![Activity Logs](docs/screenshots/Activity-logs.png.jpeg)

---

## 📊 Results and Performance

The system was evaluated using local synthetic workloads to observe file ingestion and workflow execution performance.

### 📌 Benchmark Results

The following measurements were recorded during local benchmark testing:

| File Size | Average Ingestion Time | Workflow Time |
|---|---:|---:|
| 10 MB | 0.027 seconds | 2.982 seconds |
| 50 MB | 0.083 seconds | 20.198 seconds |
| 100 MB | 0.193 seconds | 3.964 seconds |
| 200 MB | 0.486 seconds | 4.547 seconds |
| 500 MB | 1.014 seconds | 6.240 seconds |

**Note:** These are previously recorded local synthetic benchmark measurements. They represent the tested local environment and should not be interpreted as guaranteed cloud-provider performance or live production results.

### 🎯 Observed Project Outcomes

- Implemented cloud resource monitoring for important performance parameters.
- Integrated a Random Forest model for failure risk prediction.
- Implemented frequency-based backup prioritization.
- Integrated Azure Blob Storage and S3-compatible storage adapters.
- Implemented synchronization, failover, failback, and recovery workflows.
- Incorporated SHA-256-based data integrity verification.
- Provided a Streamlit dashboard for system monitoring and interaction.
- Verified the automated test suite with 103 passing tests in the local emulator-based test environment.

---

## 🔒 Data Integrity and Security

The system incorporates SHA-256 hashing to support data integrity verification.

The project follows these security practices:

- Sensitive configuration files should not be committed to the public repository.
- Local credentials and access keys must be kept private.
- Cloud connection strings should be configured securely.
- Virtual environments and temporary runtime files should remain excluded from version control.
- Backup and recovery operations should preserve the integrity of stored data.

Never publish cloud access keys, secret keys, passwords, or private connection strings.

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
- Further improvements to automated recovery and cloud resource management.

---

## 👩‍💻 Author

**Keerthi Thokala**

GitHub: [KeerthiThokala029](https://github.com/KeerthiThokala029)

---

## 📄 License

No open-source license has currently been added to this repository.

---

⭐ If you find this project interesting, consider giving the repository a star!