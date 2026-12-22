"""Application configuration loaded from environment and build-time flags."""

from dataclasses import dataclass
import json
import os
from urllib.parse import quote

from app._build_flags import CANARY_FAULT_INJECTION_ENABLED


def _parse_float(name: str, default: float, min_val: float, max_val: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    value = float(raw)
    if not (min_val <= value <= max_val):
        raise ValueError(f"{name} must be between {min_val} and {max_val}, got {value}")
    return value


def _parse_int(name: str, default: int, min_val: int, max_val: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    value = int(raw)
    if not (min_val <= value <= max_val):
        raise ValueError(f"{name} must be between {min_val} and {max_val}, got {value}")
    return value


def _resolve_database_url() -> str | None:
    direct = os.getenv("DATABASE_URL")
    if direct and direct.strip():
        return direct.strip()

    host = os.getenv("DB_HOST", "").strip()
    creds_raw = os.getenv("DB_CREDENTIALS_JSON", "").strip()
    if not host or not creds_raw:
        return None

    creds = json.loads(creds_raw)
    username = quote(str(creds["username"]), safe="")
    password = quote(str(creds["password"]), safe="")
    port = os.getenv("DB_PORT", "5432").strip() or "5432"
    db_name = os.getenv("DB_NAME", "supplychain").strip() or "supplychain"
    return f"postgresql://{username}:{password}@{host}:{port}/{db_name}?sslmode=require"


@dataclass(frozen=True)
class Settings:
    app_name: str = "hardened-supply-chain-api"
    app_version: str = "0.1.0"
    git_sha: str = "dev"
    environment: str = "local"
    database_url: str | None = None
    canary_build_fault_enabled: bool = CANARY_FAULT_INJECTION_ENABLED
    fault_error_rate: float = 0.0
    fault_latency_ms: int = 0

    @classmethod
    def from_env(cls, *, canary_build_fault_enabled: bool | None = None) -> "Settings":
        build_flag = (
            CANARY_FAULT_INJECTION_ENABLED
            if canary_build_fault_enabled is None
            else canary_build_fault_enabled
        )
        return cls(
            app_name=os.getenv("APP_NAME", "hardened-supply-chain-api"),
            app_version=os.getenv("APP_VERSION", "0.1.0"),
            git_sha=os.getenv("GIT_SHA", "dev"),
            environment=os.getenv("APP_ENV", "local").strip().lower(),
            database_url=_resolve_database_url(),
            canary_build_fault_enabled=build_flag,
            fault_error_rate=_parse_float("FAULT_ERROR_RATE", 0.0, 0.0, 1.0),
            fault_latency_ms=_parse_int("FAULT_LATENCY_MS", 0, 0, 10_000),
        )
