# Capability Baseline: Shift-Left Supply-Chain CI & Autonomous SARIF Remediation

## Summary
End-to-end shift-left DevSecOps pipeline in GitHub Actions enforcing secret scanning, SAST, CycloneDX SBOM generation, CVE blocking, keyless Cosign signing/verification, SLSA build provenance, and guarded AI-assisted SARIF remediation.

## Active Guarantees
- **Harness `v0.2.0` Sync:** `skills/python-fastapi-guardrails/SKILL.md`, `skills/container-supply-chain-guardrails/SKILL.md`, `scripts/verify.py`, and `.github/workflows/verify.yml` synced from `StevenDunn/agent-harness` `v0.2.0` (enforcing Dockerfile non-root checks, Semgrep SAST, and Trivy config scans in CI).
- **Shift-Left Pipeline (`.github/workflows/supply-chain.yml`):**
  - `secret-and-sast`: Gitleaks full-history secret scan (`--exit-code 1`) and Semgrep SAST (`p/python`, `p/owasp-top-ten`) emitting `semgrep.sarif` (`--error`).
  - `build-sbom-scan-sign`: Builds the `<30 MiB` `FROM scratch` distroless image, enforces `<30 MiB` via `scripts/check_image_size.py`, generates a Syft CycloneDX SBOM (`sbom.cdx.json`), generates `trivy.sarif`, blocks `CRITICAL`/`HIGH` CVEs (`--exit-code 1`), validates mutable-tag rejection via `scripts/verify_image_signature.py`, and—once AWS OIDC/ECR variables are configured—pushes an immutable `sha-<12>` tag to ECR, signs `<repo>@<digest>` keyless with Sigstore Cosign, verifies the signature, and attaches a GitHub SLSA Build Provenance attestation.
- **Autonomous Gemini SARIF Remediation (`scripts/remediate_sarif.py` + `.github/workflows/ai-sarif-remediation.yml`):**
  - Parses Trivy/Semgrep SARIF 2.1.0 artifacts, warns and skips cleanly (`exit 0`) if `GEMINI_API_KEY` is unset, calls Gemini API strictly read-only, enforces least-privilege path boundaries (rejecting traversal and edits to `.github/workflows/`, `scripts/verify.py`, `AGENTS.md`, and `docs/adr/`), verifies any patch with `python3 scripts/verify.py`, and opens a `--draft` PR.
