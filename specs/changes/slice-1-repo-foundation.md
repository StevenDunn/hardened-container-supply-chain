# Slice 1: Repository Foundation, Architecture Decisions, and Baseline Contracts

## Goal
Establish the foundational repository configuration, architectural decision records (ADRs), test scaffolding, and project documentation for `hardened-container-supply-chain` before writing application code, containers, CI workflows, or Terraform modules.

## Target Files
- `specs/changes/slice-1-repo-foundation.md` (this delta plan)
- `specs/capabilities/repo-foundation.md` (living capability baseline for Slice 1)
- `docs/adr/ADR-0002-supply-chain-and-canary-architecture.md`
- `docs/adr/ADR-0003-platform-boundary-and-cost-guardrails.md`
- `docs/adr/INDEX.md` (append ADR-0002 and ADR-0003)
- `.gitignore`
- `.tflint.hcl`
- `pyproject.toml`
- `tests/test_repo_contract.py`
- `README.md`

## Invariants
1. Default Git branch is `main`, matching `.github/workflows/verify.yml` and OIDC `sub` conventions.
2. Accepted ADRs (`ADR-0001`) are never overwritten; new decisions are appended to `docs/adr/INDEX.md` and stored as standalone files.
3. No AWS credentials, account IDs, or long-lived IAM keys exist anywhere in the repository.
4. `python3 scripts/verify.py` passes completely, including `pytest -q` executing `tests/test_repo_contract.py`.
5. `.tflint.hcl` matches the `platform-guardrails-aws` (`v1.0.0`) AWS + Terraform lint ruleset so future `infra/` work passes deterministically.
6. `README.md` accurately documents the project scope, platform boundary, architecture, and Slice 1 status.

## Rollback Steps
1. Close the draft PR or revert the Slice 1 commit on `main`.
2. Delete newly added files (`specs/`, `docs/adr/ADR-0002*`, `docs/adr/ADR-0003*`, `.gitignore`, `.tflint.hcl`, `pyproject.toml`, `tests/test_repo_contract.py`) and restore `docs/adr/INDEX.md` and `README.md` from `6d2e32d`.
3. Note: The `master` -> `main` branch rename is already applied on `origin`; revert only if explicitly requested.
