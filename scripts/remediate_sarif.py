#!/usr/bin/env python3
"""Read-only Gemini SARIF analyzer proposing minimal, guarded remediation edits.

Parses Trivy/Semgrep SARIF 2.1.0 reports, queries the Gemini API with read-only
context (when GEMINI_API_KEY is configured), validates all proposed file edits
against strict least-privilege path boundaries, and applies exact-match patches
for downstream verification (`scripts/verify.py`) and draft PR creation.
"""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys
from typing import Callable
import urllib.request

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
PROTECTED_PREFIXES = (
    ".git/",
    ".github/workflows/",
    ".gemini/",
    ".claude/",
    "docs/adr/",
)
PROTECTED_EXACT_FILES = {
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "scripts/verify.py",
}


@dataclass(frozen=True)
class SarifFinding:
    tool: str
    rule_id: str
    level: str
    uri: str
    start_line: int
    message: str


def parse_sarif_files(paths: list[Path]) -> list[SarifFinding]:
    """Extract deduplicated actionable findings from one or more SARIF 2.1.0 files."""
    findings: list[SarifFinding] = []
    seen: set[tuple[str, str, str, int]] = set()

    for path in paths:
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for run in data.get("runs", []):
            tool_name = run.get("tool", {}).get("driver", {}).get("name", path.stem)
            for result in run.get("results", []):
                level = str(result.get("level", "warning")).lower()
                if level not in {"error", "warning"}:
                    continue
                rule_id = str(result.get("ruleId", "unknown-rule"))
                message = str(result.get("message", {}).get("text", "")).strip()
                locations = result.get("locations") or [{}]
                phys = locations[0].get("physicalLocation", {})
                uri = str(phys.get("artifactLocation", {}).get("uri", "")).lstrip("./")
                start_line = int(phys.get("region", {}).get("startLine", 1) or 1)

                dedup_key = (tool_name, rule_id, uri, start_line)
                if dedup_key in seen:
                    continue
                seen.add(dedup_key)
                findings.append(
                    SarifFinding(
                        tool=tool_name,
                        rule_id=rule_id,
                        level=level,
                        uri=uri,
                        start_line=start_line,
                        message=message,
                    )
                )
    return findings


def validate_edit_target(repo_root: Path, rel_path: str) -> Path:
    """Enforce strict least-privilege boundaries on files an AI remediation may touch."""
    normalized = rel_path.replace("\\", "/").strip()
    if not normalized or normalized.startswith("/") or ".." in Path(normalized).parts:
        raise ValueError(f"Rejected unsafe edit path: {rel_path!r}")
    if normalized in PROTECTED_EXACT_FILES or any(
        normalized.startswith(prefix) for prefix in PROTECTED_PREFIXES
    ):
        raise ValueError(f"Rejected edit to protected security/harness file: {rel_path!r}")

    resolved_root = repo_root.resolve()
    target = (resolved_root / normalized).resolve()
    try:
        target.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(f"Edit target escapes repository root: {rel_path!r}") from exc
    if not target.is_file():
        raise ValueError(f"Edit target does not exist: {rel_path!r}")
    return target


def apply_remediation_edits(repo_root: Path, edits: list[dict[str, str]]) -> list[str]:
    """Validate all edits before mutating disk; apply exact single-match replacements."""
    planned: list[tuple[Path, str, str, str]] = []
    for edit in edits:
        rel_path = str(edit.get("path", ""))
        old_text = str(edit.get("old_text", ""))
        new_text = str(edit.get("new_text", ""))
        if not old_text:
            raise ValueError(f"Edit for {rel_path!r} must provide non-empty old_text")
        target = validate_edit_target(repo_root, rel_path)
        content = target.read_text(encoding="utf-8")
        occurrences = content.count(old_text)
        if occurrences != 1:
            raise ValueError(
                f"Edit for {rel_path!r} expected exactly 1 match for old_text, found {occurrences}"
            )
        planned.append((target, rel_path, content.replace(old_text, new_text, 1), rel_path))

    modified: list[str] = []
    for target, rel_path, updated_content, _ in planned:
        target.write_text(updated_content, encoding="utf-8")
        modified.append(rel_path)
    return modified


def build_prompt(repo_root: Path, findings: list[SarifFinding]) -> str:
    """Construct a read-only prompt containing SARIF findings and relevant file excerpts."""
    finding_lines = [
        f"- [{f.tool}] ({f.level}) {f.rule_id} at {f.uri}:{f.start_line} — {f.message}"
        for f in findings[:25]
    ]
    candidate_uris: list[str] = []
    for f in findings[:25]:
        if f.uri:
            candidate_uris.append(f.uri)
    if any("trivy" in f.tool.lower() for f in findings):
        candidate_uris.extend(["requirements.txt", "Dockerfile"])

    excerpts: list[str] = []
    seen_uris: set[str] = set()
    for uri in candidate_uris:
        if not uri or uri in seen_uris:
            continue
        seen_uris.add(uri)
        try:
            target = validate_edit_target(repo_root, uri)
        except ValueError:
            continue
        text = target.read_text(encoding="utf-8", errors="replace")[:8000]
        excerpts.append(f"### File: {uri}\n```\n{text}\n```")

    return (
        "You are a read-only DevSecOps remediation assistant. Propose the minimal, "
        "surgical code or dependency fix for the following SARIF security findings. "
        "If a finding is already remediated in the current files shown below, return an empty edits list. "
        "Do NOT suppress findings with ignore/nosemgrep comments unless genuinely false positive. "
        "Do NOT modify workflows, ADRs, or scripts/verify.py.\n\n"
        "Respond ONLY with valid JSON matching this schema:\n"
        '{"summary": "<1-2 sentence summary>", "edits": [{"path": "<repo-relative path>", '
        '"old_text": "<exact existing snippet>", "new_text": "<minimal fixed snippet>"}]}\n\n'
        "## SARIF Findings\n"
        + "\n".join(finding_lines)
        + "\n\n## Referenced Files\n"
        + "\n\n".join(excerpts)
    )


def call_gemini_api(
    prompt: str,
    *,
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    urlopen: Callable = urllib.request.urlopen,
) -> dict:
    """Invoke Gemini generateContent REST API using x-goog-api-key header (never in URL)."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    with urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    text = body["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)


def _emit_ci_annotation(level: str, title: str, message: str) -> None:
    if os.getenv("GITHUB_ACTIONS") == "true":
        clean = message.replace("\n", " ").strip()[:300]
        print(f"::{level} title={title}::{clean}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyze SARIF reports via read-only Gemini API and propose minimal fixes."
    )
    parser.add_argument(
        "--sarif",
        action="append",
        required=True,
        help="Path to a SARIF 2.1.0 report file (may be repeated).",
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root directory (default: current directory).",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
        help=f"Gemini model ID (default: {DEFAULT_GEMINI_MODEL}).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply validated minimal edits to disk.",
    )
    parser.add_argument(
        "--summary-out",
        default="",
        help="Optional path to write the remediation summary markdown.",
    )
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    findings = parse_sarif_files([Path(p) for p in args.sarif])
    if not findings:
        print("[PASS] No actionable SARIF findings to remediate.")
        _emit_ci_annotation("notice", "AI Remediation", "No actionable SARIF findings.")
        return 0

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        msg = (
            f"GEMINI_API_KEY is not configured; skipping autonomous remediation for "
            f"{len(findings)} SARIF finding(s)."
        )
        print(f"[WARN] {msg}", file=sys.stderr)
        _emit_ci_annotation("warning", "AI Remediation Skipped", msg)
        return 0

    prompt = build_prompt(repo_root, findings)
    try:
        proposal = call_gemini_api(prompt, api_key=api_key, model=args.model)
    except Exception as exc:  # noqa: BLE001
        detail = ""
        if hasattr(exc, "read"):
            try:
                detail = " | " + exc.read().decode("utf-8", errors="replace")[:200]
            except Exception:  # noqa: BLE001
                detail = ""
        err_msg = f"Gemini API call failed ({type(exc).__name__}): {exc}{detail}".replace(
            api_key, "[REDACTED]"
        )
        print(f"[FAIL] {err_msg}", file=sys.stderr)
        _emit_ci_annotation("error", "AI Remediation API Error", err_msg)
        return 1

    summary = str(proposal.get("summary", "Automated SARIF security remediation"))
    edits = proposal.get("edits", [])

    if args.summary_out:
        Path(args.summary_out).write_text(summary + "\n", encoding="utf-8")

    if not edits:
        msg = f"Gemini proposed no code edits. Summary: {summary}"
        print(f"[PASS] {msg}")
        _emit_ci_annotation("notice", "AI Remediation Result", msg)
        return 0

    if args.apply:
        try:
            modified = apply_remediation_edits(repo_root, edits)
        except ValueError as exc:
            err_msg = f"Rejected proposed edit: {exc}"
            print(f"[FAIL] {err_msg}", file=sys.stderr)
            _emit_ci_annotation("error", "AI Remediation Guardrail", err_msg)
            return 1
        msg = f"Applied minimal remediation edits to: {', '.join(modified)} ({summary})"
        print(f"[PASS] {msg}")
        _emit_ci_annotation("notice", "AI Remediation Applied", msg)
    else:
        print(json.dumps(proposal, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
