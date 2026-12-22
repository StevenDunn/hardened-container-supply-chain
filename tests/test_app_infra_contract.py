"""Contract tests for multi-environment (dev/staging/prod) app-layer Terraform and lifecycle workflow."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
STACK_MODULE = REPO_ROOT / "infra" / "modules" / "canary-app-stack"
V1_1_0_SHA = "cbe52e398362b97154943f724921c379aac4ba33"


def test_reusable_canary_app_stack_pins_platform_modules_by_commit_sha() -> None:
    for filename in ("versions.tf", "variables.tf", "main.tf", "outputs.tf"):
        assert (STACK_MODULE / filename).is_file(), f"missing canary-app-stack/{filename}"

    main_tf = (STACK_MODULE / "main.tf").read_text(encoding="utf-8")
    expected_modules = [
        f"guarded-security-group?ref={V1_1_0_SHA}",
        f"guarded-aurora-postgres?ref={V1_1_0_SHA}",
        f"guarded-alb?ref={V1_1_0_SHA}",
        f"guarded-ecs-fargate?ref={V1_1_0_SHA}",
        f"guarded-codedeploy-ecs?ref={V1_1_0_SHA}",
    ]
    for mod in expected_modules:
        assert mod in main_tf, f"Expected pinned platform module {mod!r} in canary-app-stack/main.tf"

    assert 'deployment_controller_type = "CODE_DEPLOY"' in main_tf
    assert 'container_user             = "65532:65532"' in main_tf
    assert 'deployment_config_name  = "CodeDeployDefault.ECSCanary10Percent5Minutes"' in main_tf
    assert "min_capacity             = 0" in main_tf
    assert "referenced_security_group_id = module.alb_sg.security_group_id" in main_tf
    assert "referenced_security_group_id = module.app_sg.security_group_id" in main_tf


def test_all_workload_environments_exist_with_proper_defaults() -> None:
    for env in ("dev", "staging", "prod"):
        env_dir = REPO_ROOT / "infra" / "envs" / env
        for filename in (
            "versions.tf",
            "variables.tf",
            "main.tf",
            "outputs.tf",
            "terraform.tfvars.example",
            "backend.tfbackend.example",
        ):
            assert (env_dir / filename).is_file(), f"missing infra/envs/{env}/{filename}"

        versions_tf = (env_dir / "versions.tf").read_text(encoding="utf-8")
        assert 'required_version = "~> 1.9"' in versions_tf
        assert 'version = "~> 5.0"' in versions_tf
        for tag in ("Project", "Environment", "ManagedBy", "Owner"):
            assert tag in versions_tf, f"Missing required default_tag {tag!r} in {env}"

        main_tf = (env_dir / "main.tf").read_text(encoding="utf-8")
        assert 'source = "../../modules/canary-app-stack"' in main_tf

        backend = (env_dir / "backend.tfbackend.example").read_text(encoding="utf-8")
        assert f"apps/hardened-container-supply-chain/{env}/terraform.tfstate" in backend

    # Production enforces data/deletion protection by default
    prod_vars = (REPO_ROOT / "infra" / "envs" / "prod" / "variables.tf").read_text(encoding="utf-8")
    assert 'default     = "hcsc-prod"' in prod_vars
    assert 'variable "deletion_protection"' in prod_vars
    assert "default     = true" in prod_vars.split('variable "deletion_protection"')[1].split("}")[0]
    assert "default     = false" in prod_vars.split('variable "skip_final_snapshot"')[1].split("}")[0]


def test_demo_lifecycle_workflow_supports_all_envs_oidc_and_no_auto_approve() -> None:
    wf = (REPO_ROOT / ".github" / "workflows" / "infra-demo-lifecycle.yml").read_text(
        encoding="utf-8"
    )
    assert "id-token: write" in wf
    assert "aws-actions/configure-aws-credentials@v4" in wf
    assert "validate_immutable_digest_ref" in wf
    assert "-out=tfplan" in wf
    assert "-auto-approve" not in wf
    for env in ("dev", "staging", "prod"):
        assert f"- {env}" in wf
    for action in ("plan", "spin-up", "teardown"):
        assert f"- {action}" in wf
