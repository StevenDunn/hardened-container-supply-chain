"""Repository foundation and agent-harness contract tests."""

from pathlib import Path
import json
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_agent_contract_symlinks() -> None:
    agents_md = REPO_ROOT / "AGENTS.md"
    assert agents_md.is_file()
    for alias in ("CLAUDE.md", "GEMINI.md"):
        link = REPO_ROOT / alias
        assert link.is_symlink(), f"{alias} must remain a symlink to AGENTS.md"
        assert link.resolve() == agents_md.resolve()


def test_adr_index_and_files_exist() -> None:
    index_path = REPO_ROOT / "docs" / "adr" / "INDEX.md"
    assert index_path.is_file()
    index_text = index_path.read_text(encoding="utf-8")

    expected_adrs = [
        "ADR-0001-harness.md",
        "ADR-0002-supply-chain-and-canary-architecture.md",
        "ADR-0003-platform-boundary-and-cost-guardrails.md",
    ]
    for filename in expected_adrs:
        assert filename in index_text, f"{filename} missing from docs/adr/INDEX.md"
        assert (REPO_ROOT / "docs" / "adr" / filename).is_file()


def test_verify_workflow_targets_main_branch() -> None:
    workflow = (REPO_ROOT / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8")
    assert "branches: [main]" in workflow
    assert "python3 scripts/verify.py" in workflow


def test_agent_hook_configs_are_valid_json() -> None:
    for rel in (".gemini/hooks.json", ".claude/settings.json"):
        data = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))
        assert "hooks" in data


def test_tflint_config_exists_and_pins_aws_ruleset() -> None:
    tflint = (REPO_ROOT / ".tflint.hcl").read_text(encoding="utf-8")
    assert 'plugin "aws"' in tflint
    assert 'plugin "terraform"' in tflint


def test_verify_script_secret_scanner_detects_aws_key_pattern() -> None:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import verify  # noqa: PLC0415

    fake_key = "AKIA" + "0123456789ABCDEF"
    assert any(pat.search(fake_key) for pat in verify.SECRET_PATTERNS)
