# Delta Plan: Harden `scripts/remediate_sarif.py` for Trivy Container Context & CI Diagnostics

## Goal
Ensure the read-only Gemini SARIF remediation analyzer includes `requirements.txt` and `Dockerfile` in its read-only prompt whenever Trivy container findings are present (since Trivy image SARIF URIs reference in-container paths), and emit redacted GitHub Actions annotations for clear operational diagnostics.

## Target Files
- `specs/changes/fix-remediate-sarif-trivy-context.md` (this delta plan)
- `scripts/remediate_sarif.py`
- `tests/test_supply_chain_and_remediation.py`

## Invariants
1. `GEMINI_API_KEY` is never printed or leaked in error messages or annotations (use `x-goog-api-key` header instead of URL query parameter).
2. `build_prompt` automatically attaches `requirements.txt` and `Dockerfile` when Trivy findings are present so Gemini sees the exact current dependency pins and image config.
3. All existing path-boundary and fail-closed verification invariants remain enforced.
4. `python3 scripts/verify.py` passes cleanly.

## Rollback Steps
1. Close the draft PR or revert the commit on `main`.
