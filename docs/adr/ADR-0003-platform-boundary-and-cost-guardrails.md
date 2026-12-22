# ADR-0003: Platform Boundary, Cross-Repo Evolution & $1.00/mo Idle Cost Guardrails

- **Status:** Accepted
- **Date:** 2026-12-22
- **Deciders:** Steven Dunn

## Context
This repository is an Application / Delivery repository seeded from `StevenDunn/agent-harness` (`v0.1.2`) and deployed into AWS Organizations workload accounts (`dev`, `staging`, `prod`) managed by `StevenDunn/platform-guardrails-aws` (`v1.0.0`). We need clean ownership boundaries across all three repositories while keeping the resting AWS bill at $1.00/mo.

## Decision
1. **Strict Platform vs. Application Boundary:**
   - `platform-guardrails-aws` remains the single source of truth for AWS Organizations landing-zone guardrails (SCPs, CloudTrail, IAM Access Analyzer, consolidated budgets, drift detection), VPC/subnets, shared ECR/ECS foundations, reusable guarded Terraform modules, and GitHub OIDC IAM roles.
   - `hardened-container-supply-chain` owns the FastAPI application, Dockerfile, supply-chain security pipelines, synthetic canary probe, and a thin app-layer Terraform stack (`infra/`) consuming platform outputs and Git-tagged guarded modules (`?ref=vX.Y.Z`).
2. **Dedicated App-Scoped OIDC Role:**
   - CI/CD in this repository authenticates to AWS exclusively via a dedicated `github-oidc-role` instance provisioned in `platform-guardrails-aws` pinned to this repository's immutable `github_repo_id` and `main` branch / environment `sub` claims, with zero IAM/KMS/VPC/Organizations permissions.
3. **Upstream-First Guardrails & Harness Evolution:**
   - Reusable Python/FastAPI, Docker, Trivy, and Semgrep agent skills/gates are contributed upstream to `StevenDunn/agent-harness` and synced back via `copier update`.
   - Any AWS service required by this application that is not yet covered by `platform-guardrails-aws` (Aurora Serverless v2 PostgreSQL, ALB with weighted target groups, CodeDeploy for ECS) is implemented as a guarded module in `platform-guardrails-aws`, released via a SemVer tag, and consumed here by tag.
4. **$1.00/mo Resting Bill Discipline:**
   - All paid app-layer infrastructure (ALB, running Fargate tasks, Aurora Serverless v2 cluster) lives behind explicit spin-up and teardown workflows (and `desired_count = 0` defaults) so active testing costs pennies and idle resting cost returns to $1.00/mo.
5. **Default Branch Standardization:**
   - Standardize the repository default branch on `main` to align with `.github/workflows/verify.yml` and OIDC `sub` claim policies.

## Consequences
- **Positive:** Zero copy-pasted IaC modules; least-privilege CI blast radius; upstream improvements benefit all future repositories; predictable near-zero idle AWS spend.
- **Negative:** Requires coordinated cross-repo PRs and SemVer tagging when introducing new guarded AWS modules or harness capabilities.
- **Alternatives Rejected:**
  - *Forking `platform-guardrails-aws` or embedding app code into it:* Violates platform/application separation and couples app deploys to landing-zone IAM privileges.
  - *Copy-pasting Terraform modules locally:* Causes security drift and duplicates Checkov/TFLint maintenance.
