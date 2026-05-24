import time
import logging
import cv2
from app.stream import RTSPStreamer
from app.model import PrintComparator
from app.prusa import PrusaLinkClient
from app.state import SharedState
from config import REFERENCE_STREAM_URL, LIVE_STREAM_URL, SIMILARITY_THRESHOLD, FRAME_SKIP

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PrintMonitor:
    def __init__(self, reference_data_path=None, object_name="object1"):
        """
        :param reference_data_path: Path to the telemtry.csv of a recorded ideal print.
        """
        self.object_name = object_name
        self.live_stream = RTSPStreamer(LIVE_STREAM_URL).start()
        self.comparator = PrintComparator(object_name=object_name)
        self.prusa = PrusaLinkClient()
        self.state = SharedState()
        
        self.reference_data = []
        self.defective_references = [] # Negative samples
        
        if reference_data_path:
            self.load_reference_data(reference_data_path, is_defective=False)
            self.load_all_defective_data()
            self.ref_stream = None 
        else:
            self.ref_stream = RTSPStreamer(REFERENCE_STREAM_URL).start()
        
        # Thresholds for telemetry
        self.temp_threshold = 5.0 # Warning if temp deviates more than 5C
        self.start_time = None
        self.defect_count = 0
        self.consecutive_defect_limit = 5 # Pause after 5 consecutive low scores

    def load_reference_data(self, csv_path, is_defective=False):
        """Loads telemetry and image paths, automatically identifying the actual print start."""
        import csv
        logger.info(f"Loading {'DEFECTIVE' if is_defective else 'IDEAL'} data from {csv_path}")
        target_list = self.defective_references if is_defective else self.reference_data
        
        temp_data = []
        start_index = -1
        
        with open(csv_path, 'r') as f:
            reader = list(csv.DictReader(f))
            for i, row in enumerate(reader):
                z = float(row["z_height"] if row["z_height"] not in ['None', ''] else 0)
                nozzle = float(row["nozzle_temp"] if row["nozzle_temp"] not in ['None', ''] else 0)
                
                # Identify first frame: Nozzle is hot and Z has moved off the bed
                if start_index == -1 and z > 0.05 and nozzle > 190:
                    start_index = i
                    logger.info(f"Detected print start in reference at frame {i} (Z={z}, Nozzle={nozzle})")
                
                temp_data.append({
                    "elapsed": float(row["elapsed_seconds"]),
                    "img_path": row["image_path"],
                    "z": z,
                    "nozzle_temp": nozzle,
                    "bed_temp": float(row["bed_temp"] if row["bed_temp"] not in ['None', ''] else 0)
                })

        if start_index == -1:
            logger.warning(f"Could not find a clear print start in {csv_path}. Using all frames.")
            start_index = 0
            
        # Trim frames before start and normalize elapsed time
        start_time = temp_data[start_index]["elapsed"]
        for i in range(start_index, len(temp_data)):
            frame = temp_data[i]
            frame["elapsed"] = frame["elapsed"] - start_time
            target_list.append(frame)
            
        logger.info(f"Added {len(target_list)} frames (trimmed {start_index} setup frames).")

    def load_all_defective_data(self):
        """Specifically loads only 'Print 1' for defective samples as requested."""
        import os
        base_path = f"data/{self.object_name}/defective_prints"
        if not os.path.exists(base_path):
            logger.warning(f"No defective prints directory for {self.object_name}")
            return

        all_prints = sorted([d for d in os.listdir(base_path) if os.path.isdir(os.path.join(base_path, d))])
        if not all_prints:
            logger.warning(f"No defective prints found for {self.object_name}")
            return

        target_print = "print_01" if "print_01" in all_prints else all_prints[0]
        csv_path = os.path.join(base_path, target_print, "telemetry.csv")
        
        if os.path.exists(csv_path):
            logger.info(f"Loading defective data from {target_print}")
            self.load_reference_data(csv_path, is_defective=True)
        else:
            logger.warning(f"Could not find telemetry.csv in {target_print}")

    def get_best_reference_frame(self, live_frame, current_z):
        """
        Intelligently finds the best matching reference frame.
        Uses Z-height to narrow down candidates, then similarity to align exactly.
        Also checks against defective references to see if the live frame matches a known failure.
        """
        if not self.reference_data:
            return None, -1, -1
            
        # 1. Find Ideal candidates within Z-height tolerance
        z_tolerance = 0.2
        # Filter reference_data to only include print_01 if not already restricted by path
        # (Assuming the initial reference_data_path passed to __init__ was print_01)
        
        ideal_cands = [r for r in self.reference_data if abs(r["z"] - current_z) <= z_tolerance]
        if not ideal_cands:
            ideal_cands = [min(self.reference_data, key=lambda x: abs(x["z"] - current_z))]

        # 2. Find Defective candidates within Z-height tolerance
        defect_cands = [r for r in self.defective_references if abs(r["z"] - current_z) <= z_tolerance]
        
        # 3. Calculate Ideal Similarity
        best_ideal_score = -1
        best_ideal_ref = None
        
        for cand in ideal_cands[:5]: # Limit for performance
            ref_img = cv2.imread(cand["img_path"])
            if ref_img is None: continue
            score = self.comparator.compare(ref_img, live_frame, focus_print=True)
            if score > best_ideal_score:
                best_ideal_score = score
                best_ideal_ref = {"frame": ref_img, "data": cand}
        
        # 4. Calculate Defect Similarity (Negative Match)
        best_defect_score = -1
        for cand in defect_cands[:5]:
            def_img = cv2.imread(cand["img_path"])
            if def_img is None: continue
            score = self.comparator.compare(def_img, live_frame, focus_print=True)
            if score > best_defect_score:
                best_defect_score = score
        
        return best_ideal_ref, best_ideal_score, best_defect_score

    def start_monitoring(self):
        logger.info("Starting intelligent dual-verification monitoring pipeline...")
        self.is_monitoring = True
        self.start_time = time.time()
        
        try:
            while self.is_monitoring:
                # 1. Get Live Data
                frame_live = self.live_stream.get_frame()
                live_telemetry = self.prusa.get_telemetry()
                
                if frame_live is None or live_telemetry is None:
                    time.sleep(1)
                    continue
                
                current_z = float(live_telemetry.get("z_height", 0) or 0)
                current_nozzle = float(live_telemetry.get("nozzle_temp") or 0)
                current_bed = float(live_telemetry.get("bed_temp") or 0)

                # Skip if printer is parked/idle
                if current_z >= 160.0 or current_nozzle < 190.0:
                    status_msg = "PARKED/IDLE" if current_z >= 160.0 else "HEATING"
                    self.state.update(state=status_msg, z_height=current_z, alert=False)
                    time.sleep(2)
                    continue
                
                # 2. Get Scores
                ref_package, ideal_score, defect_score = self.get_best_reference_frame(frame_live, current_z)
                defect_prob = float(self.comparator.classify(frame_live))
                
                # 3. Continuous Quality Scoring Logic
                # Primary score is from the AI Classifier (0 to 1, where 1 is Ideal)
                # We refine it using the direct image-to-image similarity scores
                
                # If defect match is higher than ideal match, we penalize the AI score
                defect_penalty = max(0, defect_score - ideal_score)
                final_quality_score = defect_prob - (defect_penalty * 0.5)
                final_quality_score = max(0.0, min(1.0, final_quality_score))

                # Decision Thresholds
                is_alert = final_quality_score < 0.75
                is_confirmed_defect = final_quality_score < 0.45

                # Update State
                self.state.update(
                    score=float(final_quality_score),
                    ideal_sim=float(ideal_score),
                    defect_match=float(defect_score),
                    nozzle_temp=current_nozzle,
                    bed_temp=current_bed,
                    z_height=current_z,
                    speed=float(live_telemetry.get("speed") or 100),
                    state="PRINTING",
                    alert=is_alert,
                    defect_count=self.defect_count,
                    max_defect_limit=3,
                    last_update=float(time.time())
                )

                logger.info(f"Z: {current_z:.2f} | Quality Score: {final_quality_score:.2%} | Ideal Sim: {ideal_score:.3f}")

                # 4. 3-Level Automated Response Logic
                if is_confirmed_defect:
                    self.defect_count += 1
                    logger.warning(f"CONFIRMED DEFECT! Count: {self.defect_count} | Prob: {defect_prob:.2%}")
                    
                    if self.defect_count == 1:
                        # Level 1: Speed 70%, Nozzle -5°C
                        logger.error("LEVEL 1 MITIGATION: Reducing speed to 70% and dropping nozzle temp by 5°C")
                        self.prusa.set_speed(70)
                        self.prusa.set_nozzle_temp(current_nozzle - 5)
                    
                    elif self.defect_count == 2:
                        # Level 2: Speed 50%, Nozzle and Bed temp drop
                        logger.error("LEVEL 2 MITIGATION: Further reducing speed to 50% and dropping nozzle/bed temps")
                        self.prusa.set_speed(50)
                        self.prusa.set_nozzle_temp(current_nozzle - 5)
                        self.prusa.set_bed_temp(current_bed - 5)
                    
                    elif self.defect_count >= 3:
                        # Level 3: Pause Print
                        logger.critical("LEVEL 3 CRITICAL: Defect persists. PAUSING PRINT to save filament.")
                        self.prusa.pause_print()
                        self.is_monitoring = False # Stop monitoring after pausing
                
                else:
                    # Recovery logic
                    if is_alert:
                        logger.info("Minor quality drop detected. Watching closely...")
                    else:
                        if self.defect_count > 0:
                            logger.info("Quality stabilized. Resetting defect count.")
                        self.defect_count = 0

                time.sleep(2)

                time.sleep(2)
                
        except KeyboardInterrupt:
            logger.info("Monitoring stopped.")
        finally:
            self.stop()

    def stop(self):
        self.is_monitoring = False
        if self.ref_stream:
            self.ref_stream.stop()
        self.live_stream.stop()
        logger.info("Pipeline shut down.")

if __name__ == "__main__":
    monitor = PrintMonitor()
    monitor.start_monitoring()
