"""Deterministic synthetic loan prototype. Scores are for demonstration only."""
import json
import os
from pathlib import Path
import joblib
import numpy as np
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
FEATURES = ["annual_income", "loan_amount", "interest_rate", "term_months", "debt_to_income", "credit_history_years", "delinquencies_2y", "revolving_utilization"]


class Application(BaseModel):
    annual_income: float = Field(ge=10000, le=1000000)
    loan_amount: float = Field(ge=1000, le=100000)
    interest_rate: float = Field(ge=0, le=40)
    term_months: int = Field(ge=12, le=84)
    debt_to_income: float = Field(ge=0, le=100)
    credit_history_years: float = Field(ge=0, le=60)
    delinquencies_2y: int = Field(ge=0, le=20)
    revolving_utilization: float = Field(ge=0, le=100)


def vector(a: Application):
    return np.array([[getattr(a, k) for k in FEATURES]], dtype=float)


def load_model(version=None):
    version = version or os.getenv("MODEL_VERSION", "v1")
    if version not in ("v1", "v0"):
        raise ValueError("MODEL_VERSION must be v1 or v0")
    return joblib.load(ARTIFACTS / f"model-{version}.joblib"), version


def score(a: Application, model):
    x = vector(a)
    probability = float(model.predict_proba(x)[0, 1])
    # Linear contribution relative to training means. This is a local explanation,
    # not a causal reason or an adverse-action notice.
    coef = model.named_steps["logisticregression"].coef_[0]
    scaler = model.named_steps["standardscaler"]
    contributions = (x[0] - scaler.mean_) / scaler.scale_ * coef
    order = np.argsort(np.abs(contributions))[::-1][:3]
    reasons = [{"feature": FEATURES[i], "direction": "raises risk" if contributions[i] > 0 else "lowers risk"} for i in order]
    return {"default_probability": round(probability, 4), "risk_band": "high" if probability >= .4 else "medium" if probability >= .2 else "low", "reasons": reasons, "human_review_required": True}
