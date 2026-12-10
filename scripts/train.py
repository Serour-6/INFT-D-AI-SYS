"""Create a public reproducible synthetic cohort; never use it for credit decisions."""
import json
from pathlib import Path
import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from app.core import ARTIFACTS, FEATURES


def generate(n=6000, seed=41000):
    r = np.random.default_rng(seed)
    income = r.lognormal(np.log(69000), .48, n).clip(10000, 1000000)
    amount = r.uniform(1500, 45000, n)
    rate = r.uniform(5, 30, n)
    term = r.choice([36, 60], n)
    dti = r.uniform(0, 45, n)
    history = r.uniform(1, 35, n)
    delin = r.poisson(.4, n).clip(0, 20)
    util = r.uniform(0, 100, n)
    x = np.column_stack([income, amount, rate, term, dti, history, delin, util])
    logit = -3.2 + .000025 * amount - .000008 * income + .055 * rate + .025 * dti - .035 * history + .35 * delin + .008 * util
    p = 1 / (1 + np.exp(-logit))
    y = r.binomial(1, p)
    return x, y


def main():
    x, y = generate()
    # Fixed synthetic holdout; generated rows have no real chronology.
    train, test = slice(0, 4800), slice(4800, 6000)
    ARTIFACTS.mkdir(exist_ok=True)
    metrics = {}
    for version, c in [("v0", .15), ("v1", 1.0)]:
        model = make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=1000, random_state=41000))
        model.fit(x[train], y[train])
        joblib.dump(model, ARTIFACTS / f"model-{version}.joblib")
        pred = model.predict_proba(x[test])[:, 1]
        metrics[version] = {"auc": round(roc_auc_score(y[test], pred), 4), "brier": round(brier_score_loss(y[test], pred), 4), "test_n": len(pred), "default_rate": round(float(y[test].mean()), 4)}
    np.savez_compressed(ARTIFACTS / "reference.npz", x=x[train], y=y[train])
    (ARTIFACTS / "training_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
