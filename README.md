# Agent Harness

A framework-free, spec-driven repository template for AI coding agents (`agy` / Gemini CLI and Claude Code) with deterministic, fail-closed verification gates.

## Repository Structure

```text
.
├── AGENTS.md                        # Root engineering contract (<150 lines)
├── CLAUDE.md -> AGENTS.md           # Symlink for Claude Code
├── GEMINI.md -> AGENTS.md           # Symlink for agy / Gemini CLI
├── .gemini/
│   └── hooks.json                   # Pre/post-tool guardrail hooks for agy
├── .claude/
│   └── settings.json                # Mirror permissions & hooks for Claude Code
├── .github/
│   └── workflows/
│       └── verify.yml               # CI enforcement running scripts/verify.py
├── skills/                          # Progressive-disclosure domain workflows (agentskills.io)
│   └── terraform-guardrails/
│       └── SKILL.md
├── specs/
│   ├── capabilities/                # Living system baselines
│   └── changes/                     # Active delta specs & execution plans
├── docs/
│   └── adr/
│       ├── INDEX.md                 # Append-only Architecture Decision Record index
│       ├── INDEX.md.jinja           # Renders clean ADR-0001-only INDEX.md for new repos
│       ├── ADR-0001-harness.md      # Shared baseline ADR copied to downstream repos
│       └── ADR-0002-copier-template-sync.md  # Template-only ADR (excluded by Copier)
├── scripts/
│   └── verify.py                    # Single-command deterministic verification gate
├── copier.yaml                      # Copier template config (excluded from generated repos)
├── {{_copier_conf.answers_file}}.jinja  # Renders .copier-answers.yml for copier update
├── infra/                           # Terraform environments & modules
└── tests/                           # Automated test suite (pytest)
```

## Core Operating Principles

* **Single Root Contract (`AGENTS.md`):** Shared instructions symlinked to `CLAUDE.md` and `GEMINI.md` so both CLIs follow identical rules without duplicating context.
* **Plan Before Edit (`specs/`):** Write or update a delta spec in `specs/changes/<slug>.md` with target files, invariants, and teardown/rollback steps before modifying code.
* **Append-Only Decisions (`docs/adr/`):** Log architectural choices in `docs/adr/INDEX.md` before implementation. Accepted ADRs are immutable; supersede rather than overwrite.
* **Progressive Disclosure (`skills/`):** Keep domain-specific rules (such as `skills/terraform-guardrails/SKILL.md`) out of the root prompt until a task matches.
* **Fail-Closed Gates (`scripts/verify.py` + hooks):** Block destructive commands (`terraform apply -auto-approve`, `terraform destroy -auto-approve`, static IAM key creation) pre-execution and run secret scans, JSON config validation, ADR checks, `terraform fmt`/`validate`, `checkov`, and `pytest` automatically after edits and in CI.

## Bootstrapping a New Project

Install [Copier](https://copier.readthedocs.io/) (`>=9.0.0`), scaffold a new repository from `agent-harness` (instead of GitHub's "Use this template", so template-only files are excluded and `.copier-answers.yml` is generated), push it to GitHub, and run the local verification gate:

```bash
copier copy gh:StevenDunn/agent-harness <new-repo-name>
cd <new-repo-name>
git init && git add -A && git commit -m "Initial commit from agent-harness"
gh repo create <new-repo-name> --private --source=. --remote=origin --push
python3 scripts/verify.py
```

## Syncing Harness Updates

Copier records the template version and answers in `.copier-answers.yml`. Whenever a new SemVer tag (e.g., `v0.1.0`, `v0.2.0`) is pushed to `agent-harness`, pull harness updates into any downstream repository with a clean working tree:

```bash
copier check-update
copier update
python3 scripts/verify.py
```

Project-owned files (`README.md`, `docs/adr/INDEX.md`) are protected via `_skip_if_exists`, and `CLAUDE.md`/`GEMINI.md` symlinks are preserved automatically.

To adopt Copier in an existing repository created before `.copier-answers.yml` tracking (e.g., via GitHub Templates), run `copier copy gh:StevenDunn/agent-harness .` once inside the repo to generate `.copier-answers.yml` and commit it.

### Releasing a Harness Version

After merging changes to `main` in `agent-harness`, tag the release so `copier update` resolves it:

```bash
git tag v0.1.0
git push origin v0.1.0
```

## Verification Gate

Run `python3 scripts/verify.py` locally at any time. Gates execute cheapest-first and skip optional toolchains (`infra/`, `tests/`) until files exist in those directories.