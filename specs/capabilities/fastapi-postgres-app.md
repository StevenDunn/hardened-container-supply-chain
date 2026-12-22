# Capability Baseline: FastAPI + PostgreSQL Application

## Summary
Minimal, security-hardened Python 3.12/3.11 FastAPI service backed by PostgreSQL (`pg8000` pure-Python DB-API 2.0), designed for `<30MB` compressed distroless packaging, Aurora Serverless v2 auto-pause readiness, and build-flag-gated canary fault injection.

## Active Guarantees
- **Endpoints:**
  - `GET /healthz`: Liveness probe returning service metadata and `canary_fault_build` state.
  - `GET /readyz`: Readiness probe executing `SELECT 1` against PostgreSQL (`200` ready / `503` unavailable), serving as the Aurora Serverless v2 warm-up probe prior to canary evaluation.
  - `POST / GET / DELETE /api/v1/artifacts`: CRUD API for attested release artifact records enforcing immutable `sha256:<64-hex>` digests and `extra="forbid"`.
- **SQL Safety:** All PostgreSQL statements in `app/db.py` use strictly parameterized `%s` placeholders.
- **Fail-Closed DB Configuration:** Non-local environments (`APP_ENV != "local"`) refuse startup without `DATABASE_URL`.
- **Build-Gated Canary Fault Injection:** `FAULT_ERROR_RATE` and `FAULT_LATENCY_MS` are strictly inert unless `app/_build_flags.py` has `CANARY_FAULT_INJECTION_ENABLED = True` (default `False`).
- **Hardened HTTP Defaults:** Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control`) applied to all responses; `/docs` and `/openapi.json` disabled outside `local`.
- **Tests:** `tests/test_app.py` verifies CRUD, `/healthz`, `/readyz`, parameterized SQL, fail-closed DB config, strict schema validation, and canary build-flag gating.
