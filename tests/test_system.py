import csv
import os
from pathlib import Path
import asyncio
import httpx
from app.main import app
from app.core import Application, load_model, score
from scripts.check_data import check
from scripts.load_test import PAYLOAD
from scripts.drift import psi
import numpy as np
import pytest

def post(payload, headers=None):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await client.post("/score", json=payload, headers=headers)
    return asyncio.run(run())


def test_score_and_validation():
    r = post(PAYLOAD)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["default_probability"] <= 1
    assert len(body["reasons"]) == 3
    assert body["human_review_required"]
    assert post({**PAYLOAD, "annual_income": -1}).status_code == 422


def test_auth(monkeypatch):
    monkeypatch.setenv("API_KEY", "test-secret")
    assert post(PAYLOAD).status_code == 401
    assert post(PAYLOAD, headers={"X-API-Key": "test-secret"}).status_code == 200


def test_pipeline_rejects_bad_data(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("annual_income,loan_amount\n-1,10000\n")
    with pytest.raises(ValueError, match="schema mismatch"):
        check(p)


def test_drift_shift():
    a = np.arange(1000)
    assert psi(a, a) < .01
    assert psi(a, a + 1000) > .25


def test_model_version_rollback():
    application = Application(**PAYLOAD)
    old = score(application, load_model("v0")[0])["default_probability"]
    current = score(application, load_model("v1")[0])["default_probability"]
    assert old != current
