# Loan Default Risk Review Prototype

An educational, synthetic-data loan default scoring demo. It returns a probability, risk band, three local linear feature contributions, and a model version. A human must make every lending decision. **Do not use for real credit decisions or enter personal data.**

## Architecture

```text
Officer screen -> FastAPI validation + optional API key -> versioned logistic model
                 |                                  |
                 +-> /metrics (in-memory)           +-> structured, de-identified stdout event
Synthetic generator -> schema check -> train/test -> model-v0 / model-v1 -> PSI drift check
```

The six layers are interface, API, feature validation, model, telemetry, and platform. The local container stands in for Cloud Run. Cloud Logging, BigQuery, Cloud Storage, Secret Manager, and Scheduler are proposed GCP integrations, not implemented services.

## Officer app

The web app at `/` is a full review workflow for credit officers. It's a React app in `frontend/`, built into `app/static/` and served by FastAPI. No separate web server is needed.

- **Sign-in** with email and password. Sessions are server-side, in an HttpOnly cookie, and expire after 12 hours. Five failed attempts lock an email for five minutes.
- **Overview**: the review queue (highest risk first), risk mix, 14-day volume and shortcuts.
- **New assessment**: validated form, score with the three strongest drivers, then the officer records approve, decline or refer with written reasoning.
- **Applications**: search, filter, sort, page through and export to CSV. Each record shows its score, inputs and full decision history.
- **Batch scoring**: upload a CSV of up to 500 rows. Valid rows are scored into the queue; invalid rows are reported by line and field.
- **Monitoring**: service health, in-memory request metrics, PSI drift of recent applications against the training reference, and the score distribution.
- **Model**: holdout metrics for v1 and v0, standardized feature weights, band thresholds and the model card.
- **Operations** (administrators): live latency and traffic against the SLOs, incident drills, backups and restore, and an incident timeline. See [the operations demo](docs/operations-demo.md) for spikes, failures and disaster recovery.
- **Team and audit** (administrators): add, deactivate and reset officers, and read the audit trail of every sign-in, score, decision and export.

Officers can't overturn a final approve or decline; administrators can, and the earlier decision stays in the history. The model never decides.

Data is stored in SQLite at `data/loan_review.db` (override with `DATABASE_PATH`). In a container it resets on each deploy unless you mount a volume.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DEMO_MODE` | `1` | Creates the demo accounts below and shows them on the sign-in page. Set `0` outside a demo. |
| `SEED_DEMO_DATA` | `1` | In demo mode, fills an empty database with 120 synthetic applications (batch `DEMO-SEED`). |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | unset | Creates the first administrator instead of the demo accounts. |
| `COOKIE_SECURE` | `0` | Set `1` when served over HTTPS so the session cookie is HTTPS-only. |
| `API_KEY` | unset | Still protects the stateless `/score` endpoint for API clients and load tests. |
| `BACKUP_S3_BUCKET` | unset | S3 bucket for database backups. Without it, backups stay on the server and won't survive losing it. Backup, drill and rate-limit settings are in [docs/operations-demo.md](docs/operations-demo.md). |

Demo accounts (synthetic data only): `admin@demo.local` / `demo-admin-2026` and `officer@demo.local` / `demo-officer-2026`.

To change the interface: `cd frontend && npm ci && npm run dev` serves it at http://localhost:5173 with API calls proxied to the backend on port 8080. Run `npm run build` and commit `app/static/` so Python-only checkouts and the Beanstalk bundle get the new build.

## Live AWS demo

The same Docker application is deployed on AWS for the competition demo: **https://d2g624qptbpist.cloudfront.net/**. Open the page, sign in with a demo account, then use **New assessment** to score the synthetic sample. The `/score` API key is stored in AWS Secrets Manager; see [AWS deployment and demo guide](docs/aws-deployment.md) for retrieval, verification, and cleanup. Do not enter personal or real applicant data. This deployment uses a continuously billable EC2 instance.

## Run in three commands

```bash
docker build -t loan-risk:v1 .
docker run --rm -p 8080:8080 -e MODEL_VERSION=v1 -e API_KEY=demo-only loan-risk:v1
# open http://localhost:8080 and sign in with a demo account
```

For local Python: `python -m scripts.train`, then `python -m uvicorn app.main:app --port 8080`.

## Tests and operations

`python -m pytest -q` runs API, authentication, validation, drift and officer-workflow tests (sign-in, decisions, batch, admin). `python -m scripts.drift --inject-shift` fires the PSI alert. `python -m scripts.subgroup_check` evaluates a non-protected loan-term subgroup. `python -m scripts.load_test --concurrency 5` runs a local load test; add `--seconds 60` for a sustained spike. `python -m scripts.make_demo_data` regenerates the demo CSVs in `demo-data/`. `python -m scripts.check_data tests/fixtures/bad-loans.csv` rejects the sample with exit code 1; `tests/fixtures/good-loans.csv` passes. The expected CSV columns are listed in `app/core.py`.

Rollback: stop the container and run the same image with `-e MODEL_VERSION=v0`; `/health` confirms the active version. This is a local rollback drill, not a GCP revision rollback.

The report, decision log, model card, and runbook are in `docs/`. Training metrics are in `artifacts/training_metrics.json`. Source data is generated deterministically and contains no real applicants.

## Presentation rehearsal

Use the nine-slide deck in `docs/presentation-slides.pdf` and the timed speaking notes in `docs/presentation-notes.md`. The demo sequence is: score the prefilled synthetic example, open `/metrics`, run `python -m pytest -q`, show `python -m scripts.drift --inject-shift`, and verify the v0 rollback through `/health`. Keep the local Python environment aligned with `requirements.txt`; a different scikit-learn version can issue model-loading compatibility warnings. The packaged artifacts were created with scikit-learn 1.5.2.

The 2026-12-09 rehearsal passed 5/5 tests, fired the injected PSI alert at 6.9878, and served v0 successfully on `/health` and `/score`. A fresh local 100-request, five-client run had p95 32.31 ms and no errors; the report retains its earlier three-run comparison. Docker Desktop was unavailable, so the image build and container run still need a team rehearsal.

## GitHub Desktop handoff

The `competition-repo/` folder is the self-contained submission copy. Its `main` branch was published on 2026-12-09 to the private GitHub repository `Serour-6/INFT-D-AI-SYS`. In GitHub Desktop, use **File > Add local repository** and choose that folder to continue working. The initial commit records AI-generated work under an OpenAI Codex identity; it is not a student contribution. Every member still needs an authentic code commit, a written report contribution, and an individual peer evaluation before submission. Do not rewrite or squash the resulting history.

## GCP deployment handoff

In Cloud Shell, from this directory, substitute your project ID and create a Secret Manager secret named `loan-risk-api-key` with a random demo key. Grant the Cloud Run runtime service account access to that secret, then run:

```bash
PROJECT_ID=your-project-id
gcloud config set project "$PROJECT_ID"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com
gcloud artifacts repositories create loan-risk --repository-format=docker --location=northamerica-northeast2
gcloud builds submit --tag "northamerica-northeast2-docker.pkg.dev/$PROJECT_ID/loan-risk/score:v1"
gcloud run deploy loan-risk --image "northamerica-northeast2-docker.pkg.dev/$PROJECT_ID/loan-risk/score:v1" --region northamerica-northeast2 --set-env-vars MODEL_VERSION=v1 --set-secrets API_KEY=loan-risk-api-key:latest --min-instances=0 --no-allow-unauthenticated
```

The deployment commands are a handoff and have not been run here. For a controlled class demo, use an authenticated proxy or other authorized access path. The browser screen's shared key field is unsuitable for real operations. Do not deploy this educational model for actual lending. A production officer screen needs identity-aware access and server-side token handling. See the [Cloud Run deployment guide](https://docs.cloud.google.com/run/docs/deploying) and [secret configuration guide](https://docs.cloud.google.com/run/docs/configuring/services/secrets) for current flags and permissions.

## AI use log

OpenAI Codex generated the initial implementation, tests, documentation, and presentation draft on 2026-12-07 from the team's proposal and project brief. On 2026-12-09 it revised the report layout and evidence tables, rebuilt the slides, and rehearsed the local API, tests, drift check, subgroup check, load test, and rollback. The team must review all artifacts, verify the evidence, add their own contribution and presentation notes, and accurately disclose this use according to course policy. No student commits, GCP deployment, external data evaluation, or instructor approval are claimed.

On 2026-12-09, Codex also deployed the Docker app to AWS Elastic Beanstalk behind CloudFront, stored the demo key in Secrets Manager, restricted direct origin access, verified health and scoring over HTTPS, and wrote the AWS demo guide. This AWS deployment does not change the report's GCP proposal or imply that the proposed GCP services were built.
