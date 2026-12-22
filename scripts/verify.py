#!/usr/bin/env python3
"""Deterministic fail-closed verification gate for agentic edits."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

SECRET_PATTERNS = [
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    re.compile(r"(?i)aws_secret_access_key\s*=\s*['\"][^'\"]+['\"]"),
    re.compile(r"\bghp_[A-Za-z0-9]{36}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b"),
]

SKIP_DIRS = {".git", ".terraform", "__pycache__", ".venv"}

JSON_CONFIG_FILES = [
    Path(".gemini/hooks.json"),
    Path(".claude/settings.json"),
]

ROOT_USER_RE = re.compile(r"(?im)^\s*USER\s+(?:root|0(?::\S*)?)\s*$")
NONROOT_USER_RE = re.compile(r"(?im)^\s*USER\s+\S+")


def scan_secrets() -> list[str]:
    errors: list[str] = []
    for path in Path(".").rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts) or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for idx, line in enumerate(text.splitlines(), start=1):
            for pat in SECRET_PATTERNS:
                if pat.search(line):
                    errors.append(f"{path}:{idx}: potential hardcoded secret")
    return errors


def validate_json_configs() -> list[str]:
    errors: list[str] = []
    for path in JSON_CONFIG_FILES:
        if not path.exists():
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{path}: invalid JSON ({exc})")
    return errors


def validate_dockerfile() -> list[str]:
    dockerfile = Path("Dockerfile")
    if not dockerfile.exists():
        return []

    errors: list[str] = []
    if not Path(".dockerignore").exists():
        errors.append("Dockerfile exists without a companion .dockerignore file")

    text = dockerfile.read_text(encoding="utf-8")
    stages = re.split(r"(?im)^\s*FROM\s+", text)
    if len(stages) < 2:
        errors.append("Dockerfile has no valid FROM stage")
        return errors

    final_stage = stages[-1]
    if ROOT_USER_RE.search(final_stage):
        errors.append("Dockerfile final stage must not run as root (USER root / USER 0)")
    elif not NONROOT_USER_RE.search(final_stage):
        errors.append("Dockerfile final stage must declare an explicit non-root USER")

    return errors


def run_cmd(label: str, cmd: list[str]) -> bool:
    print(f"[gate] {label}: {' '.join(cmd)}")
    proc = subprocess.run(cmd, text=True)
    return proc.returncode == 0


def main() -> int:
    secret_hits = scan_secrets()
    if secret_hits:
        print("[FAIL] Secret scan failed:", file=sys.stderr)
        for hit in secret_hits:
            print(f"  - {hit}", file=sys.stderr)
        return 1

    json_errors = validate_json_configs()
    if json_errors:
        print("[FAIL] JSON config validation failed:", file=sys.stderr)
        for err in json_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    docker_errors = validate_dockerfile()
    if docker_errors:
        print("[FAIL] Dockerfile hardening validation failed:", file=sys.stderr)
        for err in docker_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    gates: list[tuple[str, list[str]]] = [
        ("ADR Index Check", ["python3", "-c", "assert __import__('pathlib').Path('docs/adr/INDEX.md').exists()"]),
    ]

    tests_dir = Path("tests")
    if tests_dir.exists():
        has_tests = any(tests_dir.rglob("test_*.py")) or any(tests_dir.rglob("*_test.py"))
        if has_tests:
            gates.append(("Pytest Suite", ["pytest", "-q"]))
        else:
            print("[skip] Pytest Suite: no test_*.py or *_test.py files found in tests/")

    python_app_dirs = [
        str(d)
        for d in (Path("app"), Path("src"))
        if d.exists() and any(d.rglob("*.py"))
    ]
    if python_app_dirs:
        if shutil.which("semgrep"):
            gates.append(
                (
                    "Semgrep SAST",
                    [
                        "semgrep",
                        "--config",
                        "p/python",
                        "--config",
                        "p/owasp-top-ten",
                        "--error",
                        "--quiet",
                        *python_app_dirs,
                    ],
                )
            )
        else:
            print("[skip] Semgrep SAST: semgrep binary not found on PATH (enforced in CI)")

    if Path("Dockerfile").exists():
        if shutil.which("trivy"):
            gates.append(
                (
                    "Trivy Config",
                    ["trivy", "config", "--severity", "CRITICAL,HIGH", "--exit-code", "1", "Dockerfile"],
                )
            )
        else:
            print("[skip] Trivy Config: trivy binary not found on PATH (enforced in CI)")

    infra_dir = Path("infra")
    if infra_dir.exists() and any(infra_dir.rglob("*.tf")):
        gates.append(("Terraform Format", ["terraform", "fmt", "-check", "-recursive", "infra"]))

        envs_dir = infra_dir / "envs"
        if envs_dir.exists():
            tf_roots = sorted(p for p in envs_dir.iterdir() if p.is_dir() and any(p.glob("*.tf")))
        else:
            tf_roots = [infra_dir] if any(infra_dir.glob("*.tf")) else []

        for root in tf_roots:
            gates.append((f"Terraform Init ({root})", ["terraform", f"-chdir={root}", "init", "-backend=false", "-input=false"]))
            gates.append((f"Terraform Validate ({root})", ["terraform", f"-chdir={root}", "validate"]))

        if Path(".tflint.hcl").exists():
            gates.append(("TFLint Init", ["tflint", "--init"]))
            gates.append(("TFLint Recursive", ["tflint", "--recursive"]))
        else:
            print("[skip] TFLint: no .tflint.hcl found at repo root")

        gates.append(("Checkov Policy", ["checkov", "-d", "infra", "--framework", "terraform", "--compact", "--quiet"]))
    elif infra_dir.exists():
        print("[skip] Terraform & Checkov: no .tf files found in infra/")

    for label, cmd in gates:
        if not run_cmd(label, cmd):
            msg = f"Gate failed: {label}"
            print(f"[FAIL] {msg}", file=sys.stderr)
            if __import__("os").getenv("GITHUB_ACTIONS") == "true":
                print(f"::error title=Verification Gate Failed::{msg}")
            return 1

    print("[PASS] All deterministic gates succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
