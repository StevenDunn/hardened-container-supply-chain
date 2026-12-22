"""Unit and contract tests for Slice 6 canary release engine, Aurora warm-up, and Secrets Manager config."""

import json
from pathlib import Path
import sys

import pytest

from app.config import Settings

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import canary_probe  # noqa: E402


def test_secrets_manager_db_credentials_json_builds_tls_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("DB_HOST", "aurora.internal.example")
    monkeypatch.setenv("DB_PORT", "5432")
    monkeypatch.setenv("DB_NAME", "supplychain")
    monkeypatch.setenv(
        "DB_CREDENTIALS_JSON",
        json.dumps({"username": "app_user", "password": "p@ss/word#1"}),
    )

    cfg = Settings.from_env()
    assert cfg.database_url == (
        "postgresql://app_user:p%40ss%2Fword%231@aurora.internal.example:5432/supplychain?sslmode=require"
    )


def test_aurora_warmup_readyz_retries_through_cold_start() -> None:
    responses = iter([(503, 120.0), (503, 95.0), (200, 40.0)])
    now = [0.0]

    def fake_clock() -> float:
        return now[0]

    def fake_sleep(sec: float) -> None:
        now[0] += sec

    ok = canary_probe.warmup_readyz(
        "https://alb.example.com",
        timeout_seconds=30.0,
        interval_seconds=3.0,
        probe_fn=lambda _u, _t: next(responses),
        sleep_fn=fake_sleep,
        clock_fn=fake_clock,
    )
    assert ok is True


def test_aurora_warmup_readyz_fails_closed_on_timeout() -> None:
    now = [0.0]

    def fake_clock() -> float:
        return now[0]

    def fake_sleep(sec: float) -> None:
        now[0] += sec

    ok = canary_probe.warmup_readyz(
        "https://alb.example.com",
        timeout_seconds=9.0,
        interval_seconds=3.0,
        probe_fn=lambda _u, _t: (503, 100.0),
        sleep_fn=fake_sleep,
        clock_fn=fake_clock,
    )
    assert ok is False


def test_synthetic_probe_passes_healthy_canary_window() -> None:
    now = [0.0]

    def fake_clock() -> float:
        return now[0]

    def fake_sleep(sec: float) -> None:
        now[0] += sec

    summary = canary_probe.run_synthetic_probe(
        "https://alb.example.com",
        duration_seconds=25.0,
        interval_seconds=1.0,
        max_error_rate=0.01,
        max_p99_ms=500.0,
        probe_fn=lambda _u, _t: (200, 45.0),
        sleep_fn=fake_sleep,
        clock_fn=fake_clock,
    )
    assert summary.passed is True
    assert summary.error_count == 0
    assert summary.total_requests >= 25
    assert summary.p99_latency_ms == 45.0


def test_negative_synthetic_probe_triggers_early_rollback_on_5xx_burst() -> None:
    now = [0.0]

    def fake_clock() -> float:
        return now[0]

    def fake_sleep(sec: float) -> None:
        now[0] += sec

    summary = canary_probe.run_synthetic_probe(
        "https://alb.example.com",
        duration_seconds=300.0,
        interval_seconds=1.0,
        max_error_rate=0.01,
        max_p99_ms=1000.0,
        early_abort_min_samples=20,
        probe_fn=lambda _u, _t: (503, 30.0),
        sleep_fn=fake_sleep,
        clock_fn=fake_clock,
    )
    assert summary.passed is False
    assert summary.total_requests == 20
    assert "Early rollback" in summary.reason


def test_negative_synthetic_probe_fails_on_p99_latency_breach() -> None:
    now = [0.0]

    def fake_clock() -> float:
        return now[0]

    def fake_sleep(sec: float) -> None:
        now[0] += sec

    summary = canary_probe.run_synthetic_probe(
        "https://alb.example.com",
        duration_seconds=10.0,
        interval_seconds=1.0,
        max_error_rate=0.01,
        max_p99_ms=200.0,
        probe_fn=lambda _u, _t: (200, 1250.0),
        sleep_fn=fake_sleep,
        clock_fn=fake_clock,
    )
    assert summary.passed is False
    assert summary.p99_latency_ms == 1250.0
    assert "p99 latency" in summary.reason


def test_canary_release_workflow_enforces_cosign_before_deploy_and_auto_rollback() -> None:
    wf = (REPO_ROOT / ".github" / "workflows" / "canary-release.yml").read_text(encoding="utf-8")
    assert "id-token: write" in wf
    assert "verify_image_signature.py" in wf
    assert "aws-actions/configure-aws-credentials@v4" in wf
    assert "aws deploy create-deployment" in wf
    assert "scripts/canary_probe.py" in wf
    assert "--auto-rollback-enabled" in wf
    assert "aws deploy wait deployment-successful" in wf

    # Cosign verification must happen BEFORE AWS credential assumption or deployment
    assert wf.index("verify_image_signature.py") < wf.index("configure-aws-credentials")
    assert wf.index("verify_image_signature.py") < wf.index("create-deployment")
