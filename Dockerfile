# syntax=docker/dockerfile:1.7

# Stage 1: Chainguard Wolfi Python dev builder (matches runtime Python ABI exactly)
FROM cgr.dev/chainguard/python:latest-dev AS builder

ARG ENABLE_CANARY_FAULT_INJECTION=false

USER root
WORKDIR /app

RUN python -m venv /app/venv
ENV PATH="/app/venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --no-cache-dir --no-compile -r requirements.txt \
    && rm -rf /app/venv/lib/python*/site-packages/pip* \
              /app/venv/lib/python*/site-packages/setuptools* \
    && find /app/venv -type d -name "__pycache__" -prune -exec rm -rf {} + \
    && find /app/venv -type d -name "tests" -prune -exec rm -rf {} + \
    && find /app/venv -type f \( -name "*.pyc" -o -name "*.pyo" -o -name "*.pyi" -o -name "*.c" -o -name "*.h" \) -delete

COPY app/ /app/app/
RUN if [ "${ENABLE_CANARY_FAULT_INJECTION}" = "true" ]; then \
        printf '"""Build-time feature flags (canary fault-demo build)."""\n\nCANARY_FAULT_INJECTION_ENABLED: bool = True\n' > /app/app/_build_flags.py; \
    fi \
    && chmod -R a-w /app/app

# Stage 2: Hardened Chainguard distroless runtime (<30 MiB compressed, non-root, no shell, zero OS CVEs)
FROM cgr.dev/chainguard/python:latest AS runtime

LABEL org.opencontainers.image.title="hardened-supply-chain-api" \
      org.opencontainers.image.description="Hardened FastAPI + PostgreSQL API for shift-left supply chain & canary delivery" \
      org.opencontainers.image.source="https://github.com/StevenDunn/hardened-container-supply-chain"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/venv/bin:$PATH" \
    PYTHONPATH=/app \
    APP_ENV=prod

WORKDIR /app

COPY --from=builder --chown=65532:65532 /app/venv /app/venv
COPY --from=builder --chown=65532:65532 /app/app /app/app

USER 65532:65532

EXPOSE 8000

ENTRYPOINT ["/app/venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
