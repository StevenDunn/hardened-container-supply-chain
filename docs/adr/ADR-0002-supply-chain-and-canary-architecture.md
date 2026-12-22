# ADR-0002: Hardened Container Supply Chain, Canary Engine & AI Remediation Architecture

- **Status:** Accepted
- **Date:** 2026-12-22
- **Deciders:** Steven Dunn

## Context
This repository implements an end-to-end shift-left DevSecOps delivery pipeline for a Python (FastAPI) API backed by PostgreSQL. We need deterministic architectural decisions covering container hardening, supply-chain security gates, progressive canary delivery with automated rollback, and AI-assisted security testing and remediation.

## Decision
1. **Application & Database:**
   - Build a Python 3.12 FastAPI service backed by PostgreSQL, exposing `/healthz`, `/readyz`, and CRUD endpoints plus a gated fault-injection switch controlled by a canary build flag so rollback behavior can be demonstrated deterministically.
   - Use **Amazon Aurora Serverless v2 (`min_capacity = 0`, `max_capacity = 1` ACU)** for AWS deployments inside isolated private data subnets, preceded by a warm-up health probe prior to canary evaluation to avoid auto-pause cold-start latency spikes. Local development and CI tests use a containerized PostgreSQL instance.
2. **Hardened Container Image (`<30MB` Compressed):**
   - Use a multi-stage Docker build targeting a digest-pinned `gcr.io/distroless/python3-debian12:nonroot` runtime image running as non-root UID (`65532`) with `readonlyRootFilesystem = true` and an ephemeral `/tmp` mount.
   - Enforce a `<30MB` **compressed OCI/ECR transfer size** budget via automated tests/CI gates.
3. **Fail-Closed Shift-Left Supply-Chain Gates:**
   - Enforce Gitleaks secret scanning, Semgrep SAST (SARIF), Syft CycloneDX SBOM generation, Trivy CVE scanning (blocking `CRITICAL`/`HIGH` vulnerabilities), keyless Sigstore Cosign signing + signature verification, and GitHub Artifact Attestations (SLSA build provenance) before any image promotion or deploy.
4. **Progressive Canary Release & Automated Rollback:**
   - Use **AWS CodeDeploy for ECS (`CodeDeployDefault.ECSCanary10Percent5Minutes`)** with ALB weighted target groups and CloudWatch Alarms on 5xx error rate and p99 latency.
   - Run a 5-minute Python synthetic probe from GitHub Actions against the live 10% weighted endpoint (after Aurora warm-up) to drive traffic, evaluate error rate and p99 latency, and trigger `aws deploy stop-deployment --auto-rollback-enabled` on threshold breach alongside native CloudWatch Alarm rollback.
5. **Hybrid AI-Assisted Security Workflow:**
   - Generate negative security integration tests continuously across development slices (proving read-only root FS enforcement, non-root execution, and unsigned digest rejection).
   - Provide an autonomous GitHub Actions workflow that feeds Trivy/Semgrep SARIF findings into a strictly read-only **Gemini API** call to propose minimal fixes, followed by a deterministic workflow step that applies the patch, runs `python3 scripts/verify.py`, and opens a `--draft` PR (gracefully skipping with a warning when `GEMINI_API_KEY` is not configured).

## Consequences
- **Positive:** End-to-end verifiable supply-chain integrity from commit to live 10% canary; native AWS rollback paired with transparent CI probe logs; zero-compute-when-idle managed Postgres; safe, privilege-separated AI remediation.
- **Negative:** Aurora Serverless v2 auto-pause requires an explicit warm-up step before canary checks; maintaining `<30MB` compressed image size requires strict dependency discipline (no heavy build toolchains or unnecessary wheels in the runtime stage).
- **Alternatives Rejected:**
  - *AWS Lambda `AfterAllowTestTraffic` hook for the 5-minute check:* Tests the test listener prior to the 10% production split and adds Lambda/IAM/VPC-ENI surface area.
  - *Always-on RDS PostgreSQL:* Incurs ongoing idle storage/compute charges and violates the $1.00/mo resting bill target.
  - *Interactive-only remediation without a CI workflow:* Leaves the automated SARIF-to-PR pipeline goal unimplemented for future CVE discoveries.
