# Slice 4: Shift-Left Supply-Chain CI Pipeline & Autonomous Gemini SARIF Remediation

## Goal
Sync `agent-harness` `v0.2.0` (Python/FastAPI, Docker, Trivy, and Semgrep guardrails/gates), construct the end-to-end shift-left DevSecOps release pipeline in GitHub Actions (Gitleaks, Semgrep SARIF, Syft CycloneDX SBOM, Trivy `CRITICAL`/`HIGH` blocking, keyless Cosign signing + verification, SLSA build provenance), and implement the autonomous read-only Gemini SARIF-to-draft-PR remediation workflow.

## Target Files
- `specs/changes/slice-4-shift-left-ci.md` (this delta plan)
- `specs/capabilities/shift-left-supply-chain.md` (living capability baseline)
- `.copier-answers.yml`, `skills/python-fastapi-guardrails/SKILL.md`, `skills/container-supply-chain-guardrails/SKILL.md`, `scripts/verify.py`, `.github/workflows/verify.yml` (`agent-harness` `v0.2.0` sync)
- `.github/workflows/supply-chain.yml`
- `scripts/remediate_sarif.py`
- `.github/workflows/ai-sarif-remediation.yml`
- `tests/test_supply_chain_and_remediation.py`
- `README.md` (update slice progress and pipeline documentation)

## Invariants
1. Shift-left CI fails closed on Gitleaks secret leaks, Semgrep SAST findings, `<30 MiB` compressed size breaches, and Trivy `CRITICAL`/`HIGH` CVEs.
2. Syft generates a CycloneDX SBOM (`sbom.cdx.json`) and Semgrep/Trivy emit SARIF 2.1.0 reports uploaded as artifacts for downstream remediation and auditing.
3. Container pushes, keyless Sigstore Cosign signing/verification, and GitHub SLSA build provenance attestations require OIDC federation (`id-token: write`, `attestations: write`) with zero static AWS keys, and skip cleanly on PRs or until ECR/OIDC variables are configured in Slice 5.
4. `scripts/remediate_sarif.py` runs strictly read-only against the Gemini API, warns and skips cleanly (`exit 0`) when `GEMINI_API_KEY` is unset, rejects path traversal and protected-file edits (`.git/`, `.github/workflows/`, `scripts/verify.py`), and the workflow always runs `python3 scripts/verify.py` before opening a `--draft` PR.
5. `python3 scripts/verify.py` passes cleanly.

## Rollback Steps
1. Close the draft PR or revert the Slice 4 commit on `main`.
2. Remove `.github/workflows/supply-chain.yml`, `.github/workflows/ai-sarif-remediation.yml`, `scripts/remediate_sarif.py`, `tests/test_supply_chain_and_remediation.py`, `specs/changes/slice-4-shift-left-ci.md`, and `specs/capabilities/shift-left-supply-chain.md`, and restore `README.md` and `v0.1.2` harness files if needed.
