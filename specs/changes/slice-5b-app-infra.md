# Sub-slice 5b: App-Layer Terraform Stack & Ephemeral Demo Lifecycle Workflows

## Goal
Build the decoupled app-layer Terraform stack under `infra/envs/dev/` consuming tagged `StevenDunn/platform-guardrails-aws@v1.1.0` modules (`guarded-security-group`, `guarded-aurora-postgres`, `guarded-alb`, `guarded-ecs-fargate`, `guarded-codedeploy-ecs`) and platform foundation outputs, paired with an explicit OIDC-authenticated spin-up/teardown workflow so resting AWS spend remains `$1.00/mo`.

## Target Files
- `specs/changes/slice-5b-app-infra.md` (this delta plan)
- `specs/capabilities/app-layer-terraform.md` (living capability baseline)
- `infra/envs/dev/versions.tf`
- `infra/envs/dev/variables.tf`
- `infra/envs/dev/main.tf`
- `infra/envs/dev/outputs.tf`
- `infra/envs/dev/terraform.tfvars.example`
- `infra/envs/dev/backend.tfbackend.example`
- `.github/workflows/infra-demo-lifecycle.yml`
- `tests/test_app_infra_contract.py`
- `README.md` (update Sub-slice 5a/5b progress and infra usage)

## Invariants
1. Every Terraform module source pins immutable release tag `?ref=v1.1.0` on `StevenDunn/platform-guardrails-aws.git` (zero copy-pasted modules).
2. Provider configuration applies standard `default_tags` (`Project`, `Environment`, `ManagedBy = "terraform"`, `Owner`) and zero hardcoded AWS credentials or account IDs.
3. ECS Fargate service defaults to `desired_count = 0`, `deployment_controller_type = "CODE_DEPLOY"`, `container_user = "65532:65532"`, and `container_port = 8000`.
4. Aurora Serverless v2 PostgreSQL defaults to `min_capacity = 0`, `max_capacity = 1`, `seconds_until_auto_pause = 300`, and AWS Secrets Manager managed master password.
5. Security groups enforce strict SG-to-SG chaining (`ALB -> App:8000 -> Aurora:5432`) with zero public ingress on management/data ports.
6. `.github/workflows/infra-demo-lifecycle.yml` authenticates exclusively via GitHub Actions OIDC (`id-token: write`), uses saved plan files (`terraform plan -out=tfplan`), and never runs `-auto-approve`.
7. `python3 scripts/verify.py` (including `terraform fmt`, `terraform validate`, `tflint --recursive`, `checkov`, `Semgrep`, `Trivy`, and `pytest` in CI) passes cleanly.

## Rollback Steps
1. Close the draft PR or revert the Sub-slice 5b commit on `main`.
2. Remove `infra/`, `.github/workflows/infra-demo-lifecycle.yml`, `tests/test_app_infra_contract.py`, `specs/changes/slice-5b-app-infra.md`, and `specs/capabilities/app-layer-terraform.md`, and restore `README.md`.
