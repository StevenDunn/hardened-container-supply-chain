# Project Engineering Contract

## Operating Rules
1. **Plan Before Edit:** Before modifying files, write or update the active plan in `specs/changes/<slug>.md` with target files, invariants, and rollback steps.
2. **Spec & ADR Discipline:** Architectural choices require an entry in `docs/adr/INDEX.md` before implementation. Never overwrite accepted ADRs; append a superseding ADR.
3. **Fail-Closed Verification:** Run `python3 scripts/verify.py` before finishing any task. Do not bypass linters, policy checks, or secret scans.
4. **Least Privilege, Tagging & Safety:** Never hardcode AWS credentials, account IDs, or long-lived IAM keys. Use OIDC federation, least-privilege IAM policies, and standard provider `default_tags` (`Project`, `Environment`, `ManagedBy`, `Owner`).
5. **Draft Pull Requests:** Open all pull requests as drafts (`--draft`) by default unless explicitly asked to mark them ready for review.
6. **Portability & No Hardcoded Personal Identity:** Always assume this repository can be forked or deployed by someone else. Never hardcode personal usernames, GitHub org/repo IDs, or owner defaults into committed code, workflows, or Terraform variable defaults; use dynamic context (`${GITHUB_REPOSITORY}`), generic defaults (`"platform-engineering"`, `""`), and gitignored `terraform.tfvars` / GitHub Environment variables.

## Commands
- Verify all gates: `python3 scripts/verify.py`
- Terraform check: `terraform fmt -check -recursive && terraform validate`
- Lint check (when `.tflint.hcl` exists): `tflint --init && tflint --recursive`
- Policy check: `checkov -d infra/ --framework terraform --compact`

## Progressive Context
- Current capabilities: `specs/capabilities/`
- Domain workflows: `skills/<skill-name>/SKILL.md` (read only when task matches)
- Decisions: `docs/adr/INDEX.md`
