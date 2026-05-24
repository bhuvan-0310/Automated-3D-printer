import requests
from requests.auth import HTTPDigestAuth
import os
from dotenv import load_dotenv

load_dotenv()

IP = os.getenv("PRUSA_IP", "10.37.94.184")
USER = os.getenv("PRUSA_USER", "maker")
PASS = os.getenv("PRUSA_PASS", "opyQ7xxdzKBxZDM")

auth = HTTPDigestAuth(USER, PASS)

endpoints = [
    "/api/v1/printer",
    "/api/v1/status",
    "/api/v1/state",
    "/api/v1/info",
    "/api/v1/version",
    "/api/v1/job"
]

print(f"Testing PrusaLink at {IP}...")
for ep in endpoints:
    url = f"http://{IP}{ep}"
    try:
        r = requests.get(url, auth=auth, timeout=3)
        print(f"{ep}: {r.status_code} | {r.text[:200]}")
    except Exception as e:
        print(f"{ep}: Error - {e}")
