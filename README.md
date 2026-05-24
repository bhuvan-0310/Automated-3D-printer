# 3D Print Quality Control & Real-Time Monitoring Pipeline

A robust, real-time quality control system designed to monitor 3D prints using a reference-guided computer vision approach. By analyzing live camera feeds and comparing print features using **DINOv2** deep feature extractors, the pipeline automatically detects print failures (e.g., Spaghetti, Layer shifts, or Detachments) and safely pauses the printer via the **PrusaLink REST API** to minimize material waste and hardware damage.

---

## 🌟 Key Features

*   **Real-time Stream Monitoring:** Captured via low-latency RTSP camera streams.
*   **Deep Feature Comparison:** Utilizes self-supervised **DINOv2** (specifically `dinov2_vits14`) for robust patch-level similarity and anomaly detection.
*   **Automated Action (Safety Pause):** Instantly triggers a print pause via PrusaLink APIs when anomalous drift exceeds threshold limits.
*   **Interactive Dashboard:** A fast, responsive web interface built on **FastAPI** to inspect live feeds, similarity metrics, and alert triggers.
*   **Containerized Setup:** Fully pre-configured using **Docker** and **Docker Compose** for seamless local execution.
*   **Modular Architecture:** Designed to easily record training examples, train localized defect classifiers, run real-time inference, and stream visualizations.

---

## 📁 Project Structure

```text
MTP - Pipeline/
├── app/                      # Core pipeline services
│   ├── stream.py             # RTSP low-latency camera stream receiver
│   ├── prusa.py              # PrusaLink API Client for printer commands
│   ├── model.py              # DINOv2 feature extractor & custom classifier
│   ├── monitor.py            # Main real-time monitoring loop & alert system
│   ├── recorder.py           # Frame saver to capture datasets for objects
│   └── train.py              # ML classifier trainer
├── web/                      # Monitoring Dashboard
│   ├── main.py               # FastAPI back-end and web socket handlers
│   └── static/               # Visualization assets & local debug views
├── Dockerfile                # Production-ready image configuration
├── docker-compose.yml        # Docker Multi-container setup (web & monitor)
├── config.py                 # Central environment variable manager
├── requirements.txt          # Python dependency checklist
├── .env.example              # Template configuration file
└── .gitignore                # Git-ignored folders (virtualenv, datasets, envs)
```

> [!NOTE]
> The **`data/`** directory contains 3.4 GB of high-resolution images, video files, and trained classifiers. To keep repository sizes optimal, this folder is excluded from version control. You can build your own datasets or place your existing ones under `data/object<ID>/` structure before starting.

---

## 🛠️ Quick Start

### Prerequisites
- Python 3.10 or higher
- PyTorch (with MPS on macOS or CUDA on Windows/Linux for speed)
- Virtualenv/conda (optional but recommended)

### 1. Clone the repository & Create Environment
```bash
git clone <your-github-repo-url>
cd MTP-Pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy the configuration template and fill in your actual printer credentials and RTSP URLs:
```bash
cp .env.example .env
```
Open `.env` and fill in your specific parameters:
```env
# PrusaLink Settings
PRUSA_IP=192.168.1.100
PRUSA_USER=maker
PRUSA_PASS=your_secure_password

# Video Streams
REFERENCE_STREAM_URL=rtsp://your_perfect_print_stream
LIVE_STREAM_URL=rtsp://your_live_print_stream
```

---

## 🚀 Usage Guide

The pipeline uses `run.py` as a single, intuitive entrypoint with 4 operational modes:

### A. Recording Print Streams
To capture training frames from a live stream to build a custom classifier dataset:
```bash
python run.py record --object object1 --type ideal --name run_ideal_01
```
Options:
- `--object`: Object folder name (e.g., `object1`, `object2`)
- `--type`: Type of print being captured (`ideal` or `defective`)
- `--name`: Desired suffix for your session run folder

### B. Training custom Classifiers
Train a binary/multiclass classifier on DINOv2-extracted embeddings for a specific object category:
```bash
python run.py train --object object1
```

### C. Live Real-time Monitoring
Run the pipeline to process frames, extract embeddings, compare them to a reference, and control the printer:
```bash
python run.py monitor --object object1 --ref data/object1/ideal_prints/run_ideal_01/telemetry.csv
```

### D. Running the Dashboard Web UI
Start the FastAPI server to access dashboards, stream previews, and logging:
```bash
python run.py web
```
The server will boot on `http://localhost:8000`.

---

## 🐳 Running with Docker

Alternatively, run the complete stack (both the Web UI and the active Monitor) inside containers:

```bash
# Build and launch all services
docker-compose up --build

# Run in background
docker-compose up -d
```

Your browser can reach the dashboard at `http://localhost:8000`. Container configurations mounts local data folders via volumes so logs, screenshots, and telemetry remain persistent.
