# Hardened Container Supply Chain, Shift-Left Security & Canary Release Engine

An end-to-end shift-left DevSecOps delivery repository for a Python (FastAPI) API backed by PostgreSQL, featuring `<30MB` compressed distroless containers, cryptographic supply-chain attestations, automated progressive canary delivery with rollback, and AI-assisted security remediation.

## Architecture Overview

- **Application & Data:** Python 3.12 FastAPI service backed by PostgreSQL (containerized locally/CI; **Amazon Aurora Serverless v2** `min=0 ACU` with a pre-canary warm-up probe in AWS). Includes a canary build-flag fault-injection switch for deterministic rollback demos.
- **Hardened Container:** Multi-stage build assembling a `FROM scratch` distroless Python 3.12 runtime (`<30 MiB` compressed OCI transfer size, non-root UID `65532`, zero shell/package manager, read-only root filesystem, ephemeral `/tmp`).
- **Shift-Left Supply-Chain Gates:** Gitleaks secret scanning, Semgrep SAST (SARIF), Syft CycloneDX SBOM, Trivy CVE blocking (`CRITICAL`/`HIGH`), keyless Sigstore Cosign signing + verification, and GitHub Artifact Attestations (SLSA provenance).
- **Canary Release Engine:** AWS CodeDeploy for ECS (`CodeDeployDefault.ECSCanary10Percent5Minutes`) with ALB weighted target groups, CloudWatch Alarms, and a 5-minute GitHub Actions synthetic probe enforcing error-rate and p99 latency SLOs with automatic rollback.
- **AI-Assisted Security Workflow:** Continuous negative security integration tests (read-only root FS enforcement, non-root UID, unsigned digest rejection) paired with a read-only Gemini API CI workflow that proposes minimal remediation draft PRs from Trivy/Semgrep SARIF findings.

## Related Repositories & Platform Boundary

This repository is strictly an **Application / Delivery** repo decoupled from platform landing-zone administration:

- **[`StevenDunn/agent-harness`](https://github.com/StevenDunn/agent-harness)** (`v0.2.0`): Copier template providing `AGENTS.md`, fail-closed hooks, `scripts/verify.py`, and progressive-disclosure skills (`terraform-guardrails`, `python-fastapi-guardrails`, `container-supply-chain-guardrails`).
- **[`StevenDunn/platform-guardrails-aws`](https://github.com/StevenDunn/platform-guardrails-aws)** (`v1.1.0`): AWS Organizations landing zone (`dev`, `staging`, `prod` accounts), SCPs, CloudTrail, IAM Access Analyzer, consolidated budget, VPC/subnets, ECR/ECS foundations, guarded Terraform modules (including `guarded-aurora-postgres`, `guarded-alb`, `guarded-codedeploy-ecs`), and dedicated app-scoped GitHub OIDC IAM roles. All paid app-layer resources live behind explicit spin-up/teardown workflows to preserve the `$1.00/mo` resting AWS bill.

## Repository Structure

```text
.
├── AGENTS.md                        # Root engineering contract (symlinked to CLAUDE.md & GEMINI.md)
├── Dockerfile                       # Multi-stage FROM scratch distroless (~17.5 MiB, UID 65532, read-only FS)
├── .dockerignore                    # Excludes git, secrets, tests, docs, and infra from image context
├── .github/workflows/
│   ├── verify.yml                   # Fail-closed gate (pytest, Semgrep, Trivy config, Terraform, TFLint, Checkov)
│   ├── container-security.yml       # Distroless build, <30 MiB size gate & live negative security tests
│   ├── supply-chain.yml             # Gitleaks, Semgrep SARIF, Syft CycloneDX SBOM, Trivy CVE, Cosign & SLSA
│   ├── ai-sarif-remediation.yml     # Read-only Gemini SARIF analyzer proposing minimal draft PRs
│   ├── infra-demo-lifecycle.yml     # OIDC-authenticated ephemeral demo plan / spin-up / teardown workflow
│   └── canary-release.yml           # Cosign gate -> 10% CodeDeploy canary -> 5m probe -> rollback/100%
├── .tflint.hcl                      # TFLint config aligned with platform-guardrails-aws
├── app/                             # FastAPI + PostgreSQL API & build-gated canary fault switch
│   ├── _build_flags.py              # Build-time CANARY_FAULT_INJECTION_ENABLED flag (default False)
│   ├── config.py                    # Immutable env/flag + Secrets Manager DB_CREDENTIALS_JSON loader
│   ├── db.py                        # Parameterized pg8000 PostgreSQL & in-memory repositories
│   ├── main.py                      # /healthz, /readyz, /api/v1/artifacts, security headers
│   └── models.py                    # Strict Pydantic v2 models (immutable sha256 digests)
├── docs/adr/                        # Append-only Architecture Decision Records (ADR-0001..0003)
├── infra/
│   ├── envs/{dev,staging,prod}/     # Multi-environment app-layer stacks matching platform-guardrails-aws
│   └── modules/canary-app-stack/    # Reusable 5-module composition pinned to platform-guardrails-aws@v1.1.0
├── requirements.txt                 # Minimal pinned runtime deps (FastAPI, Uvicorn, pg8000)
├── requirements-dev.txt             # Pinned dev/test dependencies
├── scripts/
│   ├── verify.py                    # Single-command local & CI verification gate (agent-harness v0.2.0)
│   ├── check_image_size.py          # Fail-closed <30 MiB compressed OCI image size gate
│   ├── verify_image_signature.py    # Fail-closed immutable digest & Cosign keyless verifier
│   ├── remediate_sarif.py           # Read-only Gemini SARIF analyzer with guarded patch application
│   └── canary_probe.py              # Aurora /readyz warm-up & 5-minute synthetic error-rate/p99 probe
├── skills/                          # Progressive-disclosure domain skills (Terraform, Python/FastAPI, Container)
├── specs/
│   ├── capabilities/                # Living system baselines
│   └── changes/                     # Active delta plans (Plan Before Edit)
└── tests/                           # Automated pytest suite & negative security integration tests
```

## Development Progress

| Slice | Scope | Status |
| :--- | :--- | :--- |
| **Slice 1** | Repo foundation (`main` branch, ADRs 0002–0003, `.gitignore`, `.tflint.hcl`, `pyproject.toml`, contract tests) | Complete |
| **Slice 2** | FastAPI + PostgreSQL service (`/healthz`, `/readyz`, `/api/v1/artifacts`), canary fault-injection build flag, unit & negative security tests | Complete |
| **Slice 3** | `<30 MiB` compressed `FROM scratch` distroless Dockerfile (`17.51 MiB`), size gate, Cosign verifier & live negative security integration tests | Complete |
| **Sub-slice 3b** | Extended upstream `agent-harness` (`v0.2.0`) with Python/FastAPI, Docker, Trivy & Semgrep skills/gates and synced into repo | Complete |
| **Slice 4** | Shift-left CI pipeline (Gitleaks, Semgrep SARIF, Syft CycloneDX SBOM, Trivy `CRITICAL`/`HIGH`, keyless Cosign, SLSA) & verified Gemini SARIF remediation workflow | Complete |
| **Slice 5** | Extended `platform-guardrails-aws` (`v1.1.0` + `ADR-0015` app OIDC role) (**5a**) & built multi-env (`dev`/`staging`/`prod`) app-layer Terraform stacks (**5b**) | Complete |
| **Slice 6** | Progressive canary release workflow (`canary-release.yml`), Secrets Manager DB config, Aurora warm-up & 5-minute synthetic probe (`canary_probe.py`) | Complete |

## Live AWS Demo Wiring Checklist

When ready to run a live end-to-end canary demo in `dev`, `staging`, or `prod` (and tear down afterward to return to `$1.00/mo`):

1. **Enable the App-Scoped OIDC Role in `platform-guardrails-aws`:** In `platform-guardrails-aws`, set `enable_app_deploy_role = true` along with your own `app_github_org`, `app_github_org_id`, `app_github_repo`, and `app_github_repo_id` in gitignored `infra/envs/<env>/terraform.tfvars`, apply `infra/envs/<env>`, and copy the `app_deploy_oidc_role_arn` output.
2. **Configure GitHub Environment (`dev` / `staging` / `prod`) Variables:** Set `AWS_DEPLOY_ROLE_ARN`, `AWS_REGION`, `TFSTATE_BUCKET_NAME`, `ECR_REPOSITORY_URL`, `ECR_REPOSITORY_ARN`, `PLATFORM_VPC_ID`, `PLATFORM_VPC_CIDR_BLOCK`, `PLATFORM_PUBLIC_SUBNET_IDS`, `PLATFORM_PRIVATE_APP_SUBNET_IDS`, and `PLATFORM_DB_SUBNET_GROUP_NAME` from `platform-guardrails-aws` `infra/envs/<env>/outputs.tf`.
3. **Build, Sign & Attest Image:** Run **Supply Chain Security Pipeline** (`main`) to push an immutable digest to ECR, sign keyless via Cosign, and attach SLSA provenance.
4. **Spin Up Ephemeral Stack:** Run **Ephemeral Demo Infrastructure Lifecycle** (`environment=dev`, `action=spin-up`, `desired_count=1`) and save outputs (`APP_ALB_URL`, `ECS_TASK_FAMILY`, `CODEDEPLOY_APP_NAME`, `CODEDEPLOY_DEPLOYMENT_GROUP`) into the target GitHub Environment.
5. **Run Canary Release (Healthy & Fault-Rollback Demos):** Trigger **Canary Release & Automated Rollback Engine** with a signed healthy digest (promotes 10% -> 5m probe -> 100%) or a signed fault-demo build (`enable_canary_fault_injection=true`, `fault_error_rate=0.5`) to observe automated rollback.
6. **Teardown:** Run **Ephemeral Demo Infrastructure Lifecycle** (`environment=dev`, `action=teardown`) to destroy the ALB, Fargate tasks, and Aurora cluster and return resting spend to `$1.00/mo`.

## Local Verification

Run the fail-closed verification gate locally at any time:

```bash
python3 scripts/verify.py
```

## Architecture Decision Records

See [`docs/adr/INDEX.md`](docs/adr/INDEX.md) for all accepted decisions (`ADR-0001` through `ADR-0003`).