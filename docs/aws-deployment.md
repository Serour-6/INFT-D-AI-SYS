# AWS competition demo

**Retired on 2026-12-11 after the presentation.** The CloudFront distribution, Elastic Beanstalk application and environment, demo API secret, backup bucket, and deployment IAM roles were deleted. The URL and steps below document the former demo; they are no longer live. The latest database snapshot was saved locally outside this repository at `../deployment-backup/latest-demo.db.gz` before the backup bucket was deleted.

**Former page:** https://d2g624qptbpist.cloudfront.net/  
**Region:** `us-east-2`  
**Account:** `171178671343`  
**AWS CLI profile used:** `fraudguard-owner`

This is an educational prototype trained on synthetic data. Use only synthetic examples. It is not suitable for real lending decisions or personal information.

## Architecture

Browser HTTPS -> CloudFront (`E27QUX25FRTHLQ`) -> Elastic Beanstalk Docker environment (`loan-risk-demo`) -> FastAPI container. The application version is `demo-ff368f5`, running model `v1`. Beanstalk reads `API_KEY` from Secrets Manager secret `loan-risk-review/demo-api-key` through its EC2 instance role. The single EC2 instance is a `t3.small`. The origin security group allows port 80 only from the AWS managed CloudFront origin-facing prefix list (`pl-b6a144df`), so the Beanstalk CNAME is not directly reachable from a regular internet client.

CloudFront provides viewer HTTPS. The CloudFront-to-Beanstalk hop uses HTTP because this demo has no domain or origin TLS certificate. The page uses a shared demo API key and does not provide individual user accounts. Do not use this setup for real applicant data.

## Demo and verification

1. Open the live page. Its prefilled values are a synthetic sample.
2. Retrieve the key from Secrets Manager in the AWS console, or from PowerShell with the AWS CLI. This command copies it to the clipboard without displaying it:

   ```powershell
   aws secretsmanager get-secret-value --profile fraudguard-owner --region us-east-2 --secret-id loan-risk-review/demo-api-key --query SecretString --output text | Set-Clipboard
   ```

3. Paste the key into the page's **API key** field and select **Score application**. The example should show a `low` risk band, a probability near `0.0863`, `human_review_required: true`, and `model_version: v1`.
4. Open `/health` for `status: ok` and `/metrics` for the request count and latency. The metrics are in memory and reset when the container restarts.

Verified on 2026-12-09: Beanstalk environment `Ready/Green/Ok`; CloudFront `Deployed`; HTTPS `/health` returned model `v1`; unauthenticated `POST /score` returned HTTP 401; authenticated `POST /score` returned the synthetic low risk result; direct HTTP access to the Beanstalk CNAME timed out after the origin security group restriction.

## Operations and cost

GitHub Actions runs the Python tests and builds the Docker image for pull requests and pushes. A successful push to `main` packages the app and deploys it to the existing Beanstalk environment, then checks the live HTTPS health endpoint. The workflow is in `.github/workflows/ci-cd.yml`. AWS access uses GitHub OIDC and the `loan-risk-review-github-deploy` role; its trust and inline deployment policy are in `infra/`. OIDC trust is restricted to this repository's immutable GitHub IDs on `main`. The role also has AWS's `AdministratorAccess-AWSElasticBeanstalk` managed policy because Beanstalk's update calls manage its underlying CloudFormation and EC2 resources. That managed policy has wider AWS resource rights than the inline policy; treat write access to `main` as deployment access, and remove the role when the demo is retired. No long lived AWS credential is stored in GitHub.

For three days of continuous running at the current Ohio on-demand rates, estimate about **$1.96 before tax** for the instance, 8 GB gp3 volume, public IPv4 address, and one Secrets Manager secret. CloudFront and S3 usage should be negligible for a small demo, but traffic, API requests, and any CPU-credit overage can add charges. This is an estimate, not a bill or a spending cap. See the account's Billing dashboard for actual charges.

The environment uses a billable `t3.small` EC2 instance and its EBS volume. Secrets Manager and CloudFront can also incur charges. Shut down the demo after the competition. In the AWS console, disable then delete CloudFront distribution `E27QUX25FRTHLQ`; terminate the Elastic Beanstalk environment `loan-risk-demo` and delete its application `loan-risk-review`; delete Secrets Manager secret `loan-risk-review/demo-api-key`; remove IAM roles `loan-risk-review-eb-ec2-role` and `loan-risk-review-github-deploy` and instance profile `loan-risk-review-eb-instance-profile`; then delete the `loan-risk-review/` source bundles in the account's Elastic Beanstalk S3 bucket if no longer needed. Remove the GitHub OIDC provider only if no other role uses it. Confirm all resources are gone in the console. CloudFront distribution deletion requires a disabled, deployed distribution.

For a demo rollback, deploy a previously processed Elastic Beanstalk application version through **Elastic Beanstalk > loan-risk-review > loan-risk-demo > Upload and deploy**, then verify `/health` and `/score` again. The initial `demo-8d9d520` version is invalid and must not be selected; it had an unsupported `Dockerrun.aws.json` value. The working version is `demo-ff368f5`.

The repository's GCP deployment section and report describe a proposed course architecture. The live AWS demo is an additional implementation, not evidence that the proposed GCP services are running.
