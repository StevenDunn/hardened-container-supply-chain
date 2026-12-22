"""Contract and negative security tests for shift-left CI and Gemini SARIF remediation."""

import io
import json
from pathlib import Path
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import remediate_sarif  # noqa: E402


def _write_sample_sarif(path: Path) -> None:
    sarif = {
        "version": "2.1.0",
        "runs": [
            {
                "tool": {"driver": {"name": "Semgrep"}},
                "results": [
                    {
                        "ruleId": "python.lang.security.audit.insecure-transport",
                        "level": "error",
                        "message": {"text": "Use HTTPS instead of HTTP."},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": "app/sample.py"},
                                    "region": {"startLine": 3},
                                }
                            }
                        ],
                    },
                    # Duplicate should be deduplicated
                    {
                        "ruleId": "python.lang.security.audit.insecure-transport",
                        "level": "error",
                        "message": {"text": "Use HTTPS instead of HTTP."},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": "app/sample.py"},
                                    "region": {"startLine": 3},
                                }
                            }
                        ],
                    },
                    # Informational note should be ignored
                    {
                        "ruleId": "info-only",
                        "level": "note",
                        "message": {"text": "Informational"},
                        "locations": [],
                    },
                ],
            }
        ],
    }
    path.write_text(json.dumps(sarif), encoding="utf-8")


def test_parse_sarif_extracts_deduplicated_actionable_findings(tmp_path: Path) -> None:
    sarif_file = tmp_path / "semgrep.sarif"
    _write_sample_sarif(sarif_file)

    findings = remediate_sarif.parse_sarif_files([sarif_file])
    assert len(findings) == 1
    assert findings[0].tool == "Semgrep"
    assert findings[0].rule_id == "python.lang.security.audit.insecure-transport"
    assert findings[0].uri == "app/sample.py"
    assert findings[0].start_line == 3


def test_remediate_sarif_warns_and_skips_when_api_key_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sarif_file = tmp_path / "trivy.sarif"
    _write_sample_sarif(sarif_file)

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")

    exit_code = remediate_sarif.main(["--sarif", str(sarif_file), "--repo-root", str(tmp_path)])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "GEMINI_API_KEY is not configured" in captured.err
    assert "::warning title=AI Remediation Skipped::" in captured.out


def test_remediate_sarif_applies_minimal_edit_from_mocked_gemini(tmp_path: Path) -> None:
    app_dir = tmp_path / "app"
    app_dir.mkdir()
    target = app_dir / "sample.py"
    target.write_text('URL = "http://example.com"\n', encoding="utf-8")

    proposal = {
        "summary": "Upgrade insecure HTTP URL to HTTPS.",
        "edits": [
            {
                "path": "app/sample.py",
                "old_text": 'URL = "http://example.com"',
                "new_text": 'URL = "https://example.com"',
            }
        ],
    }

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self) -> bytes:
            body = {"candidates": [{"content": {"parts": [{"text": json.dumps(proposal)}]}}]}
            return json.dumps(body).encode("utf-8")

    parsed = remediate_sarif.call_gemini_api(
        "test prompt",
        api_key="test-key-not-real",
        urlopen=lambda *_args, **_kwargs: FakeResp(),
    )
    modified = remediate_sarif.apply_remediation_edits(tmp_path, parsed["edits"])
    assert modified == ["app/sample.py"]
    assert target.read_text(encoding="utf-8") == 'URL = "https://example.com"\n'


def test_negative_remediation_rejects_traversal_and_protected_files(tmp_path: Path) -> None:
    # Create dummy protected files so existence checks don't mask boundary checks
    for rel in (
        ".github/workflows/verify.yml",
        "scripts/verify.py",
        "AGENTS.md",
        "docs/adr/ADR-0001-harness.md",
    ):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("protected\n", encoding="utf-8")

    for forbidden in (
        "../../etc/passwd",
        "/etc/passwd",
        ".github/workflows/verify.yml",
        "scripts/verify.py",
        "AGENTS.md",
        "docs/adr/ADR-0001-harness.md",
    ):
        with pytest.raises(ValueError, match="Rejected"):
            remediate_sarif.validate_edit_target(tmp_path, forbidden)


def test_supply_chain_and_remediation_workflow_contracts() -> None:
    supply_chain = (REPO_ROOT / ".github" / "workflows" / "supply-chain.yml").read_text(
        encoding="utf-8"
    )
    for expected in (
        "gitleaks detect",
        "semgrep",
        "semgrep.sarif",
        "check_image_size.py",
        "syft",
        "cyclonedx-json=sbom.cdx.json",
        "trivy image",
        "--severity CRITICAL,HIGH",
        "--exit-code 1",
        "cosign sign --yes",
        "verify_image_signature.py",
        "actions/attest-build-provenance@v2",
        "id-token: write",
        "attestations: write",
    ):
        assert expected in supply_chain, f"Missing {expected!r} in supply-chain.yml"

    remediation = (REPO_ROOT / ".github" / "workflows" / "ai-sarif-remediation.yml").read_text(
        encoding="utf-8"
    )
    for expected in (
        "remediate_sarif.py",
        "GEMINI_API_KEY",
        "python3 scripts/verify.py",
        "gh pr create",
        "--draft",
    ):
        assert expected in remediation, f"Missing {expected!r} in ai-sarif-remediation.yml"


def test_agent_harness_v0_2_0_skills_synced() -> None:
    for skill in (
        "skills/terraform-guardrails/SKILL.md",
        "skills/python-fastapi-guardrails/SKILL.md",
        "skills/container-supply-chain-guardrails/SKILL.md",
    ):
        assert (REPO_ROOT / skill).is_file(), f"Missing synced skill: {skill}"


def test_trivy_findings_include_requirements_and_dockerfile_in_prompt(tmp_path: Path) -> None:
    (tmp_path / "requirements.txt").write_text("pg8000==1.31.2\n", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM scratch\nUSER 65532:65532\n", encoding="utf-8")

    finding = remediate_sarif.SarifFinding(
        tool="Trivy",
        rule_id="CVE-2025-61385",
        level="error",
        uri="usr/local/lib/python3.12/site-packages/pg8000-1.31.2.dist-info/METADATA",
        start_line=1,
        message="Upgrade pg8000 to 1.31.5",
    )
    prompt = remediate_sarif.build_prompt(tmp_path, [finding])
    assert "### File: requirements.txt" in prompt
    assert "pg8000==1.31.2" in prompt
    assert "### File: Dockerfile" in prompt


def test_call_gemini_api_sends_key_in_header_not_url() -> None:
    captured_req = {}

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self) -> bytes:
            body = {"candidates": [{"content": {"parts": [{"text": '{"summary":"ok","edits":[]}'}]}}]}
            return json.dumps(body).encode("utf-8")

    def fake_urlopen(req, timeout=60):
        captured_req["url"] = req.full_url
        captured_req["headers"] = dict(req.header_items())
        return FakeResp()

    remediate_sarif.call_gemini_api("hi", api_key="secret-test-key", urlopen=fake_urlopen)
    assert "secret-test-key" not in captured_req["url"]
    assert captured_req["headers"].get("X-goog-api-key") == "secret-test-key"
