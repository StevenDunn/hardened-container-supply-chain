---
### `docs/adr/ADR-0001-harness.md`

# ADR-0001: Shared Spec-Driven Agent Harness & Fail-Closed Gates

- **Status:** Accepted
- **Date:** 2026-12-11
- **Deciders:** Steven Dunn

## Context
AI coding agents (`agy` / Gemini CLI and Claude Code) accelerate boilerplate and infrastructure authoring, but stateless sessions can drift from architectural constraints, over-modify unrelated files, or introduce insecure cloud defaults when relying solely on prompt instructions. We need a single, framework-free repository harness that works identically across both CLIs and enforces hard boundaries deterministically.

## Decision
1. **Single Root Contract (`AGENTS.md`):** Maintain one concise (<150 lines) root instruction file (`AGENTS.md`) with symlinks (`CLAUDE.md` and `GEMINI.md`) so both tools consume identical operating rules without context bloat.
2. **Spec-Driven Context (`specs/`):** Separate living system baselines (`specs/capabilities/`) from active work (`specs/changes/<slug>.md`). Agents must write or update a delta plan before editing code.
3. **Progressive-Disclosure Skills (`skills/`):** Package reusable domain workflows (such as `skills/terraform-guardrails/SKILL.md`) following the `agentskills.io` `SKILL.md` format so specialized rules load on demand rather than crowding every prompt.
4. **Append-Only ADR Trail (`docs/adr/`):** Record architectural decisions in `docs/adr/INDEX.md` and individual `ADR-NNNN-<slug>.md` files. Accepted ADRs are immutable; changes require a new superseding ADR.
5. **Fail-Closed Deterministic Gates (`scripts/verify.py` + `hooks.json`):** Enforce fast, repeatable checks (secret scanning, ADR index presence, `terraform fmt`/`validate`, `checkov`, `pytest`) via a single entry-point script wired into post-edit hooks and CI, paired with pre-tool hooks blocking destructive commands (`terraform apply -auto-approve`, static IAM key creation).

## Consequences
- **Positive:** Consistent behavior between `agy` and Claude Code; repeatable, portable template layout for new repositories; catches credential leaks and insecure IaC before human review.
- **Negative:** Requires writing a short delta spec in `specs/changes/` and maintaining `verify.py` gates before implementing features, adding minor upfront friction for trivial edits.
- **Alternatives Rejected:**
  - *Heavy orchestration frameworks (LangGraph/CrewAI):* Unnecessary runtime complexity for local CLI-driven repo development.
  - *Prompt-only rules without `verify.py` or hooks:* Non-deterministic; models can ignore soft instructions under long context windows.
