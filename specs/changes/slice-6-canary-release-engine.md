# Slice 6: Canary Release Engine, Aurora Warm-Up & 5-Minute Synthetic Probe

## Goal
Implement the end-to-end progressive canary release workflow (10% traffic shift -> Aurora Serverless v2 warm-up probe -> 5-minute automated synthetic error-rate and p99 latency checks -> automatic rollback on breach or promotion to 100%) and add AWS Secrets Manager `DB_CREDENTIALS_JSON` support in `app/config.py`.

## Target Files
- `specs/changes/slice-6-canary-release-engine.md` (this delta plan)
- `specs/capabilities/canary-release-engine.md` (living capability baseline)
- `app/config.py` (construct TLS `DATABASE_URL` from `DB_HOST`/`DB_PORT`/`DB_NAME`/`DB_CREDENTIALS_JSON` when `DATABASE_URL` is unset)
- `scripts/canary_probe.py` (Aurora `/readyz` warm-up + 5-minute synthetic error-rate & p99 latency probe)
- `.github/workflows/canary-release.yml` (Cosign signature gate -> OIDC ECS task registration -> CodeDeploy 10% canary -> synthetic probe -> auto-rollback or 100% promotion)
- `tests/test_canary_release_engine.py`
- `README.md` (mark Slice 6 Complete and add live AWS wiring checklist)

## Invariants
1. `.github/workflows/canary-release.yml` enforces `scripts/verify_image_signature.py` BEFORE authenticating to AWS or creating a deployment (unsigned or mutable-tag images are rejected fail-closed).
2. `scripts/canary_probe.py` warms up Aurora Serverless v2 via `GET /readyz` before starting the 5-minute canary SLO timer, and fails closed (`exit 1`) if error rate exceeds `--max-error-rate` or p99 latency exceeds `--max-p99-ms`.
3. On probe failure, the workflow invokes `aws deploy stop-deployment --auto-rollback-enabled` in addition to CodeDeploy's native CloudWatch Alarm auto-rollback.
4. `app/config.py` URL-encodes Secrets Manager credentials, enforces `sslmode=require`, and never logs credentials.
5. `python3 scripts/verify.py` (and all GitHub Actions workflows) pass cleanly.

## Rollback Steps
1. Close the draft PR or revert the Slice 6 commit on `main`.
2. Remove `scripts/canary_probe.py`, `.github/workflows/canary-release.yml`, `tests/test_canary_release_engine.py`, `specs/changes/slice-6-canary-release-engine.md`, and `specs/capabilities/canary-release-engine.md`, and restore `app/config.py` and `README.md`.
