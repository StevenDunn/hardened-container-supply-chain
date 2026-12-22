# Delta Plan: Stage SARIF/Summary in `/tmp` and Default to `gemini-3.5-flash-lite`

## Goal
Fix untracked-file false positives in `.github/workflows/ai-sarif-remediation.yml` by staging `sarif-inputs/` and `remediation-summary.txt` under `/tmp`, default `scripts/remediate_sarif.py` to fast GA `gemini-3.5-flash-lite`, and increase HTTP read timeout to 120s.

## Target Files
- `specs/changes/fix-remediation-tmp-paths.md` (this delta plan)
- `scripts/remediate_sarif.py`
- `.github/workflows/ai-sarif-remediation.yml`

## Invariants
1. `git status --porcelain` only reports changes when tracked repository files were actually edited by `scripts/remediate_sarif.py`.
2. `python3 scripts/verify.py` passes cleanly.

## Rollback Steps
1. Close the draft PR or revert the commit on `main`.
