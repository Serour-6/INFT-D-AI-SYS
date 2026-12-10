"""Evaluate a non-protected application subgroup; not a legal fairness audit."""
import json
import joblib
from sklearn.metrics import brier_score_loss, roc_auc_score
from app.core import ARTIFACTS, FEATURES
from scripts.train import generate


if __name__ == "__main__":
    x, y = generate()
    x, y = x[4800:], y[4800:]
    model = joblib.load(ARTIFACTS / "model-v1.joblib")
    scores = model.predict_proba(x)[:, 1]
    groups = {}
    for term in (36, 60):
        mask = x[:, FEATURES.index("term_months")] == term
        groups[str(term)] = {"n": int(mask.sum()), "brier": round(brier_score_loss(y[mask], scores[mask]), 4), "auc": round(roc_auc_score(y[mask], scores[mask]), 4)}
    gap = abs(groups["36"]["brier"] - groups["60"]["brier"])
    print(json.dumps({"term_months": groups, "brier_gap": round(gap, 4), "demo_threshold": .05, "passes_demo_threshold": bool(gap <= .05), "note": "Loan term is not a protected attribute; this does not establish lending fairness."}, indent=2))
