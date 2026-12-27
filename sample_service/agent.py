import os
import random
import sys
import time
from datetime import datetime, timezone

import psutil
import requests

API = os.environ.get("SENTINEL_API", "http://127.0.0.1:8000/api/v1/metrics")
KEY = os.environ.get("SENTINEL_API_KEY")
if not KEY:
    sys.exit("Set SENTINEL_API_KEY first (see the export line in the instructions)")

name = sys.argv[1] if len(sys.argv) > 1 else "sample-service"

# Each service gets its own "personality" so the charts look different
base_latency = {"payment-service": 220, "auth-service": 90, "order-service": 160}.get(name, 150)

while True:
    payload = {
        "service_name": name,
        "cpu_usage": round(min(100, max(0, psutil.cpu_percent(interval=None) + random.uniform(0, 15))), 1),
        "memory_usage": round(psutil.virtual_memory().percent, 1),
        "response_time": round(max(1, random.gauss(base_latency, base_latency * 0.2)), 1),
        "request_count": random.randint(50, 150),
        "error_rate": round(random.uniform(0, 2), 2),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    wait = 5
    try:
        r = requests.post(API, json=payload, headers={"X-API-Key": KEY}, timeout=5)
        print(r.status_code, name, payload["cpu_usage"], payload["response_time"])
        if r.status_code == 429:
            wait = int(r.headers.get("Retry-After", 5))  # back off as the server asks
            print(f"rate limited, waiting {wait}s")
    except requests.RequestException as e:
        print("send failed:", e)
    time.sleep(wait)
