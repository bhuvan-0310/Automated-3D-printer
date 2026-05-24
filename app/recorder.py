import os
import time
import cv2
import csv
import logging
from datetime import datetime
from app.stream import RTSPStreamer
from app.prusa import PrusaLinkClient
from app.state import SharedState
from config import LIVE_STREAM_URL

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class IdealPrintRecorder:
    def __init__(self, print_name=None, base_dir_name="ideal_prints"):
        if not print_name:
            print_name = f"print_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        self.base_dir = os.path.join("data", base_dir_name, print_name)
        self.img_dir = os.path.join(self.base_dir, "images")
        self.video_path = os.path.join(self.base_dir, "timelapse.mp4")
        os.makedirs(self.img_dir, exist_ok=True)
        
        self.csv_path = os.path.join(self.base_dir, "telemetry.csv")
        self.init_csv()
        
        self.stream = RTSPStreamer(LIVE_STREAM_URL).start()
        self.prusa = PrusaLinkClient()
        self.state = SharedState()
        self.is_recording = False
        self.video_writer = None

    def init_csv(self):
        with open(self.csv_path, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                "timestamp", "elapsed_seconds", "image_path", 
                "nozzle_temp", "bed_temp", "z_height", 
                "speed", "flow", "fan_hotend", "fan_print", 
                "progress", "time_remaining"
            ])

    def record(self, interval=2):
        """Records frames, video, and telemetry."""
        logger.info(f"Starting recording for: {self.base_dir}")
        self.is_recording = True
        start_time = time.time()
        
        try:
            while self.is_recording:
                frame = self.stream.get_frame()
                if frame is None:
                    time.sleep(0.5)
                    continue
                
                # Initialize video writer on first frame
                if self.video_writer is None:
                    h, w = frame.shape[:2]
                    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                    self.video_writer = cv2.VideoWriter(self.video_path, fourcc, 1.0/interval, (w, h))

                # Save to video
                self.video_writer.write(frame)
                
                # Fetch telemetry
                telemetry = self.prusa.get_telemetry() or {}
                
                # Timestamps
                now = datetime.now()
                elapsed = time.time() - start_time
                timestamp_str = now.strftime('%H%M%S_%f')
                
                # Save individual frame
                img_name = f"frame_{timestamp_str}.jpg"
                img_path = os.path.join(self.img_dir, img_name)
                cv2.imwrite(img_path, frame)
                
                # Save CSV
                with open(self.csv_path, 'a', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        now.isoformat(),
                        f"{elapsed:.2f}",
                        img_path,
                        telemetry.get("nozzle_temp"),
                        telemetry.get("bed_temp"),
                        telemetry.get("z_height"),
                        telemetry.get("speed"),
                        telemetry.get("flow"),
                        telemetry.get("fan_hotend"),
                        telemetry.get("fan_print"),
                        telemetry.get("progress"),
                        telemetry.get("time_remaining")
                    ])
                
                # Update dashboard
                self.state.update(
                    nozzle_temp=telemetry.get("nozzle_temp", 0),
                    bed_temp=telemetry.get("bed_temp", 0),
                    z_height=telemetry.get("z_height", 0),
                    speed=telemetry.get("speed", 0),
                    flow=telemetry.get("flow", 0),
                    fan_hotend=telemetry.get("fan_hotend", 0),
                    fan_print=telemetry.get("fan_print", 0),
                    progress=telemetry.get("progress", 0),
                    time_remaining=telemetry.get("time_remaining", 0),
                    state="RECORDING",
                    last_update=time.time()
                )

                logger.info(f"Recorded frame at {elapsed:.2f}s | Z: {telemetry.get('z_height')}")
                time.sleep(interval)
                
        except KeyboardInterrupt:
            logger.info("Recording stopped.")
        finally:
            self.stop()

    def stop(self):
        self.is_recording = False
        if self.video_writer:
            self.video_writer.release()
        self.stream.stop()
        logger.info(f"Recording complete. Data saved in {self.base_dir}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True, help="Name of the print")
    args = parser.parse_args()
    
    recorder = IdealPrintRecorder(args.name)
    recorder.record(interval=2)
