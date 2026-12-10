"""Write the CSVs used in the live operations demo to demo-data/.

normal-batch.csv               100 applications that look like the training data
shifted-debt-to-income.csv     300 applications with debt-to-income raised 25 points (fires the drift alert)
bad-rows.csv                   5 rows, 2 of them invalid, to show row-level rejection

Run: python -m scripts.make_demo_data
"""
import csv
import random

import numpy as np

from app.core import ARTIFACTS, FEATURES, ROOT, Application

OUT = ROOT / "demo-data"
INTEGER = {"term_months", "delinquencies_2y"}


def rows(n, seed, shift=None):
    x = np.load(ARTIFACTS / "reference.npz")["x"]
    rng = random.Random(seed)
    out = []
    for idx in rng.sample(range(len(x)), len(x)):
        r = {k: (int(round(v)) if k in INTEGER else round(float(v), 2)) for k, v in zip(FEATURES, x[idx])}
        if shift:
            name, delta = shift
            r[name] = round(min(100.0, r[name] + delta), 2)
        try:
            Application(**r)
        except Exception:
            continue
        out.append(r)
        if len(out) == n:
            return out
    return out


def write(name, data):
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FEATURES)
        w.writeheader()
        w.writerows(data)
    print(f"{name}: {len(data)} rows")


if __name__ == "__main__":
    write("normal-batch.csv", rows(100, 11))
    write("shifted-debt-to-income.csv", rows(300, 12, ("debt_to_income", 25)))
    bad = rows(3, 13)
    bad.insert(1, {**bad[0], "annual_income": -5000})
    bad.append({**bad[0], "interest_rate": 55})
    write("bad-rows.csv", bad)
