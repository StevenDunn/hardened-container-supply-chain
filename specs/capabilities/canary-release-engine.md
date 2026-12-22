# Capability Baseline: Canary Release & Automated Rollback Engine

## Summary
End-to-end progressive delivery engine combining cryptographic pre-deploy Cosign verification, AWS CodeDeploy 10% canary shifting (`ECSCanary10Percent5Minutes`), Aurora Serverless v2 warm-up probing, 5-minute synthetic error-rate/p99 SLO checks, and fail-closed automatic rollback.

## Active Guarantees
- **Pre-Deploy Signature Gate:** `.github/workflows/canary-release.yml` runs `scripts/verify_image_signature.py` BEFORE assuming AWS OIDC credentials or creating a deployment, blocking mutable tags and unsigned digests fail-closed.
- **Secrets Manager Integration:** `app/config.py` synthesizes a TLS (`sslmode=require`) PostgreSQL URL from ECS-injected `DB_HOST`, `DB_PORT`, `DB_NAME`, and `DB_CREDENTIALS_JSON` (AWS Secrets Manager) with URL-encoded credentials.
- **Aurora Warm-Up & 5-Minute Synthetic Probe (`scripts/canary_probe.py`):**
  - Polls `GET /readyz` up to 90s until Aurora Serverless v2 resumes from `0 ACU`.
  - Runs steady synthetic traffic against `/api/v1/artifacts` for 300s, computing 5xx error rate and nearest-rank p99 latency.
  - Triggers early abort on sustained 5xx bursts (`> 1%`) or p99 breach (`> 1000 ms`).
- **Dual Auto-Rollback Protection:** CodeDeploy CloudWatch Alarms (5xx + p99) AND workflow `aws deploy stop-deployment --auto-rollback-enabled` on probe failure automatically roll back before 100% promotion.
