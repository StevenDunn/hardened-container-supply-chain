# Delta Plan: Update Default Gemini Model ID to `gemini-3.8-flash`

## Goal
Update `scripts/remediate_sarif.py` from retired `gemini-2.5-flash` (which returns `HTTP 404` for new projects) to the current GA `gemini-3.8-flash` model, remove deprecated `temperature` sampling parameter from `generationConfig`, and support `GEMINI_MODEL` override.

## Target Files
- `specs/changes/fix-gemini-model-id.md` (this delta plan)
- `scripts/remediate_sarif.py`
- `.github/workflows/ai-sarif-remediation.yml`

## Invariants
1. `x-goog-api-key` header auth and secret redaction remain enforced.
2. `python3 scripts/verify.py` passes cleanly.

## Rollback Steps
1. Close the draft PR or revert the commit on `main`.
