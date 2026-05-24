# MTP: Intelligent 3D Print Quality Monitoring Pipeline

## 1. Project Overview
This project implements an autonomous, AI-driven monitoring system for 3D printing. By integrating real-time computer vision with printer telemetry, the system detects print failures (e.g., spaghetti, shifting, delamination) and takes corrective action in real-time to save filament and prevent printer damage.

### Key Objectives
*   **Real-time Anomaly Detection**: Identify defects as they occur.
*   **Autonomous Correction**: Multi-level response (speed/temp adjustment, pausing).
*   **Hybrid AI Logic**: Combining direct image similarity with deep-learning classification.
*   **Interactive Dashboard**: A web-based "Control Center" for remote monitoring.

---

## 2. Technical Pipeline

The pipeline follows a **Capture → Analyze → Act** loop:

### Phase 1: Data Acquisition
*   **Visual Ingestion**: `RTSPStreamer` captures live frames from a camera positioned at the print bed.
*   **Hardware Telemetry**: `PrusaLinkClient` polls the printer for Z-height, nozzle temperature, bed temperature, and print speed via REST API.

### Phase 2: Hybrid AI Analysis (The "Triple-Check")
The system doesn't just guess; it validates quality through three distinct metrics:
1.  **Ideal Similarity**: Compares the live frame against a recorded "Gold Standard" print at the same Z-height.
2.  **Defect Match**: Compares the live frame against a library of known failure modes (negative samples).
3.  **AI Classification**: Uses a **DINOv2** transformer (Frozen Backbone) to extract high-dimensional features, which are then classified by a trained **SVM (Support Vector Machine)**.

### Phase 3: Decision Engine
A composite "Quality Score" is calculated. If the score falls below specific thresholds:
*   **Warning (Score < 0.75)**: Alert on dashboard.
*   **Mitigation (Score < 0.45)**: The system enters "Confirmed Defect" state.

### Phase 4: Automated Response
1.  **Level 1**: Reduce speed to 70% and drop nozzle temp by 5°C (to improve adhesion/reduce oozing).
2.  **Level 2**: Reduce speed to 50% and drop both nozzle and bed temperatures.
3.  **Level 3**: Pause print and trigger a critical alert for manual intervention.

---

## 3. System Architecture

```mermaid
graph TD
    subgraph "Hardware Layer"
        P[Prusa 3D Printer]
        C[Camera]
    end

    subgraph "Data Ingestion"
        PL[PrusaLink API]
        ST[RTSP Streamer]
    end

    subgraph "AI Core (The Brain)"
        DINO[DINOv2 Feature Extraction]
        SVM[SVM Classifier]
        SIM[Similarity Engine]
    end

    subgraph "Orchestration"
        MON[Monitor Loop]
        STATE[Shared State]
    end

    subgraph "Interface"
        WEB[FastAPI Dashboard]
    end

    P -->|Telemetry| PL
    C -->|Video| ST
    PL --> MON
    ST --> MON
    MON --> DINO
    DINO --> SVM
    MON --> SIM
    SVM --> MON
    SIM --> MON
    MON -->|Actions| PL
    MON --> STATE
    STATE --> WEB
```

---

## 4. Research & Industry Implications

### Research Implications
*   **Transfer Learning in Manufacturing**: Demonstrates the efficacy of foundation models (DINOv2) for specialized industrial tasks with minimal training data.
*   **Edge Intelligence**: Exploring how low-latency inference can enable real-time closed-loop control systems.
*   **Self-Healing Systems**: Contributing to the field of autonomous manufacturing where machines can self-correct without human intervention.

### Industry Applications
*   **Print Farms**: Scaling 1 operator to 100+ printers by automating the "failure watch."
*   **High-Value Manufacturing**: Reducing scrap rates in expensive materials (PEEK, Carbon Fiber).
*   **Sustainability**: Massive reduction in plastic waste and energy consumption by stopping failed prints early.

---

## 5. File-by-File Walkthrough

### Core Application (`app/`)
*   **prusa.py**: The hardware abstraction layer. Handles all REST API calls to the printer (Get Telemetry, Set Speed, Pause).
*   **stream.py**: A high-performance thread-safe streamer for RTSP/MJPEG video ingestion.
*   **model.py**: Implements the `PrintComparator`. It loads DINOv2 via TorchHub and the trained SVM classifier. Handles image preprocessing and "Focus Region" cropping.
*   **monitor.py**: The central orchestrator. It runs the main loop, coordinates data from Prusa and Streamer, runs the AI logic, and executes the 3-level response.
*   **recorder.py**: Utility used to collect training data. It syncs image frames with telemetry to create "Ideal" and "Defective" datasets.
*   **state.py**: A thread-safe shared state container using JSON-backed persistence for syncing data between the backend monitor and the frontend dashboard.
*   **train.py**: The training script that extracts DINOv2 features from the dataset and trains the SVM classifier.

### Web Dashboard (`web/`)
*   **main.py**: A FastAPI-based server. It serves the live video stream, provides a real-time JSON API for the state, and hosts the interactive UI.
*   **static/**: Contains the CSS and JS for the dashboard, featuring glassmorphic design and real-time charts.

### Infrastructure & Scripts
*   **Dockerfile** / **docker-compose.yml**: Enables containerized deployment, ensuring the pipeline runs identically on any server or edge device.
*   **config.py**: Centralized configuration for API keys, IP addresses, and AI thresholds.
*   **cleanup_object3.py**: Maintenance script to purge low-quality or redundant data from the dataset.
