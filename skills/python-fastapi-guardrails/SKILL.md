---
name: python-fastapi-guardrails
description: Author, review, or harden Python/FastAPI APIs, PostgreSQL data access, pytest security suites, and Semgrep SAST remediation. Use whenever creating or modifying FastAPI routes, database repositories, requirements files, or Python security tests.
---

# Python & FastAPI Security Guardrails Workflow

## Non-Negotiable Constraints (Anti-Patterns)
- **Parameterized SQL only:** Never interpolate user input into SQL strings (no f-strings, `%`, or `.format()`). Always pass parameters via DB-API placeholders (`%s`) and verify SQL injection resistance in unit tests.
- **Strict input validation (`extra="forbid"`):** Configure Pydantic request schemas with `ConfigDict(extra="forbid")`, explicit length/regex bounds, and `Literal` enums to block mass-assignment and malformed inputs.
- **Fail-closed configuration & secrets:** Never hardcode credentials, tokens, or `DATABASE_URL` values, and never log connection strings or secrets. Outside `APP_ENV=local`, fail closed if required database or secret settings are unset.
- **Hardened HTTP defaults:** Attach `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` to every response. Disable interactive OpenAPI docs (`/docs`, `/redoc`, `/openapi.json`) outside `local`.
- **Safe randomness & no dynamic execution:** Avoid `eval`, `exec`, `pickle.loads`, `yaml.load` (without `SafeLoader`), and `subprocess(..., shell=True)`. Prefer `secrets` over `random` for security-relevant sampling or tokens.
- **Pinned minimal dependencies:** Pin exact runtime versions in `requirements.txt` and keep the runtime dependency graph minimal to reduce CVE exposure and container image size.

## Execution Workflow
1. **Plan First:** Ensure an active delta spec exists in `specs/changes/<slug>.md` before editing application files.
2. **Health & Readiness Separation:** Provide a fast liveness probe (`/healthz`, zero DB dependency) and a separate readiness probe (`/readyz`, verifying DB connectivity and supporting serverless DB warm-up).
3. **Negative Security Tests:** For every endpoint or control added, write at least one negative test in `tests/` proving unauthorized, malformed, or unsafe behavior is rejected fail-closed.
4. **Verify Locally & Run Semgrep:**
   ```bash
   python3 scripts/verify.py
   semgrep --config p/python --config p/owasp-top-ten --error app/
   ```

## Remediating Semgrep SAST Findings
1. Read the exact Semgrep rule ID, file path, and line range from CLI or SARIF output.
2. Fix the underlying vulnerability (parameterized query, `SafeLoader`, `secrets`, explicit timeout, etc.) rather than adding `# nosemgrep` comments.
3. Only suppress a confirmed false positive with a narrow `# nosemgrep: <rule-id>` comment plus an inline justification documented in `specs/changes/<slug>.md`.
