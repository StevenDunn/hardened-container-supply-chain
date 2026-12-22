# Capability Baseline: Repository Foundation

## Summary
Baseline repository contract and verification scaffolding for `hardened-container-supply-chain`, seeded from `StevenDunn/agent-harness` (`v0.1.2`) and aligned with `StevenDunn/platform-guardrails-aws` (`v1.0.0`).

## Active Guarantees
- **Default Branch:** `main` (aligned with `.github/workflows/verify.yml` and OIDC `sub` claims).
- **Engineering Contract:** Root `AGENTS.md` symlinked to `CLAUDE.md` and `GEMINI.md`.
- **Architecture Decision Records:** Append-only `docs/adr/INDEX.md` referencing `ADR-0001`, `ADR-0002`, and `ADR-0003`.
- **Fail-Closed Verification Gate:** `scripts/verify.py` executes secret scanning, JSON hook validation, ADR index presence, and `pytest -q` (plus Terraform/TFLint/Checkov automatically once `infra/` is added).
- **Lint Configuration:** `.tflint.hcl` pins `tflint-ruleset-aws` `0.50.0` and Terraform recommended rules matching `platform-guardrails-aws`.
- **Contract Tests:** `tests/test_repo_contract.py` enforces harness symlinks, ADR integrity, CI branch alignment, and `verify.py` secret-scanning invariants.
