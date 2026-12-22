"""FastAPI entrypoint with security headers, DB readiness, and build-gated canary fault injection."""

import asyncio
from contextlib import asynccontextmanager
import logging
import secrets
from typing import Callable

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from app.config import Settings
from app.db import ArtifactRepository, build_repository
from app.models import ArtifactCreate, ArtifactRecord, HealthResponse, ReadyResponse

logger = logging.getLogger("hardened_supply_chain")

SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def create_app(
    settings: Settings | None = None,
    repository: ArtifactRepository | None = None,
    *,
    roll_fn: Callable[[], float] | None = None,
) -> FastAPI:
    cfg = settings or Settings.from_env()
    repo = repository or build_repository(cfg)
    sampler = roll_fn or (lambda: secrets.randbelow(10_000) / 10_000.0)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            repo.ensure_schema()
        except Exception as exc:
            # Allow container startup so /readyz can report DB unavailability
            # (e.g. while Aurora Serverless v2 resumes from 0 ACU).
            logger.warning("Deferred schema initialization until DB is ready: %s", type(exc).__name__)
        yield

    application = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        docs_url="/docs" if cfg.environment == "local" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if cfg.environment == "local" else None,
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def security_headers_and_canary_fault_middleware(request: Request, call_next):
        if cfg.canary_build_fault_enabled and request.url.path.startswith("/api/"):
            if cfg.fault_latency_ms > 0:
                await asyncio.sleep(cfg.fault_latency_ms / 1000.0)
            if cfg.fault_error_rate > 0.0 and sampler() < cfg.fault_error_rate:
                response: Response = JSONResponse(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    content={
                        "detail": "Injected canary fault (build-flag gated)",
                        "canary_fault_injected": True,
                    },
                )
                for header, value in SECURITY_HEADERS.items():
                    response.headers[header] = value
                return response

        response = await call_next(request)
        for header, value in SECURITY_HEADERS.items():
            response.headers[header] = value
        return response

    @application.get("/healthz", response_model=HealthResponse)
    async def healthz() -> HealthResponse:
        return HealthResponse(
            status="ok",
            app=cfg.app_name,
            version=cfg.app_version,
            git_sha=cfg.git_sha,
            environment=cfg.environment,
            canary_fault_build=cfg.canary_build_fault_enabled,
        )

    @application.get("/readyz", response_model=ReadyResponse)
    async def readyz() -> Response:
        if repo.ping():
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content=ReadyResponse(status="ready", database="ok").model_dump(),
            )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=ReadyResponse(status="not_ready", database="unavailable").model_dump(),
        )

    @application.post(
        "/api/v1/artifacts",
        response_model=ArtifactRecord,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_artifact(payload: ArtifactCreate) -> ArtifactRecord:
        return repo.create(payload)

    @application.get("/api/v1/artifacts", response_model=list[ArtifactRecord])
    async def list_artifacts() -> list[ArtifactRecord]:
        return repo.list_all()

    @application.get("/api/v1/artifacts/{artifact_id}", response_model=ArtifactRecord)
    async def get_artifact(artifact_id: str) -> ArtifactRecord:
        record = repo.get_by_id(artifact_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Artifact not found",
            )
        return record

    @application.delete(
        "/api/v1/artifacts/{artifact_id}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    async def delete_artifact(artifact_id: str) -> Response:
        if not repo.delete_by_id(artifact_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Artifact not found",
            )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return application


app = create_app()
