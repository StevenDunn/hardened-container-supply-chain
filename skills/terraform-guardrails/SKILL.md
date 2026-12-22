---
name: terraform-guardrails
description: Author, review, or modify Terraform infrastructure modules, IAM policies, OIDC federation, and CI/CD policy gates for AWS. Use whenever creating or editing `.tf` files, infrastructure plans, or deployment workflows.
---

# Terraform & AWS Guardrails Workflow

## Non-Negotiable Constraints (Anti-Patterns)
- **No static credentials:** Never generate `aws_iam_access_key` resources or hardcode `AKIA...`/`ASIA...` keys, account IDs, or secrets in `.tf`, `.tfvars`, or workflow files. Authenticate CI/CD exclusively via GitHub Actions OIDC (`token.actions.githubusercontent.com`) scoped to explicit branch or environment `sub` claims (preferring immutable owner/repo IDs: `repo:ORG@ORG_ID/REPO@REPO_ID:...`).
- **No wildcard IAM actions or resources:** Reject `Action = "*"` or `Resource = "*"` unless an AWS service action genuinely does not support resource-level permissions (document the exact exception inline).
- **No public ingress or storage:** S3 buckets must enforce `aws_s3_bucket_public_access_block` (all four flags `true`), SSE-KMS or AES256 default encryption, and TLS-only bucket policies. Security groups must not expose `0.0.0.0/0` or `::/0` on management/data ports (`22`, `3389`, `5432`, `6379`, `3306`, `27017`).
- **No unapproved applies:** Never run `terraform apply -auto-approve` or `terraform destroy -auto-approve`. Produce a saved plan (`terraform plan -out=tfplan`) and pause for explicit human review.
- **Pinned versions & tagging:** Pin required Terraform and provider versions in `versions.tf` using pessimistic constraints (`~>`). Apply standard `default_tags` (`Project`, `Environment`, `ManagedBy = "terraform"`, `Owner`) at the provider level.
- **Portable, generic defaults:** Never hardcode personal usernames, GitHub org/repo IDs, or personal `owner` names as Terraform variable defaults; default identity inputs to `""` (or generic `"platform-engineering"`) and supply account/repo-specific values via gitignored `terraform.tfvars` or CI variables.

## Execution Workflow
1. **Plan First:** Confirm an active delta spec exists in `specs/changes/<slug>.md` listing target AWS resources, IAM boundaries, and teardown steps before creating or editing `.tf` files.
2. **Module Structure:** Separate root environments (`infra/envs/<env>/`) from reusable, opinionated modules (`infra/modules/<name>/`). Every module requires `versions.tf`, `variables.tf` (with `description`, `type`, and `validation` blocks), `outputs.tf`, and `main.tf`.
3. **Format, Lint & Validate:**
   ```bash
   terraform fmt -recursive infra/
   terraform -chdir=infra/envs/dev init -backend=false
   terraform -chdir=infra/envs/dev validate
   tflint --init && tflint --recursive
   ```

## Using Checkov Effectively
1. **Run scoped & readable checks:** Execute Checkov against the target Terraform directory using `--framework terraform --compact --quiet` so output highlights only failed checks without wall-of-text snippets.
2. **Fix real risks first:** Prioritize and resolve findings around public ingress, missing S3 public-access blocks, unencrypted storage/databases, IMDSv2 enforcement, and wildcard IAM permissions before touching anything else.
3. **Never blanket-skip to pass:** Do not add broad skips or suppress checks merely to force a passing exit code. Fix the underlying Terraform configuration whenever practical.
4. **Document narrow exceptions only:** Only add an inline `#checkov:skip=<ID>:<justification>` comment when a control is structurally inapplicable (such as an access-log target bucket needing logging itself), and record the exception in `specs/changes/<slug>.md`.

## If Validation, TFLint, or Checkov Fail
1. Read the exact rule ID (e.g., `CKV_AWS_18` or `terraform_required_providers`) and resource address.
2. Fix the root security or quality control in Terraform rather than adding skip annotations.
