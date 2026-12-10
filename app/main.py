import hmac
import json
import os
import time
from collections import deque
from datetime import datetime, timezone
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from app.core import Application, load_model, score

app = FastAPI(title="Loan Risk Review Prototype", version="1.0")
model, version = load_model()
events = deque(maxlen=1000)


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    events.append((time.perf_counter() - start, response.status_code))
    return response


@app.get("/health")
def health():
    return {"status": "ok", "model_version": version}


@app.get("/metrics")
def metrics():
    latencies = sorted(x[0] for x in events)
    n = len(events)
    return {"requests": n, "error_rate": sum(code >= 400 for _, code in events) / n if n else 0, "p95_latency_ms": round(latencies[max(0, int(.95 * n) - 1)] * 1000, 2) if n else 0, "model_version": version}


@app.post("/score")
def score_application(application: Application, x_api_key: str | None = Header(default=None)):
    expected = os.getenv("API_KEY")
    if expected and not hmac.compare_digest(x_api_key or "", expected):
        raise HTTPException(401, "invalid API key")
    result = score(application, model)
    # Structured log excludes applicant fields and identifiers.
    print(json.dumps({"event": "score", "time": datetime.now(timezone.utc).isoformat(), "model_version": version, "risk_band": result["risk_band"], "default_probability": result["default_probability"]}), flush=True)
    return {**result, "model_version": version}


@app.get("/", response_class=HTMLResponse)
def officer_screen():
    return '''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Loan risk review</title><style>body{font:16px system-ui;max-width:720px;margin:40px auto;padding:0 18px;color:#172331}h1{font-size:1.8rem}form{display:grid;grid-template-columns:1fr 1fr;gap:14px}label{display:grid;gap:5px}input{padding:9px;border:1px solid #aab6c3;border-radius:5px}button{grid-column:1/-1;padding:12px;background:#153f69;color:white;border:0;border-radius:5px}pre{white-space:pre-wrap;background:#edf3f8;padding:16px}small{color:#455}@media(max-width:520px){form{grid-template-columns:1fr}}</style></head><body><h1>Loan risk review prototype</h1><p>Synthetic-data demonstration. A human makes every credit decision.</p><form id="f"></form><pre id="out">Enter an application to see a score.</pre><small>For a local demo, enter the API key if configured. Do not enter personal data.</small><script>const fields={annual_income:70000,loan_amount:15000,interest_rate:12,term_months:36,debt_to_income:20,credit_history_years:10,delinquencies_2y:0,revolving_utilization:35};let f=document.querySelector('#f');for(let [k,v] of Object.entries(fields))f.insertAdjacentHTML('beforeend',`<label>${k.replaceAll('_',' ')}<input name="${k}" type="number" step="any" value="${v}" required></label>`);f.insertAdjacentHTML('beforeend','<label>API key<input name="api_key" type="password"></label><button>Score application</button>');f.onsubmit=async e=>{e.preventDefault();let d=Object.fromEntries(new FormData(f));let key=d.api_key;delete d.api_key;for(let k in d)d[k]=Number(d[k]);let r=await fetch('/score',{method:'POST',headers:{'Content-Type':'application/json','X-API-Key':key},body:JSON.stringify(d)});document.querySelector('#out').textContent=JSON.stringify(await r.json(),null,2)}</script></body></html>'''
