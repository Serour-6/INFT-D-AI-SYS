"""Population stability index against the fixed training reference."""
import argparse
import json
import numpy as np
from app.core import ARTIFACTS, FEATURES


def psi(reference, current):
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, 11)))
    edges[0], edges[-1] = -np.inf, np.inf
    a = np.histogram(reference, bins=edges)[0] / len(reference)
    b = np.histogram(current, bins=edges)[0] / len(current)
    a, b = np.clip(a, 1e-6, 1), np.clip(b, 1e-6, 1)
    return float(np.sum((b - a) * np.log(b / a)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inject-shift", action="store_true")
    args = parser.parse_args()
    x = np.load(ARTIFACTS / "reference.npz")["x"]
    current = x[-1000:].copy()
    if args.inject_shift:
        current[:, FEATURES.index("debt_to_income")] += 25
    results = {name: round(psi(x[:, i], current[:, i]), 4) for i, name in enumerate(FEATURES)}
    print(json.dumps({"psi": results, "threshold": .25, "alerts": [k for k, v in results.items() if v > .25]}, indent=2))
