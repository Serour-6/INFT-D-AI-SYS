# Presentation notes (15 minutes)

Use the slide deck as a guide and demonstrate the actual local service. Rehearse with the exact computer and connection you will use in class. Keep the synthetic example prefilled and never enter personal data.

| Time | Slides | Message and evidence |
| --- | --- | --- |
| 0:00-1:30 | 1-2 | State the officer problem, the human decision boundary, and the honest demo-only recommendation. |
| 1:30-3:30 | 3 | Walk through six layers. Point to `app/main.py`, `app/core.py`, the Dockerfile, and the local-to-Cloud Run mapping. |
| 3:30-5:00 | 4 | Explain the five pipeline stages, synthetic holdout, AUC/Brier limits, and schema failure. Run `python -m pytest -q`. |
| 5:00-6:30 | 5 | Show the three measured load runs and the demo SLO. Distinguish local performance from unmeasured cloud cold starts. |
| 6:30-8:00 | 6 | Run `python -m scripts.drift --inject-shift`; identify the 0.25 trigger and 6.9878 DTI PSI. Explain that drift starts an investigation, not retraining. |
| 8:00-9:30 | 7 | Explain the proposal-to-build changes and the dated decision log. Do not claim earlier Git commits. |
| 9:30-12:30 | 8 | Score the synthetic example; show probability, band, reasons, review flag, and version. Open `/metrics`. Restart as v0 and show `/health` plus one score. |
| 12:30-15:00 | 9 and Q&A | Give the go-for-demo/no-go-for-lending recommendation and the four next gates: owner, approved data, protected-group audit, private cloud test. |

## Demo commands

Start the service from the project folder with `python -m uvicorn app.main:app --port 8080`. Open `http://127.0.0.1:8080/` and use only the prefilled synthetic application. In another terminal:

```powershell
python -m pytest -q
python -m scripts.check_data tests/fixtures/bad-loans.csv
python -m scripts.drift --inject-shift
python -m scripts.subgroup_check
python -m scripts.load_test --concurrency 5 --requests 100
```

To show rollback, stop the server, set `MODEL_VERSION=v0` in the server terminal, restart the same command, and open `http://127.0.0.1:8080/health`. In PowerShell use `$env:MODEL_VERSION='v0'`. Restore v1 by setting it to `v1` and restarting. If you use Docker, follow the README commands and set `MODEL_VERSION` on `docker run`.

## Likely panel questions

**Why synthetic data?** The permitted working slice can demonstrate deployment choices without unauthorized real applicant data. Its accuracy does not establish real lending validity.

**Why logistic regression instead of LightGBM?** A small interpretable baseline was enough to exercise validation, serving, monitoring, and rollback. The proposal change is documented.

**Are the three reasons adverse-action reasons?** No. They are signed local linear contributions relative to training means and require a separate legal and model review before real use.

**What does the subgroup result prove?** It proves the check executes on loan-term groups. Loan term is not a protected attribute, so it does not establish fairness.

**What happens when PSI exceeds 0.25?** Pause retraining, inspect schema and upstream distribution, then require approved data review, holdout evaluation, fairness review, and owner sign-off.

**Why Cloud Run?** Sporadic requests and limited operating capacity favor request-based scaling with zero minimum instances. The target design is not evidence of a completed cloud deployment.

**What do the course scorecards say?** Readiness scores data 2, model 2, infrastructure 2, organizational 1, risk 2, cost 2. The organizational 1 triggers a pre-launch leadership conversation. Environment fit scores data 3, cost 5, operations 5, latency 3; average 4.0 with spread 2 and no hard-limit 1 recommends cloud as a conditional target.

**What is still missing for the rubric?** Docker build/run verification, the remaining lecture maturity tables, and authentic commits and report contributions from every member in the published private GitHub repository.
