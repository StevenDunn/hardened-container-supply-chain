# Slice 2: FastAPI + PostgreSQL Application & Canary Fault-Injection Switch

## Goal
Implement a minimal, security-hardened Python 3.12 FastAPI service backed by PostgreSQL with `/healthz`, `/readyz` (supporting Aurora Serverless v2 warm-up probes), CRUD endpoints for release artifact records, a build-flag-gated canary fault-injection switch, and comprehensive unit + negative security tests.

## Target Files
- `specs/changes/slice-2-fastapi-postgres-app.md` (this delta plan)
- `specs/capabilities/fastapi-postgres-app.md` (living capability baseline)
- `app/__init__.py`
- `app/_build_flags.py`
- `app/config.py`
- `app/models.py`
- `app/db.py`
- `app/main.py`
- `requirements.txt`
- `requirements-dev.txt`
- `tests/test_app.py`
- `.github/workflows/verify.yml` (install `requirements.txt` when present so CI runs app tests)
- `README.md` (update slice progress and app documentation)

## Invariants
1. All PostgreSQL queries use strictly parameterized SQL (`%s` placeholders) — never string formatting or f-strings.
2. Fault injection (`FAULT_ERROR_RATE`, `FAULT_LATENCY_MS`) is strictly inert unless the build-time flag `CANARY_FAULT_INJECTION_ENABLED` is `True` (default `False`).
3. Non-local environments (`APP_ENV != "local"`) fail closed on startup if `DATABASE_URL` is unset.
4. No secrets or database credentials are hardcoded or logged.
5. Every HTTP response includes hardened security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`).
6. Runtime dependencies in `requirements.txt` remain minimal and pinned to support the `<30MB` compressed distroless image budget in Slice 3.
7. `python3 scripts/verify.py` passes cleanly.

## Rollback Steps
1. Close the draft PR or revert the Slice 2 commit on `main`.
2. Remove `app/`, `requirements.txt`, `requirements-dev.txt`, `tests/test_app.py`, `specs/changes/slice-2-fastapi-postgres-app.md`, and `specs/capabilities/fastapi-postgres-app.md`, and restore `.github/workflows/verify.yml` and `README.md`.
