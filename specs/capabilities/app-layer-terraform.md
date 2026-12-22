# Capability Baseline: Multi-Environment App-Layer Terraform & Ephemeral Demo Lifecycle

## Summary
Decoupled multi-environment app-layer Terraform stacks (`infra/envs/{dev,staging,prod}/`) backed by a reusable `infra/modules/canary-app-stack/` module consuming `StevenDunn/platform-guardrails-aws@v1.1.0` (`cbe52e398362b97154943f724921c379aac4ba33`), paired with an OIDC-authenticated `plan` / `spin-up` / `teardown` workflow preserving the `$1.00/mo` idle AWS bill.

## Active Guarantees
- **All Workload Environments Covered:** `dev` (`10.10.0.0/16`), `staging` (`10.20.0.0/16`), and `prod` (`10.30.0.0/16`), each with isolated S3 remote state keys (`apps/hardened-container-supply-chain/<env>/terraform.tfstate`).
- **Environment-Appropriate Defaults:** `dev`/`staging` enable easy teardown (`deletion_protection = false`, `skip_final_snapshot = true`); `prod` enforces `deletion_protection = true`, `skip_final_snapshot = false`, and stricter canary alarms (`alarm_5xx_threshold = 1`, `alarm_p99_latency_seconds = 0.5`). All three default to `desired_count = 0` and Aurora Serverless v2 `min_capacity = 0`.
- **Immutable Module Pinning (`CKV_TF_1`):** All 5 `platform-guardrails-aws` modules are pinned to immutable commit SHA `cbe52e398362b97154943f724921c379aac4ba33` (`v1.1.0`).
- **Ephemeral Lifecycle Workflow (`.github/workflows/infra-demo-lifecycle.yml`):** Supports `dev`, `staging`, and `prod` with OIDC-only auth, immutable `@sha256:` image digest validation, saved `tfplan` files (zero `-auto-approve`), and explicit `teardown` mode.
