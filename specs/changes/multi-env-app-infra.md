# Delta Plan: Multi-Environment App-Layer Terraform (`dev`, `staging`, `prod`)

## Goal
Refactor the app-layer canary delivery stack into a reusable `infra/modules/canary-app-stack/` module (pinning all 5 `platform-guardrails-aws@v1.1.0` modules by immutable commit SHA `cbe52e398362b97154943f724921c379aac4ba33`), instantiate all three workload environments matching `platform-guardrails-aws` (`infra/envs/dev/`, `infra/envs/staging/`, `infra/envs/prod/`), and extend `.github/workflows/infra-demo-lifecycle.yml` to support `dev`, `staging`, and `prod`.

## Target Files
- `specs/changes/multi-env-app-infra.md` (this delta plan)
- `specs/capabilities/app-layer-terraform.md` (updated baseline)
- `infra/modules/canary-app-stack/{versions,variables,main,outputs}.tf`
- `infra/envs/{dev,staging,prod}/{versions,variables,main,outputs}.tf`
- `infra/envs/{dev,staging,prod}/{terraform.tfvars.example,backend.tfbackend.example}`
- `.github/workflows/infra-demo-lifecycle.yml`
- `tests/test_app_infra_contract.py`
- `README.md`

## Invariants
1. All 5 upstream `platform-guardrails-aws` modules remain pinned to immutable commit SHA `cbe52e398362b97154943f724921c379aac4ba33` (`v1.1.0`) satisfying Checkov `CKV_TF_1`.
2. `dev`, `staging`, and `prod` all default to `desired_count = 0` and Aurora Serverless v2 `min_capacity = 0` (`$0/mo` idle compute); `prod` enforces `deletion_protection = true`, `skip_final_snapshot = false`, and tighter canary SLO alarms (`alarm_5xx_threshold = 1`, `alarm_p99_latency_seconds = 0.5`).
3. Every environment uses its own isolated Terraform state key (`apps/hardened-container-supply-chain/<env>/terraform.tfstate`).
4. All CI gates (`terraform fmt`, `terraform init/validate` across all 3 envs, `tflint --recursive`, `checkov`, `Semgrep`, `Trivy`, `pytest`) pass cleanly.

## Rollback Steps
1. Close the draft PR or revert the commit on `main`.
