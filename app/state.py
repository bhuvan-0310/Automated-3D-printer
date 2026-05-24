import json
import os

class SharedState:
    _instance = None
    _data_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", ".shared_state.json")

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SharedState, cls).__new__(cls)
            cls._instance.data = {
                "score": 1.0,
                "defect_match": 0.0,
                "defect_prob": 0.0,
                "nozzle_temp": 0,
                "bed_temp": 0,
                "z_height": 0,
                "speed": 100,
                "flow": 100,
                "fan_hotend": 0,
                "fan_print": 0,
                "progress": 0,
                "time_remaining": 0,
                "state": "IDLE",
                "alert": False,
                "last_update": 0
            }
        return cls._instance

    def save(self):
        try:
            with open(self._data_file, 'w') as f:
                json.dump(self.data, f)
        except Exception as e:
            print(f"Error saving state: {e}")

    def load(self):
        try:
            if os.path.exists(self._data_file):
                with open(self._data_file, 'r') as f:
                    new_data = json.load(f)
                    self.data.update(new_data)
        except Exception as e:
            pass # Silent fail to prevent dashboard crash
        return self.data

    def update(self, **kwargs):
        self.data.update(kwargs)
        self.save()
