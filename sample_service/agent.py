import sys
import time
import random
from datetime import datetime, timezone

import psutil
import requests

API = "http://127.0.0.1:8000/api/v1/metrics"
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
    try:
        r = requests.post(API, json=payload, timeout=5)
        print(r.status_code, name, payload["cpu_usage"], payload["response_time"])
    except requests.RequestException as e:
        print("send failed:", e)
    time.sleep(5)
