import hmac
import json
import os
import time
from datetime import datetime, timezone

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import api, auth, backup, db, ops, telemetry
from app.core import ROOT, Application, load_model, score

app = FastAPI(title="Loan Risk Review Prototype", version="2.1")
model, version = load_model()
api.state.update(model=model, version=version)
backup.recover_on_startup()  # a fresh server restores the latest backup before anything else touches the database
db.init()
backup.log_recovery()
auth.seed_users()
if auth.demo_mode() and os.getenv("SEED_DEMO_DATA", "1") != "0":
    from scripts.seed_demo import seed
    seed()
backup.start_background()

STATIC = ROOT / "app" / "static"


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.perf_counter()
    if ops.rate_limited_path(request):
        allowed, retry_after = ops.allow(ops.client_id(request))
        if not allowed:
            telemetry.record(time.perf_counter() - start, 429)
            return JSONResponse({"detail": "Too many requests from this client. Slow down and try again in a moment."},
                                status_code=429, headers={"Retry-After": str(max(1, round(retry_after)))})
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        telemetry.record(time.perf_counter() - start, response.status_code)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


_HEALTH_SAMPLE = Application(annual_income=70000, loan_amount=15000, interest_rate=12, term_months=36, debt_to_income=20,
                             credit_history_years=10, delinquencies_2y=0, revolving_utilization=35)


@app.exception_handler(ops.DatabaseUnavailable)
async def database_unavailable(request: Request, exc: ops.DatabaseUnavailable):
    return JSONResponse({"detail": "Records can't be reached right now. Scoring still works, but nothing can be saved or opened. Try again shortly."},
                        status_code=503, headers={"Retry-After": "30"})


@app.get("/health")
def health():
    """Real checks, not just 'the process is up'. A broken model is unhealthy (503); a lost database is degraded."""
    checks = {}
    try:
        p = score(_HEALTH_SAMPLE, model)["default_probability"]
        checks["model"] = "ok" if 0 <= p <= 1 else "bad output"
    except Exception as e:  # noqa: BLE001
        checks["model"] = f"failed: {type(e).__name__}"
    try:
        ops.check_database()
        with db.tx() as conn:
            conn.execute("SELECT 1").fetchone()
        checks["database"] = "ok"
    except ops.DatabaseUnavailable:
        checks["database"] = "unavailable (drill)"
    except Exception as e:  # noqa: BLE001
        checks["database"] = f"failed: {type(e).__name__}"
    b = backup.state["last_backup"]
    checks["last_backup_age_s"] = round(time.time() - b["created_at"]) if b else None
    status = "ok" if checks["model"] == "ok" and checks["database"] == "ok" else "degraded" if checks["model"] == "ok" else "unhealthy"
    body = {"status": status, "model_version": version, "commit": ops.build_info()["commit"], "checks": checks}
    return JSONResponse(body, status_code=503 if status == "unhealthy" else 200)


@app.get("/metrics")
def metrics():
    return telemetry.summary(version)


@app.post("/score")
def score_application(application: Application, x_api_key: str | None = Header(default=None)):
    """Stateless scoring for API clients and load tests. The officer UI uses /api/applications instead."""
    expected = os.getenv("API_KEY")
    if expected and not hmac.compare_digest(x_api_key or "", expected):
        raise HTTPException(401, "invalid API key")
    ops.apply_scoring_drills()
    result = score(application, model)
    # Structured log excludes applicant fields and identifiers.
    print(json.dumps({"event": "score", "time": datetime.now(timezone.utc).isoformat(), "model_version": version, "risk_band": result["risk_band"], "default_probability": result["default_probability"]}), flush=True)
    return {**result, "model_version": version}


app.include_router(api.router)

if (STATIC / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    """Serve the built officer app. Every non-API route returns index.html so client routing works."""
    if path.startswith("api/"):
        raise HTTPException(404, "Not found")
    candidate = (STATIC / path).resolve()
    if path and candidate.is_file() and STATIC.resolve() in candidate.parents:
        return FileResponse(candidate)
    index = STATIC / "index.html"
    if index.exists():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return HTMLResponse("<!doctype html><title>Loan risk review</title><p>The officer app hasn't been built. "
                        "Run <code>npm ci && npm run build</code> in <code>frontend/</code>, or use the API at <a href='/docs'>/docs</a>.</p>")
