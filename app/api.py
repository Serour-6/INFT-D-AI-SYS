"""Officer workflow API: sign-in, scoring with persistence, human decisions, batch, monitoring, admin."""
import csv
import io
import json
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Literal

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, ValidationError

from app import auth, backup, db, ops, telemetry
from app.core import ARTIFACTS, FEATURES, ROOT, Application, score
from scripts.drift import psi

router = APIRouter(prefix="/api")
state = {}  # model and version, set by app.main on startup

PSI_THRESHOLD = 0.25
MIN_DRIFT_SAMPLE = 50
MAX_BATCH_ROWS = 500

FIELD_INFO = {
    "annual_income": ("Annual income", "$", "Gross yearly income"),
    "loan_amount": ("Loan amount", "$", "Amount requested"),
    "interest_rate": ("Interest rate", "%", "Annual rate offered"),
    "term_months": ("Term", "months", "Repayment period"),
    "debt_to_income": ("Debt-to-income", "%", "Monthly debt payments as a share of income"),
    "credit_history_years": ("Credit history", "years", "Time since the first credit account"),
    "delinquencies_2y": ("Delinquencies", "in 2 years", "Payments 30+ days late in the last two years"),
    "revolving_utilization": ("Revolving utilization", "%", "Share of revolving credit in use"),
}


def field_bounds(name):
    lo = hi = None
    for m in Application.model_fields[name].metadata:
        lo = getattr(m, "ge", lo)
        hi = getattr(m, "le", hi)
    return lo, hi


def application_row(row, include_decisions=False, conn=None):
    item = {k: row[k] for k in row.keys() if k not in ("reasons",)}
    item["reasons"] = json.loads(row["reasons"])
    item["human_review_required"] = True
    if include_decisions and conn is not None:
        item["decisions"] = [dict(d) for d in conn.execute(
            "SELECT d.id, d.decision, d.rationale, d.created_at, u.name AS decided_by_name, u.email AS decided_by_email "
            "FROM decisions d JOIN users u ON u.id = d.decided_by WHERE d.application_id = ? ORDER BY d.id DESC",
            (row["id"],),
        )]
        creator = conn.execute("SELECT name FROM users WHERE id = ?", (row["created_by"],)).fetchone()
        item["created_by_name"] = creator["name"] if creator else None
    return item


def save_scored(conn, application: Application, user_id: int, source="single", batch_id=None):
    result = score(application, state["model"])
    cur = conn.execute(
        f"INSERT INTO applications (reference, {', '.join(FEATURES)}, default_probability, risk_band, reasons, "
        f"model_version, source, batch_id, created_by, created_at) VALUES (?, {', '.join('?' * len(FEATURES))}, ?, ?, ?, ?, ?, ?, ?, ?)",
        (f"tmp-{secrets.token_hex(8)}", *[getattr(application, k) for k in FEATURES], result["default_probability"],
         result["risk_band"], json.dumps(result["reasons"]), state["version"], source, batch_id, user_id, db.now()),
    )
    app_id = cur.lastrowid
    reference = f"LR-{app_id:05d}"
    conn.execute("UPDATE applications SET reference = ? WHERE id = ?", (reference, app_id))
    return app_id, reference, result


# ---------- auth ----------

class LoginBody(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


@router.post("/auth/login")
def login(body: LoginBody, response: Response):
    if auth.rate_limited(body.email):
        raise HTTPException(429, "Too many attempts. Wait five minutes, then try again.")
    with db.tx() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (body.email.strip(),)).fetchone()
        if not row or not auth.verify_password(body.password, row["password_hash"]):
            auth.record_failure(body.email)
            db.audit(conn, None, "sign_in_failed", body.email.strip()[:254])
            raise HTTPException(401, "That email and password don't match an account.")
        if not row["active"]:
            raise HTTPException(403, "This account is deactivated. Ask an administrator to reactivate it.")
        auth.clear_failures(body.email)
        auth.start_session(conn, response, row["id"])
        conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (db.now(), row["id"]))
        db.audit(conn, row["id"], "signed_in")
        row = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
    return {"user": auth.public_user(row)}


@router.post("/auth/logout")
def logout(request: Request, response: Response):
    with db.tx() as conn:
        auth.end_session(conn, request, response)
    return {"ok": True}


@router.get("/auth/me")
def me(request: Request):
    try:
        return {"user": auth.current_user(request)}
    except HTTPException:
        return {"user": None}


class PasswordBody(BaseModel):
    current_password: str
    new_password: str = Field(max_length=200)


@router.post("/auth/password")
def change_password(body: PasswordBody, user=Depends(auth.current_user)):
    auth.validate_password(body.new_password)
    with db.tx() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],)).fetchone()
        if not auth.verify_password(body.current_password, row["password_hash"]):
            raise HTTPException(400, "Current password is incorrect.")
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (auth.hash_password(body.new_password), user["id"]))
        db.audit(conn, user["id"], "password_changed")
    return {"ok": True}


@router.get("/config")
def config():
    fields = []
    for name in FEATURES:
        label, unit, help_text = FIELD_INFO[name]
        lo, hi = field_bounds(name)
        integer = Application.model_fields[name].annotation is int
        fields.append({"name": name, "label": label, "unit": unit, "help": help_text, "min": lo, "max": hi, "integer": integer})
    return {
        "demo_mode": auth.demo_mode(),
        "demo_accounts": [{"email": e, "password": p, "role": r} for e, _, r, p in auth.DEMO_USERS] if auth.demo_mode() else [],
        "model_version": state.get("version"),
        "fields": fields,
        "band_thresholds": {"medium": 0.2, "high": 0.4},
    }


# ---------- applications ----------

@router.post("/applications", status_code=201)
def create_application(application: Application, response: Response, user=Depends(auth.current_user)):
    ops.apply_scoring_drills()
    if ops.drill_active("database_outage"):
        # Degraded mode: the officer still gets an estimate, but nothing is stored.
        result = score(application, state["model"])
        response.status_code = 200
        return {**application.model_dump(), **result, "id": None, "reference": None, "status": "pending", "source": "single",
                "batch_id": None, "created_by": user["id"], "created_at": db.now(), "model_version": state["version"],
                "saved": False, "decisions": []}
    with db.tx() as conn:
        app_id, reference, result = save_scored(conn, application, user["id"])
        db.audit(conn, user["id"], "scored", reference, f"{result['risk_band']} {result['default_probability']:.4f}")
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        return {**application_row(row, True, conn), "saved": True}


def _filters(status, band, q, source):
    where, params = [], []
    if status:
        where.append("status = ?"); params.append(status)
    if band:
        where.append("risk_band = ?"); params.append(band)
    if source:
        where.append("source = ?"); params.append(source)
    if q:
        where.append("(reference LIKE ? OR batch_id LIKE ?)"); params += [f"%{q.strip()}%"] * 2
    return (" WHERE " + " AND ".join(where)) if where else "", params


@router.get("/applications")
def list_applications(
    user=Depends(auth.current_user),
    status: Literal["pending", "approved", "declined", "referred"] | None = None,
    band: Literal["low", "medium", "high"] | None = None,
    source: Literal["single", "batch"] | None = None,
    q: str | None = Query(None, max_length=60),
    sort: Literal["newest", "oldest", "riskiest", "safest"] = "newest",
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    ops.check_database()
    order = {"newest": "id DESC", "oldest": "id ASC", "riskiest": "default_probability DESC", "safest": "default_probability ASC"}[sort]
    where, params = _filters(status, band, q, source)
    with db.tx() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM applications{where}", params).fetchone()[0]
        rows = conn.execute(f"SELECT * FROM applications{where} ORDER BY {order} LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()
        return {"total": total, "items": [application_row(r) for r in rows]}


@router.get("/applications/export.csv")
def export_applications(user=Depends(auth.current_user), status: str | None = None, band: str | None = None):
    ops.check_database()
    where, params = _filters(status if status in ("pending", "approved", "declined", "referred") else None,
                             band if band in ("low", "medium", "high") else None, None, None)
    buf = io.StringIO()
    writer = csv.writer(buf)
    cols = ["reference", "created_at", *FEATURES, "default_probability", "risk_band", "model_version", "status", "source", "batch_id"]
    writer.writerow(cols)
    with db.tx() as conn:
        for row in conn.execute(f"SELECT * FROM applications{where} ORDER BY id", params):
            writer.writerow([row[c] for c in cols])
        db.audit(conn, user["id"], "exported", None, f"status={status or 'all'} band={band or 'all'}")
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="loan-applications.csv"'})


@router.get("/applications/{app_id}")
def get_application(app_id: int, user=Depends(auth.current_user)):
    ops.check_database()
    with db.tx() as conn:
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        if not row:
            raise HTTPException(404, "No application with that ID.")
        return application_row(row, True, conn)


class DecisionBody(BaseModel):
    decision: Literal["approved", "declined", "referred"]
    rationale: str = Field(min_length=15, max_length=1000)


@router.post("/applications/{app_id}/decision")
def decide(app_id: int, body: DecisionBody, user=Depends(auth.current_user)):
    ops.check_database()
    with db.tx() as conn:
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        if not row:
            raise HTTPException(404, "No application with that ID.")
        if row["status"] in ("approved", "declined") and user["role"] != "admin":
            raise HTTPException(409, "This application already has a final decision. An administrator can change it.")
        conn.execute(
            "INSERT INTO decisions (application_id, decision, rationale, decided_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (app_id, body.decision, body.rationale.strip(), user["id"], db.now()),
        )
        conn.execute("UPDATE applications SET status = ? WHERE id = ?", (body.decision, app_id))
        action = "decision_changed" if row["status"] in ("approved", "declined") else "decided"
        db.audit(conn, user["id"], action, row["reference"], f"{row['status']} -> {body.decision}")
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        return application_row(row, True, conn)


class BatchBody(BaseModel):
    csv: str = Field(min_length=1, max_length=2_000_000)
    filename: str | None = Field(None, max_length=200)


@router.post("/batch")
def batch_score(body: BatchBody, user=Depends(auth.current_user)):
    ops.check_database()
    paused = ops.batch_paused()
    if paused:
        telemetry.note("Batch upload refused: batch scoring paused under load", "alert")
        raise HTTPException(503, paused, headers={"Retry-After": "60"})
    reader = csv.DictReader(io.StringIO(body.csv.lstrip("﻿")))
    header = [h.strip() for h in (reader.fieldnames or [])]
    if header != FEATURES:
        raise HTTPException(422, f"The columns don't match. Expected, in order: {', '.join(FEATURES)}.")
    rows = list(reader)
    if not rows:
        raise HTTPException(422, "The file has a header but no rows.")
    if len(rows) > MAX_BATCH_ROWS:
        raise HTTPException(422, f"A batch can have at most {MAX_BATCH_ROWS} rows. This file has {len(rows)}.")
    batch_id = f"B-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(2).upper()}"
    scored, rejected = [], []
    with db.tx() as conn:
        for i, raw in enumerate(rows, start=2):
            try:
                application = Application(**{k.strip(): (v or "").strip() for k, v in raw.items() if k})
            except ValidationError as e:
                err = e.errors()[0]
                field = err["loc"][0] if err["loc"] else "row"
                rejected.append({"line": i, "field": field, "error": err["msg"]})
                continue
            app_id, reference, result = save_scored(conn, application, user["id"], "batch", batch_id)
            scored.append({"id": app_id, "reference": reference, **result})
        db.audit(conn, user["id"], "batch_scored", batch_id, f"{len(scored)} scored, {len(rejected)} rejected, file={body.filename or '-'}")
    bands = {b: sum(s["risk_band"] == b for s in scored) for b in ("low", "medium", "high")}
    return {"batch_id": batch_id, "scored": len(scored), "rejected": rejected, "bands": bands, "items": scored}


# ---------- dashboard, monitoring, model ----------

@router.get("/dashboard")
def dashboard(user=Depends(auth.current_user)):
    ops.check_database()
    today = datetime.now(timezone.utc).date()
    start = (today - timedelta(days=13)).isoformat()
    with db.tx() as conn:
        status_counts = dict(conn.execute("SELECT status, COUNT(*) FROM applications GROUP BY status").fetchall())
        band_counts = dict(conn.execute("SELECT risk_band, COUNT(*) FROM applications GROUP BY risk_band").fetchall())
        total, avg = conn.execute("SELECT COUNT(*), AVG(default_probability) FROM applications").fetchone()
        per_day = dict(conn.execute(
            "SELECT substr(created_at, 1, 10) d, COUNT(*) FROM applications WHERE created_at >= ? GROUP BY d", (start,)
        ).fetchall())
        decided_today = conn.execute("SELECT COUNT(*) FROM decisions WHERE created_at >= ?", (today.isoformat(),)).fetchone()[0]
        queue = conn.execute("SELECT * FROM applications WHERE status IN ('pending', 'referred') ORDER BY default_probability DESC, id LIMIT 6").fetchall()
        recent = conn.execute("SELECT * FROM applications ORDER BY id DESC LIMIT 6").fetchall()
        return {
            "total": total,
            "average_probability": round(avg, 4) if avg is not None else None,
            "status": {s: status_counts.get(s, 0) for s in ("pending", "approved", "declined", "referred")},
            "bands": {b: band_counts.get(b, 0) for b in ("low", "medium", "high")},
            "decided_today": decided_today,
            "volume": [{"date": (today - timedelta(days=13 - i)).isoformat(),
                        "count": per_day.get((today - timedelta(days=13 - i)).isoformat(), 0)} for i in range(14)],
            "queue": [application_row(r) for r in queue],
            "recent": [application_row(r) for r in recent],
        }


@router.get("/monitoring")
def monitoring(user=Depends(auth.current_user), window: int = Query(500, ge=50, le=5000)):
    ops.check_database()
    reference = np.load(ARTIFACTS / "reference.npz")["x"]
    with db.tx() as conn:
        rows = conn.execute(f"SELECT {', '.join(FEATURES)}, default_probability FROM applications ORDER BY id DESC LIMIT ?", (window,)).fetchall()
    current = np.array([[r[k] for k in FEATURES] for r in rows], dtype=float) if rows else np.empty((0, len(FEATURES)))
    drift = None
    if len(current) >= MIN_DRIFT_SAMPLE:
        drift = [{"feature": name, "label": FIELD_INFO[name][0], "psi": round(psi(reference[:, i], current[:, i]), 4),
                  "reference_mean": round(float(reference[:, i].mean()), 2), "current_mean": round(float(current[:, i].mean()), 2)}
                 for i, name in enumerate(FEATURES)]
    probs = [r["default_probability"] for r in rows]
    histogram = np.histogram(probs, bins=10, range=(0, 1))[0].tolist() if probs else [0] * 10
    return {
        "health": {"status": "ok", "model_version": state["version"], "uptime_s": round(time.time() - telemetry.started_at)},
        "metrics": telemetry.summary(state["version"]),
        "drift": drift,
        "drift_sample": len(current),
        "drift_min_sample": MIN_DRIFT_SAMPLE,
        "psi_threshold": PSI_THRESHOLD,
        "alerts": [d["label"] for d in (drift or []) if d["psi"] > PSI_THRESHOLD],
        "score_histogram": histogram,
    }


@router.get("/model")
def model_info(user=Depends(auth.current_user)):
    model = state["model"]
    coef = model.named_steps["logisticregression"].coef_[0]
    scaler = model.named_steps["standardscaler"]
    metrics = json.loads((ARTIFACTS / "training_metrics.json").read_text())
    card_path = ROOT / "docs" / "model-card.md"
    return {
        "version": state["version"],
        "available_versions": ["v1", "v0"],
        "metrics": metrics,
        "features": [{"name": n, "label": FIELD_INFO[n][0], "unit": FIELD_INFO[n][1], "weight": round(float(c), 4),
                      "training_mean": round(float(m), 2)} for n, c, m in zip(FEATURES, coef, scaler.mean_)],
        "band_thresholds": {"medium": 0.2, "high": 0.4},
        "model_card": card_path.read_text() if card_path.exists() else None,
    }


# ---------- operations ----------

_drift_cache = {"at": 0.0, "alerts": []}


def drift_alerts() -> list[str]:
    """Features past the PSI threshold over the last 500 applications, cached for a minute."""
    if time.time() - _drift_cache["at"] < 60:
        return _drift_cache["alerts"]
    alerts = []
    try:
        ops.check_database()
        reference = np.load(ARTIFACTS / "reference.npz")["x"]
        with db.tx() as conn:
            rows = conn.execute(f"SELECT {', '.join(FEATURES)} FROM applications ORDER BY id DESC LIMIT 500").fetchall()
        if len(rows) >= MIN_DRIFT_SAMPLE:
            current = np.array([[r[k] for k in FEATURES] for r in rows], dtype=float)
            alerts = [FIELD_INFO[n][0] for i, n in enumerate(FEATURES) if psi(reference[:, i], current[:, i]) > PSI_THRESHOLD]
    except ops.DatabaseUnavailable:
        alerts = _drift_cache["alerts"]
    _drift_cache.update(at=time.time(), alerts=alerts)
    return alerts


def _db_ok() -> bool:
    try:
        ops.check_database()
        with db.tx() as conn:
            conn.execute("SELECT 1").fetchone()
        return True
    except Exception:  # noqa: BLE001
        return False


@router.get("/status")
def status(user=Depends(auth.current_user)):
    """Small, frequent poll for the site-wide banner."""
    slo = telemetry.slo_status()
    return {
        "latency_breach": slo["latency_breach"],
        "error_breach": slo["error_breach"],
        "batch_paused": bool(slo["latency_breach"] or slo["error_breach"]),
        "database_ok": _db_ok(),
        "drift_alerts": drift_alerts(),
        "drills_active": [d["label"] for d in ops.drill_state() if d["active"]],
        "build": ops.build_info(),
    }


@router.get("/ops")
def operations(admin=Depends(auth.require_admin)):
    slo = telemetry.slo_status()
    with db.tx() as conn:
        audit_rows = conn.execute(
            "SELECT a.action, a.target, a.detail, a.created_at, u.name AS user_name FROM audit_log a LEFT JOIN users u ON u.id = a.user_id "
            "WHERE a.action IN ('drill_started', 'drill_stopped', 'backup_created', 'restored_from_backup', 'disaster_recovery') "
            "ORDER BY a.id DESC LIMIT 20").fetchall()
    timeline = [{"time": e["time"], "text": e["text"], "kind": e["kind"]} for e in list(telemetry.ops_events)[:40]]
    for r in audit_rows:
        ts = datetime.fromisoformat(r["created_at"]).timestamp()
        text = {"drill_started": "started a drill", "drill_stopped": "stopped a drill", "backup_created": "took a backup",
                "restored_from_backup": "restored a backup", "disaster_recovery": "Automatic recovery"}[r["action"]]
        who = r["user_name"] or "System"
        timeline.append({"time": ts, "text": f"{who} {text}: {r['target']}" if r["user_name"] else f"{text}: {r['target']} ({r['detail']})",
                         "kind": "ok" if r["action"] in ("restored_from_backup", "disaster_recovery", "drill_stopped") else "alert" if r["action"] == "drill_started" else "info"})
    # De-duplicate in-memory notes that mirror audit entries within the same second
    seen, merged = set(), []
    for t in sorted(timeline, key=lambda t: t["time"], reverse=True):
        k = (round(t["time"]), t["text"])
        if k not in seen:
            seen.add(k)
            merged.append(t)
    try:
        backups = backup.list_backups()
        backup_error = None
    except Exception as e:  # noqa: BLE001
        backups, backup_error = [], f"Couldn't list backups: {e}"
    return {
        "build": ops.build_info(),
        "model_version": state["version"],
        "uptime_s": round(time.time() - telemetry.started_at),
        "slo": slo,
        "series": telemetry.series(180, 5),
        "rate_limit": {"per_s": ops.RATE_PER_S, "burst": ops.BURST},
        "drills_enabled": ops.drills_enabled(),
        "drills": ops.drill_state(),
        "database_ok": _db_ok(),
        "drift_alerts": drift_alerts(),
        "backups": {**backup.status(), "items": backups, "list_error": backup_error},
        "timeline": merged[:30],
    }


class DrillBody(BaseModel):
    active: bool


@router.post("/ops/drills/{name}")
def toggle_drill(name: str, body: DrillBody, admin=Depends(auth.require_admin)):
    if not ops.drills_enabled():
        raise HTTPException(403, "Drills are turned off on this server. Set DRILLS_ENABLED=1 to use them.")
    if name not in ops.DRILLS:
        raise HTTPException(404, "No drill with that name.")
    label = ops.DRILLS[name]["label"]
    if body.active:  # audit before a database outage drill takes the database away
        with db.tx() as conn:
            db.audit(conn, admin["id"], "drill_started", label)
        ops.set_drill(name, True)
    else:
        ops.set_drill(name, False)
        with db.tx() as conn:
            db.audit(conn, admin["id"], "drill_stopped", label)
    return {"drills": ops.drill_state()}


@router.post("/ops/backups", status_code=201)
def backup_now(admin=Depends(auth.require_admin)):
    try:
        info = backup.create_backup("manual", admin["id"])
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"The backup didn't complete: {e}")
    telemetry.note(f"Backup taken: {info['records']} applications", "ok")
    return info


class RestoreBody(BaseModel):
    key: str | None = Field(None, max_length=300)


@router.post("/ops/restore")
def restore_backup(body: RestoreBody, admin=Depends(auth.require_admin)):
    try:
        return backup.restore(body.key, admin["id"])
    except FileNotFoundError:
        raise HTTPException(404, "There's no backup to restore yet. Take one first.")
    except ValueError:
        raise HTTPException(400, "That backup isn't one of this service's backups.")


# ---------- admin ----------

class NewUser(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    name: str = Field(min_length=1, max_length=100)
    role: Literal["officer", "admin"] = "officer"
    password: str = Field(max_length=200)


class UserPatch(BaseModel):
    role: Literal["officer", "admin"] | None = None
    active: bool | None = None
    password: str | None = Field(None, max_length=200)


@router.get("/users")
def list_users(admin=Depends(auth.require_admin)):
    with db.tx() as conn:
        return {"items": [auth.public_user(r) for r in conn.execute("SELECT * FROM users ORDER BY id")]}


@router.post("/users", status_code=201)
def create_user(body: NewUser, admin=Depends(auth.require_admin)):
    auth.validate_password(body.password)
    with db.tx() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (body.email.strip(),)).fetchone():
            raise HTTPException(409, "An account with that email already exists.")
        cur = conn.execute(
            "INSERT INTO users (email, name, role, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (body.email.strip(), body.name.strip(), body.role, auth.hash_password(body.password), db.now()),
        )
        db.audit(conn, admin["id"], "user_created", body.email.strip(), body.role)
        return auth.public_user(conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserPatch, admin=Depends(auth.require_admin)):
    if user_id == admin["id"] and (body.active is False or body.role == "officer"):
        raise HTTPException(400, "You can't deactivate or demote your own account.")
    with db.tx() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(404, "No user with that ID.")
        changes = []
        if body.role is not None and body.role != row["role"]:
            conn.execute("UPDATE users SET role = ? WHERE id = ?", (body.role, user_id)); changes.append(f"role={body.role}")
        if body.active is not None and body.active != bool(row["active"]):
            conn.execute("UPDATE users SET active = ? WHERE id = ?", (int(body.active), user_id)); changes.append(f"active={body.active}")
            if not body.active:
                conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        if body.password:
            auth.validate_password(body.password)
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (auth.hash_password(body.password), user_id))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            changes.append("password reset")
        if changes:
            db.audit(conn, admin["id"], "user_updated", row["email"], ", ".join(changes))
        return auth.public_user(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


@router.get("/audit")
def audit_log(admin=Depends(auth.require_admin), limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
              action: str | None = Query(None, max_length=40)):
    where, params = ("WHERE a.action = ?", [action]) if action else ("", [])
    with db.tx() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM audit_log a {where}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT a.*, u.name AS user_name, u.email AS user_email FROM audit_log a LEFT JOIN users u ON u.id = a.user_id "
            f"{where} ORDER BY a.id DESC LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()
        actions = [r[0] for r in conn.execute("SELECT DISTINCT action FROM audit_log ORDER BY action")]
        return {"total": total, "actions": actions, "items": [dict(r) for r in rows]}
