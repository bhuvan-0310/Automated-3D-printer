import os
import torch
from dotenv import load_dotenv

load_dotenv()

# PrusaLink Configuration
PRUSA_IP = os.getenv("PRUSA_IP", "172.27.0.184")
PRUSA_API_KEY = os.getenv("PRUSA_API_KEY", "")
PRUSA_USER = os.getenv("PRUSA_USER", "maker")
PRUSA_PASS = os.getenv("PRUSA_PASS", "opyQ7xxdzKBxZDM")

# Stream Configuration
REFERENCE_STREAM_URL = os.getenv("REFERENCE_STREAM_URL", "rtsp://172.27.0.62/live")
LIVE_STREAM_URL = os.getenv("LIVE_STREAM_URL", "rtsp://172.27.0.62/live")

# Model Configuration
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.85"))
MODEL_NAME = "dinov2_vits14"  # Small and fast
use_cuda = os.getenv("USE_CUDA", "False").lower() == "true"
if use_cuda and torch.cuda.is_available():
    DEVICE = "cuda"
elif torch.backends.mps.is_available():
    DEVICE = "mps"
else:
    DEVICE = "cpu"

# Processing Configuration
FRAME_SKIP = 30  # Process every 30th frame (e.g., 1 per second)
