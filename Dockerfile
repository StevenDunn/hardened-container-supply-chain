# syntax=docker/dockerfile:1.7

# Stage 1: Minimal musl Python 3.12 builder assembling a stripped distroless /rootfs
FROM python:3.12-alpine AS builder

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
    fi

# Assemble minimal FROM-scratch distroless rootfs (no shell, no apk, no busybox, non-root 65532)
RUN set -eux; \
    mkdir -p /rootfs/etc/ssl/certs /rootfs/tmp /rootfs/usr/local/bin /rootfs/usr/local/lib /rootfs/app; \
    chmod 1777 /rootfs/tmp; \
    printf 'nonroot:x:65532:65532:nonroot:/nonexistent:/sbin/nologin\n' > /rootfs/etc/passwd; \
    printf 'nonroot:x:65532:\n' > /rootfs/etc/group; \
    cp /etc/ssl/certs/ca-certificates.crt /rootfs/etc/ssl/certs/ca-certificates.crt; \
    cp -a /usr/local/bin/python3 /usr/local/bin/python3.12 /rootfs/usr/local/bin/; \
    cp -a /usr/local/lib/libpython3.12.so* /rootfs/usr/local/lib/; \
    cp -a /usr/local/lib/python3.12 /rootfs/usr/local/lib/python3.12; \
    rm -rf \
      /rootfs/usr/local/lib/python3.12/test \
      /rootfs/usr/local/lib/python3.12/idlelib \
      /rootfs/usr/local/lib/python3.12/tkinter \
      /rootfs/usr/local/lib/python3.12/turtledemo \
      /rootfs/usr/local/lib/python3.12/ensurepip \
      /rootfs/usr/local/lib/python3.12/pydoc_data \
      /rootfs/usr/local/lib/python3.12/lib2to3 \
      /rootfs/usr/local/lib/python3.12/config-3.12* \
      /rootfs/usr/local/lib/python3.12/site-packages; \
    find /rootfs/usr/local/lib/python3.12 -type d -name "__pycache__" -prune -exec rm -rf {} +; \
    find /rootfs/usr/local/lib/python3.12 -type f \( -name "*.pyc" -o -name "*.pyo" \) -delete; \
    cp -a /install/lib/python3.12/site-packages /rootfs/usr/local/lib/python3.12/site-packages; \
    find /rootfs/usr/local/bin /rootfs/usr/local/lib -type f \( -name "*.so*" -o -name "python3.12" \) \
      -exec ldd {} 2>/dev/null \; \
      | awk '/=> \// {print $3} /^[[:space:]]*\// {print $1}' \
      | sort -u \
      | while read -r lib; do \
          [ -e "$lib" ] || continue; \
          mkdir -p "/rootfs$(dirname "$lib")"; \
          cp -L "$lib" "/rootfs$lib"; \
        done; \
    cp -a /build/app /rootfs/app/app; \
    chown -R 65532:65532 /rootfs/app/app; \
    chmod -R a-w /rootfs/app/app

# Stage 2: Hardened FROM scratch distroless runtime (<30 MiB compressed, non-root, no shell)
FROM scratch AS runtime

LABEL org.opencontainers.image.title="hardened-supply-chain-api" \
      org.opencontainers.image.description="Hardened FastAPI + PostgreSQL API for shift-left supply chain & canary delivery" \
      org.opencontainers.image.source="https://github.com/StevenDunn/hardened-container-supply-chain"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    APP_ENV=prod

COPY --from=builder /rootfs /

WORKDIR /app

USER 65532:65532

EXPOSE 8000

ENTRYPOINT ["/usr/local/bin/python3", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
