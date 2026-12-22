"""Container hardening contract tests and negative security integration tests.

Static/unit tests always run via `pytest`. Live Docker runtime negative security
tests run automatically whenever `HARDENED_TEST_IMAGE` is set (e.g., in CI after
`docker build`).
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_image_size  # noqa: E402
import verify_image_signature  # noqa: E402

VALID_IMAGE_DIGEST = (
    "123456789012.dkr.ecr.us-east-1.amazonaws.com/hardened-api@sha256:" + ("b" * 64)
)
LIVE_IMAGE = os.getenv("HARDENED_TEST_IMAGE")


def test_dockerfile_enforces_distroless_nonroot_and_readonly_defaults() -> None:
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.12-alpine AS builder" in dockerfile
    assert "FROM scratch AS runtime" in dockerfile
    assert "ARG ENABLE_CANARY_FAULT_INJECTION=false" in dockerfile
    assert "USER 65532:65532" in dockerfile
    assert "PYTHONDONTWRITEBYTECODE=1" in dockerfile
    assert "--no-server-header" in dockerfile
    assert "chmod -R a-w /rootfs/app/app" in dockerfile

    # Ensure runtime stage never switches to root
    runtime_stage = dockerfile.split("AS runtime", maxsplit=1)[1]
    assert "USER root" not in runtime_stage
    assert "USER 0" not in runtime_stage
    assert "apt-get" not in runtime_stage


def test_dockerignore_excludes_sensitive_and_non_runtime_paths() -> None:
    dockerignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    entries = {line.strip() for line in dockerignore if line.strip() and not line.startswith("#")}
    for required in (".git", ".env", "tests/", "infra/", "docs/", "specs/"):
        assert required in entries, f"{required} must be excluded in .dockerignore"


def test_image_size_budget_evaluation() -> None:
    ok_under, mb_under = check_image_size.evaluate_size_budget(int(26.5 * 1024 * 1024), max_mb=30.0)
    assert ok_under is True
    assert 26.4 < mb_under < 26.6

    ok_exact, _ = check_image_size.evaluate_size_budget(30 * 1024 * 1024, max_mb=30.0)
    assert ok_exact is False

    ok_over, _ = check_image_size.evaluate_size_budget(32 * 1024 * 1024, max_mb=30.0)
    assert ok_over is False


def test_measure_compressed_image_bytes_streams_gzip() -> None:
    import io

    raw_payload = b"A" * 200_000

    class FakeProc:
        def __init__(self, *_args, **_kwargs):
            self.stdout = io.BytesIO(raw_payload)
            self.stderr = io.BytesIO(b"")

        def wait(self) -> int:
            return 0

    compressed_size = check_image_size.measure_compressed_image_bytes("demo:ci", popen=FakeProc)
    assert 0 < compressed_size < len(raw_payload)


def test_negative_unsigned_or_mutable_tag_rejected() -> None:
    # Mutable tags must be rejected before invoking cosign
    for mutable_ref in (
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/hardened-api:latest",
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/hardened-api:v1.0.0",
        "hardened-api@sha256:not-a-valid-digest",
    ):
        with pytest.raises(ValueError, match="immutable @sha256"):
            verify_image_signature.validate_immutable_digest_ref(mutable_ref)

    # Unsigned digest must be rejected fail-closed when cosign exits non-zero
    def fake_cosign_fail(cmd, **_kwargs):
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=1,
            stdout="",
            stderr="Error: no matching signatures: unsigned digest",
        )

    ok, detail = verify_image_signature.verify_cosign_signature(
        VALID_IMAGE_DIGEST,
        certificate_identity_regexp=r"^https://github\.com/StevenDunn/hardened-container-supply-chain/.*",
        runner=fake_cosign_fail,
    )
    assert ok is False
    assert "no matching signatures" in detail


def test_signed_immutable_digest_accepted() -> None:
    captured_cmd: list[str] = []

    def fake_cosign_ok(cmd, **_kwargs):
        captured_cmd.extend(cmd)
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout='[{"critical":{}}]', stderr="")

    identity = r"^https://github\.com/StevenDunn/hardened-container-supply-chain/.*"
    ok, _ = verify_image_signature.verify_cosign_signature(
        VALID_IMAGE_DIGEST,
        certificate_identity_regexp=identity,
        runner=fake_cosign_ok,
    )
    assert ok is True
    assert captured_cmd[:2] == ["cosign", "verify"]
    assert "--certificate-oidc-issuer" in captured_cmd
    assert verify_image_signature.DEFAULT_OIDC_ISSUER in captured_cmd
    assert VALID_IMAGE_DIGEST in captured_cmd


@pytest.mark.skipif(not LIVE_IMAGE, reason="Set HARDENED_TEST_IMAGE to run live container security tests")
def test_live_negative_readonly_rootfs_blocks_writes() -> None:
    assert LIVE_IMAGE is not None
    # Negative test: writing to /app or / must fail under --read-only
    proc = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--read-only",
            "--tmpfs",
            "/tmp",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--entrypoint",
            "/usr/local/bin/python3",
            LIVE_IMAGE,
            "-c",
            "open('/app/tamper.txt', 'w').write('blocked')",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "Read-only file system" in proc.stderr or "Permission denied" in proc.stderr

    # Positive companion: ephemeral /tmp remains writable
    tmp_proc = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--read-only",
            "--tmpfs",
            "/tmp",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--entrypoint",
            "/usr/local/bin/python3",
            LIVE_IMAGE,
            "-c",
            "open('/tmp/scratch.txt', 'w').write('ok'); print('TMP_OK')",
        ],
        capture_output=True,
        text=True,
    )
    assert tmp_proc.returncode == 0
    assert "TMP_OK" in tmp_proc.stdout


@pytest.mark.skipif(not LIVE_IMAGE, reason="Set HARDENED_TEST_IMAGE to run live container security tests")
def test_live_negative_nonroot_uid_and_no_shell() -> None:
    assert LIVE_IMAGE is not None
    uid_proc = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--read-only",
            "--cap-drop=ALL",
            "--entrypoint",
            "/usr/local/bin/python3",
            LIVE_IMAGE,
            "-c",
            "import os, pathlib; print(os.getuid(), os.getgid(), pathlib.Path('/bin/sh').exists())",
        ],
        capture_output=True,
        text=True,
    )
    assert uid_proc.returncode == 0
    assert uid_proc.stdout.strip() == "65532 65532 False"


@pytest.mark.skipif(not LIVE_IMAGE, reason="Set HARDENED_TEST_IMAGE to run live container security tests")
def test_live_compressed_image_under_30mb() -> None:
    assert LIVE_IMAGE is not None
    size_bytes = check_image_size.measure_compressed_image_bytes(LIVE_IMAGE)
    passed, size_mb = check_image_size.evaluate_size_budget(size_bytes, max_mb=30.0)
    assert passed, f"Compressed image size {size_mb:.2f} MiB exceeds 30 MiB budget"


@pytest.mark.skipif(not LIVE_IMAGE, reason="Set HARDENED_TEST_IMAGE to run live container security tests")
def test_live_container_serves_healthz_under_readonly() -> None:
    assert LIVE_IMAGE is not None
    container_name = "hardened-api-readonly-smoke"
    subprocess.run(["docker", "rm", "-f", container_name], capture_output=True)
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            container_name,
            "--read-only",
            "--tmpfs",
            "/tmp",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "-p",
            "18000:8000",
            "-e",
            "APP_ENV=local",
            LIVE_IMAGE,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        last_err: Exception | None = None
        for _ in range(25):
            try:
                with urllib.request.urlopen("http://127.0.0.1:18000/healthz", timeout=1.0) as resp:
                    assert resp.status == 200
                    body = json.loads(resp.read().decode("utf-8"))
                    assert body["status"] == "ok"
                    assert body["canary_fault_build"] is False
                    return
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                time.sleep(0.4)
        raise AssertionError(f"Container /healthz did not become ready: {last_err}")
    finally:
        subprocess.run(["docker", "rm", "-f", container_name], capture_output=True)
