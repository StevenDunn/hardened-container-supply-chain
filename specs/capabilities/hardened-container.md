# Capability Baseline: Hardened Distroless Container & Negative Security Tests

## Summary
Multi-stage distroless container packaging and fail-closed verification gates ensuring `<30 MiB` compressed transfer size, non-root execution, read-only root filesystem compatibility, and unsigned digest rejection.

## Active Guarantees
- **Multi-Stage Distroless Build (`Dockerfile`):**
  - Builder stage (`cgr.dev/chainguard/python:latest-dev`) installs pinned `requirements.txt` into `/app/venv` with `--no-cache-dir --no-compile`, strips `pip`/`setuptools`/`__pycache__`/tests, and defaults `ENABLE_CANARY_FAULT_INJECTION=false`.
  - Runtime stage (`cgr.dev/chainguard/python:latest`) runs as `USER 65532:65532`, sets `PYTHONDONTWRITEBYTECODE=1`, `APP_ENV=prod`, read-only `/app/app`, and `--no-server-header`.
- **Compressed Size Gate (`scripts/check_image_size.py`):** Measures gzipped OCI image size and fails closed at `>= 30 MiB`.
- **Signature & Digest Verifier (`scripts/verify_image_signature.py`):** Rejects mutable tags (enforcing `@sha256:<64-hex>`) and rejects unsigned digests via `cosign verify`.
- **Negative Security Integration Tests (`tests/test_container_security.py` + `.github/workflows/container-security.yml`):**
  - Proves writes to `/app` fail under `--read-only --cap-drop=ALL --security-opt=no-new-privileges:true` while `/tmp` remains writable.
  - Proves container UID/GID is `65532:65532` and `/bin/sh` is absent.
  - Proves `/healthz` returns `200` under `--read-only`.
  - Proves mutable tags and unsigned digests are rejected fail-closed.
