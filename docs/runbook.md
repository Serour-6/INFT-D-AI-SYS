# Prototype Operations Runbook

Owner: project team until an operational owner accepts the service. Scope: local demo only.

1. Check `GET /health` for `status=ok` and model version; check `GET /metrics` for request count, p95 latency, and error rate.
2. If scores fail, inspect container stdout for application errors. Never paste actual applicant fields into tickets. A 422 means schema validation failed; 401 means missing or invalid API key.
3. If p95 exceeds 500 ms or error rate exceeds 1% over 100 requests, stop the demo, inspect recent changes, and roll back.
4. Roll back by rerunning the image with `MODEL_VERSION=v0`; verify `/health` reports v0 and send a known synthetic request. Retain v1 artifacts for investigation.
5. If PSI exceeds 0.25, pause any retraining decision and inspect input schema, upstream distribution, and data quality. Retrain only after approved data review and holdout evaluation. Do not auto-promote.
6. Record the incident time, trigger, impact, version, action, and resolution in the team issue tracker. Escalate any real-data exposure immediately to the data owner; this prototype is not authorized for such data.

On 2026-12-09, local rollback was verified with a running v0 server: `/health` returned `model_version=v0` and `/score` returned a synthetic result. The automated test also confirms that v0 and v1 produce different scores. GCP revision rollback remains a deployment task.
