"""In-memory request telemetry. Resets on restart, as documented in the model card.

`events` keeps the original 1,000-request window behind /metrics. `timeline` keeps
timestamped requests for the Operations page: live rate, latency and SLO checks.
"""
import threading
import time
from collections import deque

SLO_P95_MS = 500
SLO_ERROR_RATE = 0.01

events = deque(maxlen=1000)
timeline = deque(maxlen=60000)
ops_events = deque(maxlen=200)
started_at = time.time()
_lock = threading.Lock()
_breach = {"latency": False, "errors": False, "rate_limited": False}


def record(latency_s: float, status_code: int):
    now = time.time()
    with _lock:
        events.append((latency_s, status_code))
        timeline.append((now, latency_s, status_code))


def note(text: str, kind: str = "info"):
    """An operations event for the incident timeline, kept in memory."""
    ops_events.appendleft({"time": time.time(), "text": text, "kind": kind})


def _p95(latencies):
    if not latencies:
        return 0.0
    s = sorted(latencies)
    return s[max(0, int(.95 * len(s)) - 1)] * 1000


def summary(version: str) -> dict:
    latencies = sorted(x[0] for x in events)
    n = len(events)
    return {
        "requests": n,
        "error_rate": sum(code >= 400 for _, code in events) / n if n else 0,
        "p95_latency_ms": round(latencies[max(0, int(.95 * n) - 1)] * 1000, 2) if n else 0,
        "model_version": version,
    }


def window(seconds: float = 30) -> dict:
    """Live numbers over the last `seconds`. 429s are counted apart from server errors."""
    cutoff = time.time() - seconds
    with _lock:
        recent = [e for e in timeline if e[0] >= cutoff]
    served = [e for e in recent if e[2] != 429]
    server_errors = sum(e[2] >= 500 for e in recent)
    return {
        "seconds": seconds,
        "requests": len(recent),
        "requests_per_s": round(len(recent) / seconds, 2),
        "p95_latency_ms": round(_p95([e[1] for e in served]), 1),
        "server_error_rate": round(server_errors / len(recent), 4) if recent else 0.0,
        "rate_limited": sum(e[2] == 429 for e in recent),
        "shed": sum(e[2] == 503 for e in recent),
    }


def series(seconds: int = 180, bucket: int = 5) -> list[dict]:
    """Requests, p95 and errors per `bucket` seconds for the live chart."""
    now = time.time()
    start = now - seconds
    with _lock:
        recent = [e for e in timeline if e[0] >= start]
    out = []
    for i in range(seconds // bucket):
        lo, hi = start + i * bucket, start + (i + 1) * bucket
        b = [e for e in recent if lo <= e[0] < hi]
        served = [e[1] for e in b if e[2] != 429]
        out.append({
            "t": round(hi),
            "requests_per_s": round(len(b) / bucket, 2),
            "p95_latency_ms": round(_p95(served), 1),
            "errors": sum(e[2] >= 500 for e in b),
            "rate_limited": sum(e[2] == 429 for e in b),
        })
    return out


def slo_status() -> dict:
    """Current SLO state; logs a timeline event when a breach starts or clears."""
    w = window(30)
    enough = w["requests"] >= 20
    latency = enough and w["p95_latency_ms"] > SLO_P95_MS
    errors = enough and w["server_error_rate"] > SLO_ERROR_RATE
    limited = w["rate_limited"] > 0
    for key, now_on, on_text, off_text in (
        ("latency", latency, f"Latency SLO breached: p95 {w['p95_latency_ms']:.0f} ms over {SLO_P95_MS} ms", "Latency back within SLO"),
        ("errors", errors, f"Error SLO breached: {w['server_error_rate']:.1%} server errors", "Server errors back within SLO"),
        ("rate_limited", limited, "Rate limiting engaged", "Rate limiting idle"),
    ):
        if now_on != _breach[key]:
            _breach[key] = now_on
            note(on_text if now_on else off_text, "alert" if now_on else "ok")
    return {"latency_breach": latency, "error_breach": errors, "window": w,
            "slo": {"p95_latency_ms": SLO_P95_MS, "server_error_rate": SLO_ERROR_RATE}}
