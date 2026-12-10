"""Fill an empty database with synthetic applications so the demo has history to show.

Rows come from the synthetic training reference, so drift stays near zero. They're tagged
with batch ID DEMO-SEED and spread over the last 14 days. Run: python -m scripts.seed_demo
"""
import json
import random
from datetime import datetime, timedelta, timezone

import numpy as np

from app import db
from app.core import ARTIFACTS, FEATURES, Application, load_model, score

RATIONALES = {
    "approved": ["Payment fits comfortably within stated income; clean recent history.",
                 "Low modelled risk and stable credit history. Standard terms."],
    "declined": ["Debt load is already high relative to income; recent delinquencies.",
                 "Requested amount is large for the income shown; utilization near limit."],
    "referred": ["Mixed signals. Sending to senior review for a second opinion.",
                 "Borderline score; needs income verification before a decision."],
}


def seed(n=120, rng_seed=7):
    with db.tx() as conn:
        if conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]:
            return 0
        officer = conn.execute("SELECT id FROM users WHERE role = 'officer' ORDER BY id LIMIT 1").fetchone() \
            or conn.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()
        if not officer:
            return 0
        model, version = load_model()
        rng = random.Random(rng_seed)
        x = np.load(ARTIFACTS / "reference.npz")["x"]
        now = datetime.now(timezone.utc)
        for i, idx in enumerate(rng.sample(range(len(x)), n)):
            values = {k: (int(round(v)) if k in ("term_months", "delinquencies_2y") else round(float(v), 2)) for k, v in zip(FEATURES, x[idx])}
            try:
                application = Application(**values)
            except Exception:
                continue
            result = score(application, model)
            created = (now - timedelta(days=13 * (n - i) / n, minutes=rng.randint(0, 600))).isoformat(timespec="seconds")
            cur = conn.execute(
                f"INSERT INTO applications (reference, {', '.join(FEATURES)}, default_probability, risk_band, reasons, model_version, "
                f"source, batch_id, created_by, created_at) VALUES (?, {', '.join('?' * len(FEATURES))}, ?, ?, ?, ?, 'batch', 'DEMO-SEED', ?, ?)",
                (f"seed-{i}", *values.values(), result["default_probability"], result["risk_band"], json.dumps(result["reasons"]),
                 version, officer["id"], created),
            )
            app_id = cur.lastrowid
            conn.execute("UPDATE applications SET reference = ? WHERE id = ?", (f"LR-{app_id:05d}", app_id))
            if i < n * 0.7:  # older applications have been reviewed; the newest wait in the queue
                band = result["risk_band"]
                decision = {"low": "approved", "high": "declined"}.get(band, "referred") if rng.random() < .85 else "referred"
                conn.execute(
                    "INSERT INTO decisions (application_id, decision, rationale, decided_by, created_at) VALUES (?, ?, ?, ?, ?)",
                    (app_id, decision, rng.choice(RATIONALES[decision]), officer["id"], created),
                )
                conn.execute("UPDATE applications SET status = ? WHERE id = ?", (decision, app_id))
        db.audit(conn, None, "demo_data_seeded", "DEMO-SEED", f"{n} synthetic applications")
    return n


if __name__ == "__main__":
    db.init()
    print(f"Seeded {seed()} applications")
