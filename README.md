# Hardened Container Supply Chain, Shift-Left Security & Canary Release Engine

An end-to-end shift-left DevSecOps delivery repository for a Python (FastAPI) API backed by PostgreSQL, featuring `<30MB` compressed distroless containers, cryptographic supply-chain attestations, automated progressive canary delivery with rollback, and AI-assisted security remediation.

## Architecture Overview

- **Application & Data:** Python 3.12 FastAPI service backed by PostgreSQL (containerized locally/CI; **Amazon Aurora Serverless v2** `min=0 ACU` with a pre-canary warm-up probe in AWS). Includes a canary build-flag fault-injection switch for deterministic rollback demos.
- **Hardened Container:** Multi-stage build targeting Chainguard Wolfi distroless Python (`cgr.dev/chainguard/python:latest`, `<30MB` compressed OCI transfer size, non-root UID `65532`, no shell, read-only root filesystem, ephemeral `/tmp`).
- **Shift-Left Supply-Chain Gates:** Gitleaks secret scanning, Semgrep SAST (SARIF), Syft CycloneDX SBOM, Trivy CVE blocking (`CRITICAL`/`HIGH`), keyless Sigstore Cosign signing + verification, and GitHub Artifact Attestations (SLSA provenance).
- **Canary Release Engine:** AWS CodeDeploy for ECS (`CodeDeployDefault.ECSCanary10Percent5Minutes`) with ALB weighted target groups, CloudWatch Alarms, and a 5-minute GitHub Actions synthetic probe enforcing error-rate and p99 latency SLOs with automatic rollback.
- **AI-Assisted Security Workflow:** Continuous negative security integration tests (read-only root FS enforcement, non-root UID, unsigned digest rejection) paired with a read-only Gemini API CI workflow that proposes minimal remediation draft PRs from Trivy/Semgrep SARIF findings.

## Related Repositories & Platform Boundary

This repository is strictly an **Application / Delivery** repo decoupled from platform landing-zone administration:

- **[`StevenDunn/agent-harness`](https://github.com/StevenDunn/agent-harness)** (`v0.1.2`): Copier template providing `AGENTS.md`, fail-closed hooks, `scripts/verify.py`, and spec/ADR discipline. Reusable Python/FastAPI, Docker, Trivy, and Semgrep guardrails are contributed upstream and synced via `copier update`.
- **[`StevenDunn/platform-guardrails-aws`](https://github.com/StevenDunn/platform-guardrails-aws)** (`v1.0.0`): AWS Organizations landing zone (`dev`, `staging`, `prod` accounts), SCPs, CloudTrail, IAM Access Analyzer, consolidated budget, VPC/subnets, ECR/ECS foundations, guarded Terraform modules, and dedicated app-scoped GitHub OIDC IAM roles. All paid app-layer resources live behind explicit spin-up/teardown workflows to preserve the `$1.00/mo` resting AWS bill.

## Repository Structure

```text
.
├── AGENTS.md                        # Root engineering contract (symlinked to CLAUDE.md & GEMINI.md)
├── Dockerfile                       # Multi-stage distroless (<30MB compressed, UID 65532, read-only FS)
├── .dockerignore                    # Excludes git, secrets, tests, docs, and infra from image context
├── .github/workflows/
│   ├── verify.yml                   # Fail-closed deterministic verification gate in CI
│   └── container-security.yml       # Distroless build, <30MB size gate & live negative security tests
├── .tflint.hcl                      # TFLint config aligned with platform-guardrails-aws
├── app/                             # FastAPI + PostgreSQL API & build-gated canary fault switch
│   ├── _build_flags.py              # Build-time CANARY_FAULT_INJECTION_ENABLED flag (default False)
│   ├── config.py                    # Immutable env/flag configuration with strict bounds
│   ├── db.py                        # Parameterized pg8000 PostgreSQL & in-memory repositories
│   ├── main.py                      # /healthz, /readyz, /api/v1/artifacts, security headers
│   └── models.py                    # Strict Pydantic v2 models (immutable sha256 digests)
├── docs/adr/                        # Append-only Architecture Decision Records (ADR-0001..0003)
├── requirements.txt                 # Minimal pinned runtime deps (FastAPI, Uvicorn, pg8000)
├── requirements-dev.txt             # Pinned dev/test dependencies
├── scripts/
│   ├── verify.py                    # Single-command local & CI verification gate
│   ├── check_image_size.py          # Fail-closed <30 MiB compressed OCI image size gate
│   └── verify_image_signature.py    # Fail-closed immutable digest & Cosign keyless verifier
├── skills/                          # Progressive-disclosure domain skills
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
| **Slice 3** | `<30MB` compressed distroless Dockerfile, size gate, Cosign verifier & live negative security integration tests | Complete |
| **Sub-slice 3b** | Extend upstream `agent-harness` with Python/FastAPI, Docker, Trivy & Semgrep skills/gates and sync via `copier update` | Next |
| **Slice 4** | Shift-left CI pipeline (Gitleaks, Semgrep, Syft, Trivy, Cosign, SLSA) & Gemini SARIF remediation workflow | Planned |
| **Slice 5** | Guarded AWS modules in `platform-guardrails-aws` (**5a**) & ephemeral app-layer Terraform stack (**5b**) | Planned |
| **Slice 6** | Progressive canary release workflow, Aurora warm-up & 5-minute synthetic probe engine | Planned |

## Local Verification

Run the fail-closed verification gate locally at any time:

```bash
python3 scripts/verify.py
```

## Architecture Decision Records

See [`docs/adr/INDEX.md`](docs/adr/INDEX.md) for all accepted decisions (`ADR-0001` through `ADR-0003`).