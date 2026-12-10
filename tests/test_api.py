"""Officer workflow API: sign-in, scoring, decisions, batch, monitoring and admin."""
from fastapi.testclient import TestClient

from app.main import app
from scripts.load_test import PAYLOAD

ADMIN = {"email": "admin@demo.local", "password": "demo-admin-2026"}
OFFICER = {"email": "officer@demo.local", "password": "demo-officer-2026"}


def signed_in(creds):
    client = TestClient(app)
    r = client.post("/api/auth/login", json=creds)
    assert r.status_code == 200, r.text
    return client


def test_sign_in_required_and_wrong_password():
    client = TestClient(app)
    assert client.get("/api/auth/me").json() == {"user": None}
    assert client.get("/api/applications").status_code == 401
    assert client.post("/api/auth/login", json={**OFFICER, "password": "nope"}).status_code == 401
    officer = signed_in(OFFICER)
    assert officer.get("/api/auth/me").json()["user"]["role"] == "officer"
    officer.post("/api/auth/logout")
    assert officer.get("/api/applications").status_code == 401


def test_score_decide_and_audit():
    officer = signed_in(OFFICER)
    created = officer.post("/api/applications", json=PAYLOAD)
    assert created.status_code == 201
    item = created.json()
    assert item["reference"].startswith("LR-") and item["status"] == "pending" and len(item["reasons"]) == 3
    assert officer.post(f"/api/applications/{item['id']}/decision", json={"decision": "approved", "rationale": "short"}).status_code == 422
    decided = officer.post(f"/api/applications/{item['id']}/decision",
                           json={"decision": "approved", "rationale": "Income comfortably covers the requested payment."})
    assert decided.json()["status"] == "approved" and decided.json()["decisions"][0]["decided_by_email"] == OFFICER["email"]
    # Officers can't overturn a final decision; administrators can.
    again = {"decision": "declined", "rationale": "Changing my mind after a second look."}
    assert officer.post(f"/api/applications/{item['id']}/decision", json=again).status_code == 409
    admin = signed_in(ADMIN)
    assert admin.post(f"/api/applications/{item['id']}/decision", json=again).json()["status"] == "declined"
    actions = [a["action"] for a in admin.get("/api/audit").json()["items"]]
    assert {"scored", "decided", "decision_changed"} <= set(actions)
    assert officer.get("/api/audit").status_code == 403


def test_list_filter_and_export():
    officer = signed_in(OFFICER)
    officer.post("/api/applications", json={**PAYLOAD, "debt_to_income": 60, "delinquencies_2y": 6})
    listing = officer.get("/api/applications", params={"sort": "riskiest", "limit": 5}).json()
    assert listing["total"] >= 1
    probs = [i["default_probability"] for i in listing["items"]]
    assert probs == sorted(probs, reverse=True)
    export = officer.get("/api/applications/export.csv")
    assert export.status_code == 200 and export.text.startswith("reference,created_at,annual_income")


def test_batch_scores_valid_rows_and_reports_bad_ones():
    officer = signed_in(OFFICER)
    header = "annual_income,loan_amount,interest_rate,term_months,debt_to_income,credit_history_years,delinquencies_2y,revolving_utilization"
    body = f"{header}\n70000,15000,12,36,20,10,0,35\n-5,15000,12,36,20,10,0,35\n52000,30000,18,60,38,3,2,80\n"
    r = officer.post("/api/batch", json={"csv": body}).json()
    assert r["scored"] == 2 and r["rejected"][0]["line"] == 3 and r["rejected"][0]["field"] == "annual_income"
    assert officer.post("/api/batch", json={"csv": "a,b\n1,2\n"}).status_code == 422


def test_dashboard_monitoring_and_model():
    officer = signed_in(OFFICER)
    dash = officer.get("/api/dashboard").json()
    assert len(dash["volume"]) == 14 and set(dash["bands"]) == {"low", "medium", "high"}
    mon = officer.get("/api/monitoring").json()
    assert mon["health"]["status"] == "ok" and len(mon["score_histogram"]) == 10
    model = officer.get("/api/model").json()
    assert model["version"] == "v1" and len(model["features"]) == 8


def test_admin_manages_users():
    admin = signed_in(ADMIN)
    new = {"email": "new.officer@demo.local", "name": "New Officer", "role": "officer", "password": "short"}
    assert admin.post("/api/users", json=new).status_code == 422
    created = admin.post("/api/users", json={**new, "password": "long-enough-pass"})
    assert created.status_code == 201
    uid = created.json()["id"]
    assert signed_in({"email": new["email"], "password": "long-enough-pass"})
    assert admin.patch(f"/api/users/{uid}", json={"active": False}).json()["active"] is False
    assert TestClient(app).post("/api/auth/login", json={"email": new["email"], "password": "long-enough-pass"}).status_code == 403
    me = admin.get("/api/auth/me").json()["user"]["id"]
    assert admin.patch(f"/api/users/{me}", json={"active": False}).status_code == 400
