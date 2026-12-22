---
name: container-supply-chain-guardrails
description: Author, harden, scan, sign, and verify Dockerfiles, OCI container images, SBOMs, Trivy CVE/misconfiguration gates, Cosign signatures, and SLSA attestations. Use whenever creating or modifying Dockerfiles, .dockerignore, container build workflows, or supply-chain security scripts.
---

# Container & Supply-Chain Security Guardrails Workflow

## Non-Negotiable Constraints (Anti-Patterns)
- **Multi-stage distroless or `FROM scratch` runtime:** Never ship compilers, shells (`/bin/sh`), package managers (`apt`, `apk`, `pip`, `setuptools`), or test suites in the final runtime stage.
- **Non-root execution:** The final stage must set an explicit numeric non-root `USER` (e.g., `USER 65532:65532`) — never `root`, `0`, or omitted.
- **Read-only root filesystem compatibility:** Set `PYTHONDONTWRITEBYTECODE=1`, make application code directories read-only (`chmod -R a-w`), and design runtime workloads to run with `--read-only --tmpfs /tmp --cap-drop=ALL --security-opt=no-new-privileges:true`.
- **Strict `.dockerignore`:** Exclude `.git`, `.env*`, `tests/`, `infra/`, `docs/`, `specs/`, and local scan outputs (`*.sarif`, `sbom*.json`) from the Docker build context.
- **Immutable digests & keyless signing:** Never deploy mutable tags (`:latest`, `:main`). Pin deployments to `@sha256:<64-hex>` digests signed via keyless Sigstore Cosign OIDC and accompanied by SLSA build provenance attestations.
- **Fail-closed Trivy & size gates:** Block `CRITICAL` and `HIGH` CVEs (`trivy image --severity CRITICAL,HIGH --exit-code 1`) and enforce explicit compressed image size budgets (e.g., `<30 MiB`).

## Execution Workflow
1. **Plan First:** Record target Dockerfile/workflow files, runtime security invariants, and rollback steps in `specs/changes/<slug>.md`.
2. **Build & Verify Runtime Hardening:**
   - Test the built image under `--read-only --tmpfs /tmp --cap-drop=ALL --security-opt=no-new-privileges:true`.
   - Include negative security integration tests proving:
     - Writes to `/` or `/app` fail with `Read-only file system` / `Permission denied`.
     - Container runs as non-root UID (`65532`) and `/bin/sh` does not exist.
     - Mutable tags and unsigned digests are rejected fail-closed.
3. **Scan, SBOM, Sign & Attest:**
   - Secret scan with Gitleaks; SAST with Semgrep (SARIF).
   - Generate CycloneDX SBOM with Syft.
   - Scan Dockerfile/IaC (`trivy config`) and built image (`trivy image --severity CRITICAL,HIGH --exit-code 1`).
   - Sign immutable digest with keyless `cosign sign` and verify with `cosign verify --certificate-oidc-issuer https://token.actions.githubusercontent.com`.

## Remediating Trivy Findings
1. Upgrade the vulnerable dependency or base image digest first; remove unused packages (`pip`, `setuptools`, build headers) from the runtime stage.
2. Never pass `--exit-code 0` or blanket-ignore `CRITICAL`/`HIGH` vulnerabilities to force CI green.
3. If an upstream CVE has no fix yet (`--ignore-unfixed` is not acceptable for `CRITICAL` without explicit waiver), document the time-bounded `.trivyignore` entry and justification in `specs/changes/<slug>.md`.
