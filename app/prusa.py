import requests
import logging
from requests.auth import HTTPDigestAuth
from config import PRUSA_IP, PRUSA_API_KEY, PRUSA_USER, PRUSA_PASS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PrusaLinkClient:
    def __init__(self, ip=PRUSA_IP, api_key=PRUSA_API_KEY, user=PRUSA_USER, password=PRUSA_PASS):
        self.base_url = f"http://{ip}/api/v1"
        self.headers = {"X-Api-Key": api_key} if api_key else {}
        self.auth = HTTPDigestAuth(user, password) if user else None

    def get_current_job_id(self):
        """Fetches the current job ID."""
        try:
            response = requests.get(f"{self.base_url}/job", headers=self.headers, auth=self.auth)
            if response.status_code == 200:
                data = response.json()
                return data.get("id")
            logger.error(f"Failed to fetch job: {response.text}")
        except Exception as e:
            logger.error(f"Error connecting to PrusaLink: {e}")
        return None

    def pause_print(self):
        """Pauses the current printing job."""
        return self._send_job_command("pause")

    def resume_print(self):
        """Resumes the paused printing job."""
        return self._send_job_command("resume")

    def stop_print(self):
        """Stops/Aborts the current printing job."""
        return self._send_job_command("stop")

    def _send_job_command(self, command):
        job_id = self.get_current_job_id()
        if not job_id:
            logger.warning(f"No active job found to {command}.")
            return False

        try:
            response = requests.put(
                f"{self.base_url}/job/{job_id}/{command}", 
                headers=self.headers,
                auth=self.auth
            )
            if response.status_code in [200, 204]:
                logger.info(f"Successfully sent {command} command.")
                return True
            logger.error(f"Failed to {command}: {response.text}")
        except Exception as e:
            logger.error(f"Error during {command}: {e}")
        return False

    def list_files(self):
        """Lists files available for printing."""
        try:
            response = requests.get(f"{self.base_url}/files", headers=self.headers, auth=self.auth)
            return response.json() if response.status_code == 200 else None
        except:
            return None

    def send_gcode(self, gcode):
        """Sends a raw G-code command to the printer."""
        try:
            response = requests.post(
                f"{self.base_url}/printer/gcode",
                headers=self.headers,
                auth=self.auth,
                json={"gcode": gcode}
            )
            return response.status_code in [200, 204]
        except Exception as e:
            logger.error(f"Error sending G-code: {e}")
            return False

    def set_nozzle_temp(self, temp):
        """Sets the nozzle temperature (M104)."""
        return self.send_gcode(f"M104 S{temp}")

    def set_bed_temp(self, temp):
        """Sets the bed temperature (M140)."""
        return self.send_gcode(f"M140 S{temp}")

    def set_speed(self, percentage):
        """Sets the print speed factor (M220)."""
        return self.send_gcode(f"M220 S{percentage}")

    def get_telemetry(self):
        """Fetches telemetry from /api/v1/status with robust key checking."""
        try:
            response = requests.get(f"{self.base_url}/status", headers=self.headers, auth=self.auth)
            if response.status_code == 200:
                data = response.json()
                printer = data.get("printer", {})
                job = data.get("job", {})
                
                # Debug logging if we are still getting 0/None
                t_nozzle = printer.get("temp_nozzle", printer.get("temp-nozzle"))
                t_bed = printer.get("temp_bed", printer.get("temp-bed"))
                z = printer.get("axis_z", printer.get("axis-z"))
                
                if t_nozzle is None:
                    logger.debug(f"Missing telemetry keys! Available in 'printer': {list(printer.keys())}")

                return {
                    "nozzle_temp": t_nozzle,
                    "bed_temp": t_bed,
                    "z_height": z,
                    "speed": printer.get("speed"),
                    "flow": printer.get("flow"),
                    "state": printer.get("state"),
                    "fan_hotend": printer.get("fan_hotend"),
                    "fan_print": printer.get("fan_print"),
                    "progress": job.get("progress"),
                    "time_remaining": job.get("time_remaining")
                }
            logger.error(f"Failed to fetch telemetry: {response.status_code}")
        except Exception as e:
            logger.error(f"Error fetching telemetry: {e}")
        return None

if __name__ == "__main__":
    # Test client
    client = PrusaLinkClient()
    print(f"Status: {client.get_status()}")
