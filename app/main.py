import hmac
import json
import os
import time
from datetime import datetime, timezone

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app import api, auth, db, telemetry
from app.core import ROOT, Application, load_model, score

app = FastAPI(title="Loan Risk Review Prototype", version="2.0")
model, version = load_model()
api.state.update(model=model, version=version)
db.init()
auth.seed_users()
if auth.demo_mode() and os.getenv("SEED_DEMO_DATA", "1") != "0":
    from scripts.seed_demo import seed
    seed()

STATIC = ROOT / "app" / "static"


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        telemetry.record(time.perf_counter() - start, response.status_code)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


@app.get("/health")
def health():
    return {"status": "ok", "model_version": version}


@app.get("/metrics")
def metrics():
    return telemetry.summary(version)


@app.post("/score")
def score_application(application: Application, x_api_key: str | None = Header(default=None)):
    """Stateless scoring for API clients and load tests. The officer UI uses /api/applications instead."""
    expected = os.getenv("API_KEY")
    if expected and not hmac.compare_digest(x_api_key or "", expected):
        raise HTTPException(401, "invalid API key")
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
