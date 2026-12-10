# Operations demo: spikes, failures and disaster recovery

A live script for showing how the service behaves when things go wrong, and how we've prepared. It takes about 10 minutes. Everything uses synthetic data.

Open two windows before you start: the app signed in as the administrator, on **Operations** (menu, then Operations), and a terminal in this repository. Rehearse once the day before; the server-loss drill depends on AWS timing.

## What's in place

| Risk | Preparation | Where to see it |
| --- | --- | --- |
| Traffic spike or abusive client | Per-client rate limit (5 requests per second sustained, bursts of 20) on every scoring endpoint. Signed-in officers are limited by session, API clients by IP, so a flood from one source doesn't lock out officers. | Operations: "Turned away", ochre bars |
| Running out of capacity | SLOs of p95 under 500 ms and server errors under 1%. While either is breached, batch scoring pauses (HTTP 503 with Retry-After) so single assessments stay fast, and every page shows a banner. | Banner, Operations, Batch page |
| Server or container loss | The database is backed up to S3 every 5 minutes (gzip snapshots, last 48 kept) and on demand. A heartbeat is written every 30 seconds. A new server with no database restores the latest backup before it starts serving, and logs the restore time and the downtime since the last heartbeat. | Operations: "Backups and recovery", audit trail |
| Bad release | CI runs 19 tests and builds the frontend and image before anything deploys. The deploy job only succeeds when the live `/health` passes. `/health` now checks that the model scores a known sample and that the database answers; a broken model returns 503. | GitHub Actions, `/health` |
| Bad model | v0 and v1 ship in the same image. Rolling back is `MODEL_VERSION=v0` and a restart. | The "Model" tag in the header |
| Data drift | PSI on every input over the last 500 applications, alert above 0.25. The runbook says investigate, never retrain automatically. | Monitoring, banner |
| Dependency failure | If records can't be reached, scoring keeps working and says nothing was saved; reads return a clear 503; `/health` reports "degraded". | Drill: Database outage |
| Compromised account | Deactivating a user ends their sessions at once; every sign-in, score, decision, export and admin action is in the audit trail. | Team and audit |

## Run of show

**1. Baseline (1 min).** Show Operations: healthy, latency well under 500 ms, last backup a few minutes ago. Point at the commit and model tags: this is exactly what's deployed.

**2. One client floods the API (1.5 min).** In the terminal:

```bash
python -m scripts.load_test --url https://d2g624qptbpist.cloudfront.net --key <demo API key> --seconds 45 --concurrency 30
```

The script prints a line every 5 seconds. Most requests come back 429. On Operations, "Turned away" climbs and the bars turn ochre, but p95 for served requests stays low. Meanwhile, score an application in the app: it still works, because your session has its own limit. Message: *one noisy client can't take the service down for everyone.*

**3. Real capacity trouble (2 min).** On Operations, start the **Slow model** drill, then send light traffic that stays under the rate limit:

```bash
python -m scripts.load_test --url https://d2g624qptbpist.cloudfront.net --key <demo API key> --seconds 60 --concurrency 3
```

Within about 30 seconds the latency line crosses the target, the SLO turns red, a banner appears on every page, and uploading `demo-data/normal-batch.csv` on the Batch page is refused with "Batch scoring is paused". Single assessments still work, just slower. Stop the drill; the banner clears within 30 seconds. Message: *we shed bulk work first and say so, instead of failing everything.* Then explain the next step we'd take at real scale: a load-balanced Beanstalk environment with auto-scaling and a shared database (RDS), which we haven't turned on because a classroom demo doesn't justify the cost.

**4. The server dies (3 min, start it early).** On Operations select **Back up now** so the latest work is safe, and note the record count. In the AWS console, open EC2, find the instance for `loan-risk-demo` and **terminate** it. The site goes down. While Elastic Beanstalk launches a replacement (usually 3 to 5 minutes), walk through the recovery design: backups every 5 minutes means at most 5 minutes of work lost (our RPO); restore happens automatically at startup. When the site is back, sign in again and open Operations: the green panel shows how many applications were restored, how long the restore took and how long the service was down (our measured RTO; it counts from the last heartbeat, so it can overstate the outage by up to 30 seconds). The same records are back in Applications, and the audit trail has a "disaster recovery" entry.

Fallback if AWS is slow: show the screen recording from rehearsal, or use **Restore this backup** on Operations to show the restore itself.

**5. Dependency failure (1 min).** Start the **Database outage** drill. Score an application: it returns an estimate marked "Scored, not saved". Applications shows a clear message instead of a crash. `/health` shows `"status": "degraded"`. Stop the drill.

**6. Drift (1 min).** Upload `demo-data/shifted-debt-to-income.csv` on Batch scoring. Within a minute a drift banner names Debt-to-income, and Monitoring shows its PSI far past 0.25. Per the runbook: we investigate the data source; we don't retrain automatically.

**7. Bad release and rollback (1 min).** Show a pull request whose CI run failed, so it never deployed. Then explain the model rollback (`MODEL_VERSION=v0`) and the Beanstalk "deploy previous version" path in `docs/aws-deployment.md`.

**8. Compromised account (30 s).** In a private window sign in as the officer. As admin, deactivate the officer in Team and audit. The officer's next click sends them to sign-in.

## One-time AWS setup the S3 backups need

Without it, backups go to a folder on the server and won't survive step 4 (Operations warns about this). Someone with access to the AWS account must:

1. Create a private S3 bucket in `us-east-2`, for example `loan-risk-review-backups-171178671343`, with public access blocked.
2. Give the Beanstalk instance role `loan-risk-review-eb-ec2-role` `s3:PutObject`, `s3:GetObject`, `s3:ListBucket` and `s3:DeleteObject` on that bucket.
3. Set the environment property `BACKUP_S3_BUCKET` to the bucket name on `loan-risk-demo`.

Delete the bucket when the demo is retired.

## Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `BACKUP_S3_BUCKET` | unset | Where backups go. Unset means a local folder (`BACKUP_DIR`, default `data/backups`). |
| `BACKUP_INTERVAL_MIN` | `5` | Scheduled backup interval; this is the RPO. |
| `BACKUPS_ENABLED` | `1` | Set `0` to stop scheduled backups and the heartbeat. |
| `DRILLS_ENABLED` | same as `DEMO_MODE` | Set `0` to remove the drills outside a demo. |
| `RATE_LIMIT_PER_S`, `RATE_LIMIT_BURST` | `5`, `20` | Per-client limit on scoring endpoints. |
| `TRUSTED_PROXY_HOPS` | `2` | Proxies we run in front of the app (CloudFront and nginx), used to find the real client IP. |
