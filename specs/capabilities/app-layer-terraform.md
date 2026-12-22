# Capability Baseline: App-Layer Terraform & Ephemeral Demo Lifecycle

## Summary
Decoupled app-layer Terraform stack (`infra/envs/dev/`) consuming tagged `StevenDunn/platform-guardrails-aws@v1.1.0` guarded modules and platform outputs, paired with an OIDC-authenticated `plan` / `spin-up` / `teardown` workflow preserving the `$1.00/mo` idle AWS bill.

## Active Guarantees
- **Zero Copy-Pasted IaC:** All 5 security/compute/data/delivery modules (`guarded-security-group`, `guarded-aurora-postgres`, `guarded-alb`, `guarded-ecs-fargate`, `guarded-codedeploy-ecs`) are referenced exclusively via `?ref=v1.1.0`.
- **Network Chaining:** `ALB SG (80/443)` -> `App SG (8000, SG-to-SG)` -> `DB SG (5432, SG-to-SG)`.
- **Aurora Serverless v2:** Scales to `0 ACU` after 300s idle, enforces `rds.force_ssl = 1` and AWS Secrets Manager managed master password injected via ECS `container_secrets`.
- **Canary Delivery Wiring:** ECS Fargate (`CODE_DEPLOY`, `USER 65532:65532`, `desired_count = 0` default) attached to `blue`/`green` ALB target groups (`/healthz`) and CodeDeploy `CodeDeployDefault.ECSCanary10Percent5Minutes` wired to 5xx and p99 latency CloudWatch Alarms.
- **Ephemeral Lifecycle Workflow (`.github/workflows/infra-demo-lifecycle.yml`):** OIDC-only auth, immutable `@sha256:` image digest validation, saved `tfplan` files (zero `-auto-approve`), and explicit `teardown` mode.
