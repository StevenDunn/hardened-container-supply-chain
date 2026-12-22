# Slice 3: Hardened <30MB Distroless Container & Negative Security Integration Tests

## Goal
Package the FastAPI + PostgreSQL application into a `<30MB` compressed multi-stage distroless container running as non-root UID (`65532:65532`) with a read-only root filesystem, add deterministic size and Cosign signature verification scripts, implement negative security integration tests (proving read-only root FS enforcement, non-root execution, and unsigned digest rejection), and wire live container security verification into GitHub Actions.

## Target Files
- `specs/changes/slice-3-hardened-container.md` (this delta plan)
- `specs/capabilities/hardened-container.md` (living capability baseline)
- `Dockerfile`
- `.dockerignore`
- `scripts/check_image_size.py`
- `scripts/verify_image_signature.py`
- `tests/test_container_security.py`
- `.github/workflows/container-security.yml`
- `README.md` (update slice progress and container hardening documentation)

## Invariants
1. Multi-stage `Dockerfile` builds dependencies in `python:3.12-slim-bookworm` and copies only runtime site-packages and `app/` into `gcr.io/distroless/python3-debian12:nonroot`.
2. Runtime container executes as `USER 65532:65532` (never `root` or `0`), with `PYTHONDONTWRITEBYTECODE=1`, `--no-server-header`, and read-only permissions on `/app`.
3. `ENABLE_CANARY_FAULT_INJECTION` build argument defaults to `false`; only `true` flips `app/_build_flags.py` during canary fault-demo builds.
4. Compressed OCI image transfer size is strictly `< 30 MiB` (`31,457,280` bytes), enforced fail-closed by `scripts/check_image_size.py`.
5. `scripts/verify_image_signature.py` rejects mutable tags (requiring `@sha256:<64-hex>`) and rejects unsigned digests when `cosign verify` fails.
6. Negative security integration tests prove read-only root FS write rejection (`--read-only`), non-root UID (`65532`), absence of `/bin/sh`, and unsigned digest rejection.
7. `python3 scripts/verify.py` passes cleanly.

## Rollback Steps
1. Close the draft PR or revert the Slice 3 commit on `main`.
2. Remove `Dockerfile`, `.dockerignore`, `scripts/check_image_size.py`, `scripts/verify_image_signature.py`, `tests/test_container_security.py`, `.github/workflows/container-security.yml`, `specs/changes/slice-3-hardened-container.md`, and `specs/capabilities/hardened-container.md`, and restore `README.md`.
