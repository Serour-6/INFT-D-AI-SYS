# Decision Log

These entries document decisions made in this build on 2026-12-07 and 2026-12-09. They link to files as evidence, not to historical student commits. The project folder was supplied without Git history; a new local repository was initialized on 2026-12-09, so earlier team contributions cannot be verified.

| Date | Decision and reason | Phase | Evidence |
|---|---|---|---|
| 2026-12-07 | Use synthetic data because LendingClub source was unavailable locally and brief permits synthetic demos. | 1 | `scripts/train.py` |
| 2026-12-07 | Keep Cloud Run as target because request-based scaling fits intermittent scoring. | 2 | `Dockerfile`, `README.md` |
| 2026-12-07 | Limit features to eight application-time numeric fields to make leakage checks inspectable. | 3 | `app/core.py` |
| 2026-12-07 | Reject CSV schema errors and invalid ranges before training. | 3 | `scripts/check_data.py` |
| 2026-12-07 | Serve logistic regression for small, interpretable baseline and quick loading. | 4 | `scripts/train.py` |
| 2026-12-07 | Package v0 and v1 together for instant environment-variable rollback. | 4 | `artifacts/` |
| 2026-12-07 | Add optional API-key authentication for controlled demo. | 5 | `app/main.py`, `tests/test_system.py` |
| 2026-12-07 | Log no applicant features or identifiers to reduce exposure. | 5 | `app/main.py` |
| 2026-12-07 | Require human review and prohibit live credit use. | 6 | `app/core.py`, `docs/model-card.md` |
| 2026-12-07 | Use PSI 0.25 and injected shift to test alert behavior. | 6 | `scripts/drift.py` |
| 2026-12-07 | Use in-memory latency and error telemetry for visible demo signal. | 7 | `app/main.py` |
| 2026-12-07 | Define rollback and incident steps before deployment. | 8 | `docs/runbook.md` |
| 2026-12-09 | Apply the supplied Readiness Scorecard dimensions and its red-flag rule; the missing organizational owner blocks live use. | 1 | `docs/report-source.md`, `docs/final-report.pdf` |
| 2026-12-09 | Apply the supplied Environment Fit Scorecard's 3, 5, 5, 3 scores and cloud decision rule, conditional on real-data governance. | 2 | `docs/report-source.md`, `docs/final-report.pdf` |
