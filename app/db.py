"""PostgreSQL and in-memory artifact repositories with strictly parameterized SQL."""

from datetime import datetime, timezone
from threading import Lock
from typing import Protocol
import uuid

from app.config import Settings
from app.models import ArtifactCreate, ArtifactRecord

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS release_artifacts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    digest TEXT NOT NULL,
    environment TEXT NOT NULL,
    signed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL
)
"""

INSERT_ARTIFACT_SQL = """
INSERT INTO release_artifacts (id, name, digest, environment, signed, created_at)
VALUES (%s, %s, %s, %s, %s, %s)
RETURNING id, name, digest, environment, signed, created_at
"""

SELECT_ALL_SQL = """
SELECT id, name, digest, environment, signed, created_at
FROM release_artifacts
ORDER BY created_at DESC
"""

SELECT_BY_ID_SQL = """
SELECT id, name, digest, environment, signed, created_at
FROM release_artifacts
WHERE id = %s
"""

DELETE_BY_ID_SQL = """
DELETE FROM release_artifacts
WHERE id = %s
RETURNING id
"""


class ArtifactRepository(Protocol):
    def ensure_schema(self) -> None: ...
    def ping(self) -> bool: ...
    def create(self, payload: ArtifactCreate) -> ArtifactRecord: ...
    def list_all(self) -> list[ArtifactRecord]: ...
    def get_by_id(self, artifact_id: str) -> ArtifactRecord | None: ...
    def delete_by_id(self, artifact_id: str) -> bool: ...


class InMemoryArtifactRepository:
    """Thread-safe in-memory repository for local unit tests without Postgres."""

    def __init__(self, *, healthy: bool = True) -> None:
        self._records: dict[str, ArtifactRecord] = {}
        self._lock = Lock()
        self._healthy = healthy

    def set_healthy(self, healthy: bool) -> None:
        self._healthy = healthy

    def ensure_schema(self) -> None:
        return None

    def ping(self) -> bool:
        return self._healthy

    def create(self, payload: ArtifactCreate) -> ArtifactRecord:
        record = ArtifactRecord(
            id=str(uuid.uuid4()),
            name=payload.name,
            digest=payload.digest,
            environment=payload.environment,
            signed=payload.signed,
            created_at=datetime.now(timezone.utc),
        )
        with self._lock:
            self._records[record.id] = record
        return record

    def list_all(self) -> list[ArtifactRecord]:
        with self._lock:
            return sorted(self._records.values(), key=lambda r: r.created_at, reverse=True)

    def get_by_id(self, artifact_id: str) -> ArtifactRecord | None:
        with self._lock:
            return self._records.get(artifact_id)

    def delete_by_id(self, artifact_id: str) -> bool:
        with self._lock:
            return self._records.pop(artifact_id, None) is not None


class PostgresArtifactRepository:
    """PostgreSQL repository backed by pure-Python pg8000 DB-API 2.0 with parameterized queries."""

    def __init__(self, database_url: str, *, connect_timeout: int = 5) -> None:
        if not database_url:
            raise ValueError("database_url must be non-empty")
        self._database_url = database_url
        self._connect_timeout = connect_timeout

    def _connect(self):
        from contextlib import closing  # noqa: PLC0415
        import ssl  # noqa: PLC0415
        from urllib.parse import parse_qs, unquote, urlparse  # noqa: PLC0415

        import pg8000.dbapi  # noqa: PLC0415

        parsed = urlparse(self._database_url)
        query = parse_qs(parsed.query)
        sslmode = (query.get("sslmode", ["prefer"])[0] or "prefer").lower()
        ssl_context = None if sslmode == "disable" else ssl.create_default_context()

        conn = pg8000.dbapi.connect(
            user=unquote(parsed.username or ""),
            password=unquote(parsed.password or ""),
            host=parsed.hostname or "localhost",
            port=parsed.port or 5432,
            database=(parsed.path or "/postgres").lstrip("/"),
            timeout=self._connect_timeout,
            ssl_context=ssl_context,
        )
        return closing(conn)

    @staticmethod
    def _row_to_record(row: tuple) -> ArtifactRecord:
        return ArtifactRecord(
            id=row[0],
            name=row[1],
            digest=row[2],
            environment=row[3],
            signed=bool(row[4]),
            created_at=row[5],
        )

    def ensure_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(CREATE_TABLE_SQL)
            conn.commit()

    def ping(self) -> bool:
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    row = cur.fetchone()
                    return row is not None and row[0] == 1
        except Exception:
            return False

    def create(self, payload: ArtifactCreate) -> ArtifactRecord:
        artifact_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    INSERT_ARTIFACT_SQL,
                    (
                        artifact_id,
                        payload.name,
                        payload.digest,
                        payload.environment,
                        payload.signed,
                        created_at,
                    ),
                )
                row = cur.fetchone()
            conn.commit()
        if row is None:
            raise RuntimeError("Failed to insert release artifact record")
        return self._row_to_record(row)

    def list_all(self) -> list[ArtifactRecord]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(SELECT_ALL_SQL)
                rows = cur.fetchall()
        return [self._row_to_record(row) for row in rows]

    def get_by_id(self, artifact_id: str) -> ArtifactRecord | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(SELECT_BY_ID_SQL, (artifact_id,))
                row = cur.fetchone()
        return self._row_to_record(row) if row is not None else None

    def delete_by_id(self, artifact_id: str) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(DELETE_BY_ID_SQL, (artifact_id,))
                row = cur.fetchone()
            conn.commit()
        return row is not None


def build_repository(settings: Settings) -> ArtifactRepository:
    """Select PostgreSQL when DATABASE_URL is set; fail closed outside local dev."""
    if settings.database_url:
        return PostgresArtifactRepository(settings.database_url)
    if settings.environment != "local":
        raise RuntimeError(
            f"DATABASE_URL is required when APP_ENV={settings.environment!r} (fail-closed)"
        )
    return InMemoryArtifactRepository()
