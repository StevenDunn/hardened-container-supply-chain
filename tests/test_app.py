"""Unit and negative security tests for the FastAPI + PostgreSQL application."""

import asyncio
from datetime import datetime, timezone
import json
from typing import Any

import pytest

from app._build_flags import CANARY_FAULT_INJECTION_ENABLED
from app.config import Settings
from app.db import (
    InMemoryArtifactRepository,
    PostgresArtifactRepository,
    build_repository,
)
from app.main import SECURITY_HEADERS, create_app
from app.models import ArtifactCreate

VALID_DIGEST = "sha256:" + ("a" * 64)


def asgi_request(
    app,
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Invoke an ASGI app directly without requiring external HTTP test clients."""
    body_bytes = b""
    headers: list[tuple[bytes, bytes]] = []
    if json_body is not None:
        body_bytes = json.dumps(json_body).encode("utf-8")
        headers.append((b"content-type", b"application/json"))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent = False
    status_code = 500
    response_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body_bytes, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
            for k, v in message.get("headers", []):
                response_headers[k.decode("latin-1").lower()] = v.decode("latin-1")
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    asyncio.run(app(scope, receive, send))
    return status_code, response_headers, b"".join(chunks)


def test_default_build_flag_disables_fault_injection() -> None:
    assert CANARY_FAULT_INJECTION_ENABLED is False


def test_healthz_and_security_headers() -> None:
    repo = InMemoryArtifactRepository()
    app = create_app(Settings(environment="local"), repo)

    status_code, headers, body = asgi_request(app, "GET", "/healthz")
    assert status_code == 200
    payload = json.loads(body)
    assert payload["status"] == "ok"
    assert payload["canary_fault_build"] is False
    for header, expected in SECURITY_HEADERS.items():
        assert headers.get(header.lower()) == expected


def test_readyz_reflects_database_health() -> None:
    repo = InMemoryArtifactRepository(healthy=True)
    app = create_app(Settings(environment="local"), repo)

    status_ok, _, body_ok = asgi_request(app, "GET", "/readyz")
    assert status_ok == 200
    assert json.loads(body_ok) == {"status": "ready", "database": "ok"}

    repo.set_healthy(False)
    status_down, _, body_down = asgi_request(app, "GET", "/readyz")
    assert status_down == 503
    assert json.loads(body_down) == {"status": "not_ready", "database": "unavailable"}


def test_artifact_crud_lifecycle() -> None:
    repo = InMemoryArtifactRepository()
    app = create_app(Settings(environment="local"), repo)

    create_payload = {
        "name": "hardened-supply-chain-api",
        "digest": VALID_DIGEST,
        "environment": "dev",
        "signed": True,
    }
    status_code, _, body = asgi_request(app, "POST", "/api/v1/artifacts", json_body=create_payload)
    assert status_code == 201
    created = json.loads(body)
    artifact_id = created["id"]
    assert created["digest"] == VALID_DIGEST
    assert created["signed"] is True

    list_status, _, list_body = asgi_request(app, "GET", "/api/v1/artifacts")
    assert list_status == 200
    items = json.loads(list_body)
    assert len(items) == 1
    assert items[0]["id"] == artifact_id

    get_status, _, get_body = asgi_request(app, "GET", f"/api/v1/artifacts/{artifact_id}")
    assert get_status == 200
    assert json.loads(get_body)["id"] == artifact_id

    del_status, _, _ = asgi_request(app, "DELETE", f"/api/v1/artifacts/{artifact_id}")
    assert del_status == 204

    missing_status, _, _ = asgi_request(app, "GET", f"/api/v1/artifacts/{artifact_id}")
    assert missing_status == 404


def test_negative_rejects_mutable_tags_and_extra_fields() -> None:
    repo = InMemoryArtifactRepository()
    app = create_app(Settings(environment="local"), repo)

    # Mutable tag instead of sha256 digest
    bad_digest = {
        "name": "hardened-supply-chain-api",
        "digest": "latest",
        "environment": "dev",
    }
    status_code, _, _ = asgi_request(app, "POST", "/api/v1/artifacts", json_body=bad_digest)
    assert status_code == 422

    # Unexpected extra field (mass-assignment defense)
    extra_field = {
        "name": "hardened-supply-chain-api",
        "digest": VALID_DIGEST,
        "environment": "dev",
        "is_admin": True,
    }
    status_extra, _, _ = asgi_request(app, "POST", "/api/v1/artifacts", json_body=extra_field)
    assert status_extra == 422


def test_negative_canary_fault_injection_inert_without_build_flag() -> None:
    repo = InMemoryArtifactRepository()
    cfg = Settings(
        environment="prod",
        canary_build_fault_enabled=False,
        fault_error_rate=1.0,
        fault_latency_ms=500,
    )
    app = create_app(cfg, repo, roll_fn=lambda: 0.0)

    status_code, _, _ = asgi_request(app, "GET", "/api/v1/artifacts")
    assert status_code == 200


def test_canary_fault_injection_triggers_only_with_build_flag() -> None:
    repo = InMemoryArtifactRepository()
    cfg = Settings(
        environment="dev",
        canary_build_fault_enabled=True,
        fault_error_rate=1.0,
        fault_latency_ms=0,
    )
    app = create_app(cfg, repo, roll_fn=lambda: 0.0)

    # /api/* routes trip 503 when build flag + error rate are active
    api_status, api_headers, api_body = asgi_request(app, "GET", "/api/v1/artifacts")
    assert api_status == 503
    assert json.loads(api_body)["canary_fault_injected"] is True
    assert api_headers.get("x-content-type-options") == "nosniff"

    # /healthz remains healthy so ECS task stays alive for canary traffic observation
    health_status, _, health_body = asgi_request(app, "GET", "/healthz")
    assert health_status == 200
    assert json.loads(health_body)["canary_fault_build"] is True


def test_negative_non_local_requires_database_url() -> None:
    for env in ("dev", "staging", "prod"):
        with pytest.raises(RuntimeError, match="DATABASE_URL is required"):
            build_repository(Settings(environment=env, database_url=None))


def test_negative_openapi_docs_disabled_in_non_local_envs() -> None:
    repo = InMemoryArtifactRepository()
    app = create_app(Settings(environment="prod"), repo)

    docs_status, _, _ = asgi_request(app, "GET", "/docs")
    openapi_status, _, _ = asgi_request(app, "GET", "/openapi.json")
    assert docs_status == 404
    assert openapi_status == 404


def test_postgres_repository_uses_parameterized_sql() -> None:
    executed: list[tuple[str, tuple | None]] = []
    now = datetime.now(timezone.utc)

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, sql: str, params=None):
            executed.append((sql, params))

        def fetchone(self):
            sql = executed[-1][0]
            if "SELECT 1" in sql:
                return (1,)
            if "INSERT INTO" in sql:
                params = executed[-1][1]
                return params
            if "DELETE FROM" in sql:
                return ("id-1",)
            return ("id-1", "api", VALID_DIGEST, "dev", True, now)

        def fetchall(self):
            return [("id-1", "api", VALID_DIGEST, "dev", True, now)]

    class FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def cursor(self):
            return FakeCursor()

        def commit(self):
            return None

    repo = PostgresArtifactRepository("postgresql://user:pass@localhost:5432/app")
    repo._connect = lambda: FakeConn()  # type: ignore[method-assign]

    assert repo.ping() is True
    created = repo.create(
        ArtifactCreate(name="api", digest=VALID_DIGEST, environment="dev", signed=True)
    )
    assert created.digest == VALID_DIGEST
    assert len(repo.list_all()) == 1
    assert repo.get_by_id("'; DROP TABLE release_artifacts; --") is not None
    assert repo.delete_by_id("id-1") is True

    # Confirm user-supplied SQL injection string was passed as a parameter tuple, never interpolated
    select_calls = [call for call in executed if "WHERE id = %s" in call[0]]
    assert len(select_calls) >= 2
    assert select_calls[0][1] == ("'; DROP TABLE release_artifacts; --",)
