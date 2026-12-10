"""Operations: health checks, drills, degraded mode, rate limiting, load shedding and backups."""
import time

from fastapi.testclient import TestClient

from app import backup, db, ops, telemetry
from app.main import app
from scripts.load_test import PAYLOAD

ADMIN = {"email": "admin@demo.local", "password": "demo-admin-2026"}
OFFICER = {"email": "officer@demo.local", "password": "demo-officer-2026"}


def signed_in(creds):
    c = TestClient(app)
    assert c.post("/api/auth/login", json=creds).status_code == 200
    return c


def test_health_reports_real_checks():
    body = TestClient(app).get("/health").json()
    assert body["status"] == "ok" and body["checks"]["model"] == "ok" and body["checks"]["database"] == "ok"
    assert body["model_version"] == "v1"


def test_database_outage_drill_degrades_but_keeps_scoring():
    admin, officer = signed_in(ADMIN), signed_in(OFFICER)
    assert officer.post("/api/ops/drills/database_outage", json={"active": True}).status_code == 403
    assert admin.post("/api/ops/drills/database_outage", json={"active": True}).status_code == 200
    try:
        r = officer.post("/api/applications", json=PAYLOAD)
        assert r.status_code == 200 and r.json()["saved"] is False and 0 <= r.json()["default_probability"] <= 1
        assert officer.get("/api/applications").status_code == 503
        health = TestClient(app).get("/health")
        assert health.status_code == 200 and health.json()["status"] == "degraded"
        assert officer.get("/api/status").json()["database_ok"] is False
    finally:
        admin.post("/api/ops/drills/database_outage", json={"active": False})
    assert officer.post("/api/applications", json=PAYLOAD).json()["saved"] is True


def test_slow_model_drill_adds_latency():
    admin = signed_in(ADMIN)
    admin.post("/api/ops/drills/slow_model", json={"active": True})
    try:
        start = time.perf_counter()
        assert TestClient(app).post("/score", json=PAYLOAD).status_code == 200
        assert time.perf_counter() - start >= 0.75
    finally:
        admin.post("/api/ops/drills/slow_model", json={"active": False})


def test_token_bucket_limits_a_burst():
    key = f"test-{time.time()}"
    results = [ops.allow(key)[0] for _ in range(int(ops.BURST) + 5)]
    assert all(results[: int(ops.BURST)]) and not all(results)


def test_batch_pauses_when_latency_slo_is_breached():
    officer = signed_in(OFFICER)
    now = time.time()
    for _ in range(40):  # pretend the last 30 s were slow
        telemetry.timeline.append((now, 2.0, 200))
    try:
        header = "annual_income,loan_amount,interest_rate,term_months,debt_to_income,credit_history_years,delinquencies_2y,revolving_utilization"
        r = officer.post("/api/batch", json={"csv": f"{header}\n70000,15000,12,36,20,10,0,35\n"})
        assert r.status_code == 503 and "paused" in r.json()["detail"]
    finally:
        telemetry.timeline.clear()
        telemetry.slo_status()


def test_backup_restore_round_trip():
    admin = signed_in(ADMIN)
    created = admin.post("/api/ops/backups")
    assert created.status_code == 201
    count = created.json()["records"]
    officer = signed_in(OFFICER)
    officer.post("/api/applications", json=PAYLOAD)
    with db.tx() as conn:
        assert conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0] == count + 1
    restored = admin.post("/api/ops/restore", json={})
    assert restored.status_code == 200 and restored.json()["records"] == count
    with db.tx() as conn:
        assert conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0] == count
    assert admin.get("/api/auth/me").json()["user"] is not None  # sessions survive a restore
    ops_view = admin.get("/api/ops").json()
    assert ops_view["backups"]["items"] and ops_view["backups"]["store"] == "local"


def test_fresh_server_recovers_from_latest_backup(tmp_path, monkeypatch):
    backup.create_backup("manual")
    with db.tx() as conn:
        expected = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
    fresh = tmp_path / "fresh.db"
    monkeypatch.setenv("DATABASE_PATH", str(fresh))
    backup.store().put(f"{backup.PREFIX}/heartbeat.json", b'{"time": %f}' % (time.time() - 90))
    backup.recover_on_startup()
    assert fresh.exists()
    r = backup.state["recovery"]
    assert r["records"] == expected and 85 <= r["downtime_s"] <= 120
    backup.state["recovery"] = None


def test_client_id_ignores_forged_forwarded_for():
    from starlette.requests import Request

    def req(xff=None, cookie=None):
        headers = [(b"x-forwarded-for", xff.encode())] if xff else []
        if cookie:
            headers.append((b"cookie", f"lr_session={cookie}".encode()))
        return Request({"type": "http", "headers": headers, "client": ("10.0.0.5", 1234)})

    # forged, viewer (added by CloudFront), edge (added by nginx), then nginx itself as the socket peer
    assert ops.client_id(req("6.6.6.6, 203.0.113.9, 130.176.1.1")) == "ip:203.0.113.9"
    assert ops.client_id(req()) == "ip:10.0.0.5"
    assert ops.client_id(req("1.2.3.4", cookie="abcdefghijklmnopqrstu")).startswith("session:")
