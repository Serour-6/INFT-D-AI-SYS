"""Operational controls: build info, health checks, rate limiting, load shedding and incident drills."""
import json
import os
import random
import threading
import time

from fastapi import HTTPException, Request

from app import telemetry
from app.core import ROOT

# ---------- build info ----------

def build_info() -> dict:
    """Commit and build time stamped into deploy bundles by CI; 'dev' locally."""
    path = ROOT / "app" / "build_info.json"
    info = {"commit": os.getenv("GIT_COMMIT", "dev"), "built_at": None, "version": os.getenv("APP_VERSION", "2.1")}
    if path.exists():
        try:
            info.update(json.loads(path.read_text()))
        except ValueError:
            pass
    return info


# ---------- rate limiting ----------

RATE_PER_S = float(os.getenv("RATE_LIMIT_PER_S", "5"))
BURST = float(os.getenv("RATE_LIMIT_BURST", "20"))
_buckets: dict[str, list[float]] = {}
_bucket_lock = threading.Lock()


TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "2"))


def client_id(request: Request) -> str:
    """Who to rate-limit: the signed-in session, or else the caller's IP.

    Only proxies we run append to X-Forwarded-For after the viewer: CloudFront adds the viewer's
    address and the Beanstalk nginx proxy adds CloudFront's. So the viewer is TRUSTED_PROXY_HOPS
    entries from the end; anything further left was sent by the client and can be forged.
    """
    session = request.cookies.get("lr_session")
    if session:
        return "session:" + session[:16]
    chain = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    chain.append(request.client.host if request.client else "unknown")
    return "ip:" + chain[max(0, len(chain) - 1 - TRUSTED_PROXY_HOPS)]


def allow(key: str) -> tuple[bool, float]:
    """Token bucket per client: RATE_PER_S sustained, BURST at once. Returns (allowed, retry_after_s)."""
    now = time.monotonic()
    with _bucket_lock:
        tokens, last = _buckets.get(key, [BURST, now])
        tokens = min(BURST, tokens + (now - last) * RATE_PER_S)
        if tokens >= 1:
            _buckets[key] = [tokens - 1, now]
            return True, 0.0
        _buckets[key] = [tokens, now]
        return False, round((1 - tokens) / RATE_PER_S, 2)


RATE_LIMITED_PATHS = ("/score", "/api/applications", "/api/batch")


def rate_limited_path(request: Request) -> bool:
    return request.method == "POST" and request.url.path.startswith(RATE_LIMITED_PATHS)


# ---------- incident drills ----------

DRILLS = {
    "slow_model": {"label": "Slow model", "help": "Adds 800 ms to every score, as if the model server were overloaded."},
    "error_burst": {"label": "Error burst", "help": "Fails 25% of scoring requests with a server error."},
    "database_outage": {"label": "Database outage", "help": "Scoring keeps working; saving and reading records fail."},
}
DRILL_MAX_S = 15 * 60
_drills: dict[str, float] = {}  # name -> started_at


def drills_enabled() -> bool:
    return os.getenv("DRILLS_ENABLED", os.getenv("DEMO_MODE", "1")) != "0"


def drill_active(name: str) -> bool:
    started = _drills.get(name)
    if started and time.time() - started > DRILL_MAX_S:
        _drills.pop(name, None)
        telemetry.note(f"{DRILLS[name]['label']} drill ended automatically after 15 minutes", "ok")
        return False
    return started is not None


def set_drill(name: str, active: bool):
    # The audit trail records who started and stopped it; the timeline shows those entries.
    if active:
        _drills[name] = time.time()
    else:
        _drills.pop(name, None)


def drill_state() -> list[dict]:
    return [{"name": n, **meta, "active": drill_active(n), "started_at": _drills.get(n)} for n, meta in DRILLS.items()]


def apply_scoring_drills():
    """Called on every score. Simulates a slow or failing model when those drills are on."""
    if drill_active("slow_model"):
        time.sleep(0.8)
    if drill_active("error_burst") and random.random() < 0.25:
        raise HTTPException(500, "Scoring failed (error burst drill). Try again.")


class DatabaseUnavailable(Exception):
    pass


def check_database():
    if drill_active("database_outage"):
        raise DatabaseUnavailable()


# ---------- load shedding ----------

def batch_paused() -> str | None:
    """Pause bulk work while the service is missing its latency or error SLO, so single assessments stay fast."""
    status = telemetry.slo_status()
    if status["latency_breach"] or status["error_breach"]:
        return "Batch scoring is paused while the service is under heavy load. Single assessments still work. Try the batch again in a minute."
    return None
