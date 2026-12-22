"""Contract tests for Sub-slice 5b app-layer Terraform stack and demo lifecycle workflow."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INFRA_DEV = REPO_ROOT / "infra" / "envs" / "dev"


def test_app_infra_files_exist_and_pin_platform_modules_v1_1_0() -> None:
    for filename in (
        "versions.tf",
        "variables.tf",
        "main.tf",
        "outputs.tf",
        "terraform.tfvars.example",
        "backend.tfbackend.example",
    ):
        assert (INFRA_DEV / filename).is_file(), f"missing infra/envs/dev/{filename}"

    main_tf = (INFRA_DEV / "main.tf").read_text(encoding="utf-8")
    v1_1_0_sha = "cbe52e398362b97154943f724921c379aac4ba33"
    expected_modules = [
        f"guarded-security-group?ref={v1_1_0_sha}",
        f"guarded-aurora-postgres?ref={v1_1_0_sha}",
        f"guarded-alb?ref={v1_1_0_sha}",
        f"guarded-ecs-fargate?ref={v1_1_0_sha}",
        f"guarded-codedeploy-ecs?ref={v1_1_0_sha}",
    ]
    for mod in expected_modules:
        assert mod in main_tf, f"Expected pinned platform module {mod!r} in infra/envs/dev/main.tf"

    # Guardrails: CODE_DEPLOY controller, non-root 65532, canary 10%/5min, Aurora min=0
    assert 'deployment_controller_type = "CODE_DEPLOY"' in main_tf
    assert 'container_user             = "65532:65532"' in main_tf
    assert 'deployment_config_name  = "CodeDeployDefault.ECSCanary10Percent5Minutes"' in main_tf
    assert "min_capacity             = 0" in main_tf
    assert "referenced_security_group_id = module.alb_sg.security_group_id" in main_tf
    assert "referenced_security_group_id = module.app_sg.security_group_id" in main_tf


def test_versions_tf_enforces_standard_default_tags_and_pins() -> None:
    versions_tf = (INFRA_DEV / "versions.tf").read_text(encoding="utf-8")
    assert 'required_version = "~> 1.9"' in versions_tf
    assert 'version = "~> 5.0"' in versions_tf
    for tag in ("Project", "Environment", "ManagedBy", "Owner"):
        assert tag in versions_tf, f"Missing required default_tag {tag!r}"


def test_demo_lifecycle_workflow_uses_oidc_and_no_auto_approve() -> None:
    wf = (REPO_ROOT / ".github" / "workflows" / "infra-demo-lifecycle.yml").read_text(
        encoding="utf-8"
    )
    assert "id-token: write" in wf
    assert "aws-actions/configure-aws-credentials@v4" in wf
    assert "validate_immutable_digest_ref" in wf
    assert "-out=tfplan" in wf
    assert "-auto-approve" not in wf
    for action in ("plan", "spin-up", "teardown"):
        assert f"- {action}" in wf
