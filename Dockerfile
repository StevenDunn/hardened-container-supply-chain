# syntax=docker/dockerfile:1.7

# Stage 1: Minimal wheel/dependency builder matching Debian 12 distroless Python 3.11 ABI
FROM python:3.11-slim-bookworm AS builder

ARG ENABLE_CANARY_FAULT_INJECTION=false

WORKDIR /build

COPY requirements.txt ./
RUN pip install --no-cache-dir --no-compile --prefix=/install -r requirements.txt \
    && find /install -type d -name "__pycache__" -prune -exec rm -rf {} + \
    && find /install -type d -name "tests" -prune -exec rm -rf {} + \
    && find /install -type f \( -name "*.pyc" -o -name "*.pyo" -o -name "*.pyi" -o -name "*.c" -o -name "*.h" \) -delete

COPY app/ /build/app/
RUN if [ "${ENABLE_CANARY_FAULT_INJECTION}" = "true" ]; then \
        printf '"""Build-time feature flags (canary fault-demo build)."""\n\nCANARY_FAULT_INJECTION_ENABLED: bool = True\n' > /build/app/_build_flags.py; \
    fi \
    && chmod -R a-w /build/app

# Stage 2: Hardened distroless runtime (<30MB compressed, non-root, read-only root FS)
FROM gcr.io/distroless/python3-debian12:nonroot AS runtime

LABEL org.opencontainers.image.title="hardened-supply-chain-api" \
      org.opencontainers.image.description="Hardened FastAPI + PostgreSQL API for shift-left supply chain & canary delivery" \
      org.opencontainers.image.source="https://github.com/StevenDunn/hardened-container-supply-chain"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/usr/local/lib/python3.11/site-packages:/app \
    APP_ENV=prod

WORKDIR /app

COPY --from=builder --chown=65532:65532 /install/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder --chown=65532:65532 /build/app /app/app

USER 65532:65532

EXPOSE 8000

ENTRYPOINT ["/usr/bin/python3", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
