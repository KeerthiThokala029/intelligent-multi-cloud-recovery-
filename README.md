# Intelligent Multi-Cloud Data Recovery and Failure Prediction System with Frequency-Based Backup

![License: Not specified](https://img.shields.io/badge/license-not%20specified-lightgrey)

An intelligent multi-cloud data protection system that combines machine learning-based failure prediction, frequency-based backup prioritization, cloud storage management, and automated data recovery.

The system is designed to improve data availability, monitor cloud resource conditions, identify potential failures, and support reliable data recovery across primary and secondary cloud storage.

---

## Table of Contents

- [Project Overview](#project-overview)
- [System Architecture](#system-architecture)
- [Key Features](#key-features)
- [Technologies Used](#technologies-used)
- [Project Structure](#project-structure)
- [Installation and Setup](#installation-and-setup)
- [Running the Application](#running-the-application)
- [Testing](#testing)
- [Data Integrity and Security](#data-integrity-and-security)
- [Project Objectives](#project-objectives)
- [Future Enhancements](#future-enhancements)
- [Results](#results)
  - [Dashboard Overview](#1-dashboard-overview)
  - [Data Upload](#2-data-upload)
  - [Cloud Monitoring](#3-cloud-monitoring)
  - [Failure Prediction](#4-failure-prediction)
  - [Intelligent Backup](#5-intelligent-backup)
  - [Cloud Migration](#6-cloud-migration)
  - [Failover and Recovery](#7-failover-and-recovery)
  - [Data Integrity](#8-data-integrity)
  - [Performance and Benchmarks](#9-performance-and-benchmarks)
  - [Activity Logs](#10-activity-logs)
- [Author and Connect](#author-and-connect)
- [License](#license)

---
## ≡ƒôî Project Overview

The **Intelligent Multi-Cloud Data Recovery and Failure Prediction System with Frequency-Based Backup** is a Python-based project that integrates cloud monitoring, machine learning, intelligent backup scheduling, and recovery mechanisms.

The system monitors important cloud resource parameters, including CPU usage, memory usage, storage usage, network activity, and response time. A Random Forest machine learning model is used to predict potential cloud failures and estimate risk levels.

Based on data importance, modification frequency, and predicted failure risk, the system prioritizes backup operations. It also incorporates multi-cloud storage management, synchronization, failover, failback, and data integrity verification using SHA-256 hashing.

A Streamlit dashboard provides an interface for monitoring system activity and interacting with the implemented functionalities.

---

## ≡ƒÅù∩╕Å System Architecture

The following architecture illustrates the major components of the proposed system and their interactions, including data ingestion, cloud monitoring, failure prediction, intelligent backup, multi-cloud storage, and recovery operations.

![System Architecture](docs/architecture/system-architecture.jpeg)

---

## Γ£¿ Key Features

### ≡ƒôè 1. Cloud Resource Monitoring
- Monitors CPU usage.
- Tracks memory utilization.
- Observes storage usage.
- Monitors network activity.
- Tracks response time.
- Evaluates cloud resource conditions.

### ≡ƒñû 2. Machine Learning-Based Failure Prediction
- Uses the Random Forest algorithm.
- Analyzes cloud resource parameters.
- Estimates potential failure risk.
- Classifies cloud conditions based on risk levels.

### ≡ƒöä 3. Intelligent Frequency-Based Backup
- Considers data importance.
- Evaluates file modification frequency.
- Incorporates predicted failure risk.
- Prioritizes backup operations using the calculated backup priority.

### Γÿü∩╕Å 4. Multi-Cloud Storage Management
- Supports Azure Blob Storage through the Azure storage adapter.
- Supports S3-compatible storage through the S3 storage adapter.
- Uses a storage router to select the appropriate storage adapter.
- Maintains primary and secondary cloud storage roles.

### ≡ƒÜ¿ 5. Failover and Recovery
- Supports cloud failover operations.
- Implements synchronization between storage locations.
- Supports failback operations.
- Provides data recovery functionality.
- Includes cloud migration and storage management workflows.

### ≡ƒöÉ 6. Data Integrity Verification
- Uses SHA-256 hashing.
- Verifies file integrity.
- Supports integrity checking during data handling and recovery workflows.

### ≡ƒôê 7. Interactive Streamlit Dashboard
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

## ≡ƒ¢á∩╕Å Technologies Used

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

## ≡ƒôé Project Structure

```text
intelligent-multicloud-recover/
Γöé
Γö£ΓöÇΓöÇ app/
Γöé   Γö£ΓöÇΓöÇ storage_adapters/
Γöé   Γöé   Γö£ΓöÇΓöÇ azure_adapter.py
Γöé   Γöé   Γö£ΓöÇΓöÇ s3_adapter.py
Γöé   Γöé   Γö£ΓöÇΓöÇ base.py
Γöé   Γöé   ΓööΓöÇΓöÇ factory.py
Γöé   Γöé
Γöé   Γö£ΓöÇΓöÇ active_cloud.py
Γöé   Γö£ΓöÇΓöÇ backup_engine.py
Γöé   Γö£ΓöÇΓöÇ backup_scheduler.py
Γöé   Γö£ΓöÇΓöÇ chunk_upload_service.py
Γöé   Γö£ΓöÇΓöÇ cloud_manager.py
Γöé   Γö£ΓöÇΓöÇ data_ingestion.py
Γöé   Γö£ΓöÇΓöÇ failback.py
Γöé   Γö£ΓöÇΓöÇ failover.py
Γöé   Γö£ΓöÇΓöÇ failure_prediction.py
Γöé   Γö£ΓöÇΓöÇ health_monitor.py
Γöé   Γö£ΓöÇΓöÇ main.py
Γöé   Γö£ΓöÇΓöÇ monitor_service.py
Γöé   Γö£ΓöÇΓöÇ monitoring.py
Γöé   Γö£ΓöÇΓöÇ recovery.py
Γöé   Γö£ΓöÇΓöÇ storage_router.py
Γöé   ΓööΓöÇΓöÇ synchronization.py
Γöé
Γö£ΓöÇΓöÇ data/
Γöé   Γö£ΓöÇΓöÇ cloud_metrics.csv
Γöé   Γö£ΓöÇΓöÇ failure_training.csv
Γöé   ΓööΓöÇΓöÇ sample_important_data.txt
Γöé
Γö£ΓöÇΓöÇ docs/
Γöé   ΓööΓöÇΓöÇ architecture/
Γöé       ΓööΓöÇΓöÇ system-architecture.jpeg
Γöé
Γö£ΓöÇΓöÇ models/
Γöé   ΓööΓöÇΓöÇ failure_prediction_model.joblib
Γöé
Γö£ΓöÇΓöÇ tests/
Γöé   Γö£ΓöÇΓöÇ test_active_cloud.py
Γöé   Γö£ΓöÇΓöÇ test_backup_engine.py
Γöé   Γö£ΓöÇΓöÇ test_cloud_manager.py
Γöé   Γö£ΓöÇΓöÇ test_data_ingestion.py
Γöé   Γö£ΓöÇΓöÇ test_failback.py
Γöé   Γö£ΓöÇΓöÇ test_failover.py
Γöé   Γö£ΓöÇΓöÇ test_failure_prediction.py
Γöé   Γö£ΓöÇΓöÇ test_health_monitor.py
Γöé   Γö£ΓöÇΓöÇ test_main.py
Γöé   Γö£ΓöÇΓöÇ test_monitor_service.py
Γöé   Γö£ΓöÇΓöÇ test_monitoring.py
Γöé   Γö£ΓöÇΓöÇ test_recovery.py
Γöé   Γö£ΓöÇΓöÇ test_storage_adapters.py
Γöé   Γö£ΓöÇΓöÇ test_storage_router.py
Γöé   ΓööΓöÇΓöÇ test_synchronization.py
Γöé
Γö£ΓöÇΓöÇ .streamlit/
Γöé   ΓööΓöÇΓöÇ config.toml
Γöé
Γö£ΓöÇΓöÇ dashboard.py
Γö£ΓöÇΓöÇ batch_test.py
Γö£ΓöÇΓöÇ large_data_test.py
Γö£ΓöÇΓöÇ requirements.txt
Γö£ΓöÇΓöÇ package.json
Γö£ΓöÇΓöÇ package-lock.json
ΓööΓöÇΓöÇ README.md
```

---

## ΓÜÖ∩╕Å Installation and Setup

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

## Γû╢∩╕Å Running the Application

Start the Streamlit dashboard:

```bash
streamlit run dashboard.py
```

The dashboard will open in your default browser.

---

## ≡ƒº¬ Testing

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

## ≡ƒöÆ Data Integrity and Security

The system incorporates SHA-256 hashing to support data integrity verification.

Sensitive configuration files, local credentials, virtual environments, temporary uploads, and runtime files should not be committed to the public repository.

Cloud credentials should be configured securely in the local environment. Never publish access keys, secret keys, or connection strings.

---

## ≡ƒÄ» Project Objectives

1. To monitor cloud resource parameters such as CPU, memory, storage, network activity, and response time to identify potential failures.
2. To apply machine learning techniques, particularly the Random Forest algorithm, to predict cloud failures and estimate risk levels.
3. To develop an intelligent frequency-based backup mechanism using data importance, modification frequency, and predicted failure risk.
4. To implement proactive data migration, automatic failover, and recovery mechanisms across primary and secondary cloud storage.
5. To verify data integrity using SHA-256 hashing and support synchronization between cloud storage locations.

---

## ≡ƒÜÇ Future Enhancements

- Integration with additional cloud storage providers.
- Enhanced failure prediction using larger and more diverse datasets.
- Advanced backup scheduling and optimization.
- Expanded cloud performance analytics.
- Deployment and evaluation in live cloud environments.

## Results
### 1. Dashboard Overview
![Dashboard Overview 1](docs/screenshots/Dashboard-overview1.png.jpeg)
![Dashboard Overview 2](docs/screenshots/Dashboard-overview2.png.jpeg)

### 2. Data Upload
![Data Upload 1](docs/screenshots/Data-upload1.png.jpeg)
![Data Upload 2](docs/screenshots/Data-upload2.png.jpeg)

### 3. Cloud Monitoring
![Cloud Monitoring 1](docs/screenshots/Cloud-monitoring1.png.jpeg)
![Cloud Monitoring 2](docs/screenshots/Cloud-monitoring2.png.jpeg)

### 4. Failure Prediction
![Failure Prediction 1](docs/screenshots/Failure-prediction1.png.jpeg)
![Failure Prediction 2](docs/screenshots/Failure-prediction2.png.jpeg)

### 5. Intelligent Backup
![Intelligent Backup 1](docs/screenshots/Intelligent-backup1.png.jpeg)
![Intelligent Backup 2](docs/screenshots/Intelligent-backup2.png.jpeg)

### 6. Cloud Migration
![Cloud Migration 1](docs/screenshots/Cloud-migration1.png.jpeg)
![Cloud Migration 2](docs/screenshots/Cloud-migration2.png.jpeg)

### 7. Failover and Recovery
![Failover Recovery 1](docs/screenshots/Failover-Recovery1.png.jpeg)
![Failover Recovery 2](docs/screenshots/Failover-Recovery2.png.jpeg)

### 8. Data Integrity
![Data Integrity](docs/screenshots/Data-integrity.png.jpeg)

### 9. Performance and Benchmarks
![Performance Benchmark 1](docs/screenshots/Performance-Bench%20mark1.png.jpeg)
![Performance Benchmark 2](docs/screenshots/Performance-Bench%20mark2.png.jpeg)
![Performance Benchmark 3](docs/screenshots/Performace-Bench%20mark3.png.jpeg)

### 10. Activity Logs
![Activity Logs](docs/screenshots/Activity-logs.png.jpeg)


---

## Author and Connect

**Author:** Keerthi Thokala

**GitHub Profile:** [KeerthiThokala029](https://github.com/KeerthiThokala029)

**Project Repository:** [Intelligent Multi-Cloud Recovery](https://github.com/KeerthiThokala029/intelligent-multi-cloud-recovery-)

Intelligent Multi-Cloud Recovery System

Failure Prediction | Frequency-Based Backup | Multi-Cloud Storage | Automated Data Recovery

---

## License

No open-source license has currently been added to this repository.

---

If you find this project interesting, consider giving the repository a star!
