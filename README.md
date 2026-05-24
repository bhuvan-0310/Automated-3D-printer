# 3D Print Quality Control Pipeline

This project monitors a 3D print in real-time by comparing it to a reference "perfect" print stream. If defects are detected, it automatically pauses the printer via PrusaLink.

## Project Structure

- `app/`: Core logic
    - `stream.py`: RTSP frame capture
    - `prusa.py`: PrusaLink API interaction
    - `model.py`: Image comparison using DINOv2
    - `monitor.py`: Main processing loop
- `web/`: (Future) Dashboard interface
- `config.py`: Configuration for API keys, stream URLs, etc.
- `requirements.txt`: Python dependencies
