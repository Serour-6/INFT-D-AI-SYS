"""In-memory request telemetry. Resets on restart, as documented in the model card."""
import time
from collections import deque

events = deque(maxlen=1000)
started_at = time.time()


def record(latency_s: float, status_code: int):
    events.append((latency_s, status_code))


def summary(version: str) -> dict:
    latencies = sorted(x[0] for x in events)
    n = len(events)
    return {
        "requests": n,
        "error_rate": sum(code >= 400 for _, code in events) / n if n else 0,
        "p95_latency_ms": round(latencies[max(0, int(.95 * n) - 1)] * 1000, 2) if n else 0,
        "model_version": version,
    }
