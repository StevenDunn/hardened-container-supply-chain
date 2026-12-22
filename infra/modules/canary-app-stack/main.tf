module "alb_sg" {
  source = "git::https://github.com/StevenDunn/platform-guardrails-aws.git//infra/modules/guarded-security-group?ref=cbe52e398362b97154943f724921c379aac4ba33" # v1.1.0

  name                     = "${var.name_prefix}-alb-sg"
  description              = "Public HTTP/HTTPS ingress for the canary ALB and egress to app port 8000."
  vpc_id                   = var.vpc_id
  allow_public_web_ingress = true

  ingress_rules = {
    public_http = {
      description = "Allow public HTTP traffic to ALB"
      ip_protocol = "tcp"
      from_port   = 80
      to_port     = 80
      cidr_ipv4   = "0.0.0.0/0"
    }
    public_https = {
      description = "Allow public HTTPS traffic to ALB"
      ip_protocol = "tcp"
      from_port   = 443
      to_port     = 443
      cidr_ipv4   = "0.0.0.0/0"
    }
  }

  egress_rules = {
    alb_to_app = {
      description = "Forward traffic from ALB to private app tasks on port 8000"
      ip_protocol = "tcp"
      from_port   = 8000
      to_port     = 8000
      cidr_ipv4   = var.vpc_cidr_block
    }
  }
}

module "app_sg" {
  source = "git::https://github.com/StevenDunn/platform-guardrails-aws.git//infra/modules/guarded-security-group?ref=cbe52e398362b97154943f724921c379aac4ba33" # v1.1.0

  name        = "${var.name_prefix}-app-sg"
  description = "Least-privilege SG for FastAPI Fargate tasks accepting port 8000 only from ALB SG."
  vpc_id      = var.vpc_id

  ingress_rules = {
    from_alb = {
      description                  = "Allow traffic exclusively from the canary ALB security group"
      ip_protocol                  = "tcp"
      from_port                    = 8000
      to_port                      = 8000
      referenced_security_group_id = module.alb_sg.security_group_id
    }
  }

  egress_rules = {
    to_aurora = {
      description = "Allow TLS PostgreSQL connections to private data subnets"
      ip_protocol = "tcp"
      from_port   = 5432
      to_port     = 5432
      cidr_ipv4   = var.vpc_cidr_block
    }
    aws_https = {
      description = "Allow outbound HTTPS for ECR pulls, Secrets Manager, and CloudWatch Logs"
      ip_protocol = "tcp"
      from_port   = 443
      to_port     = 443
      cidr_ipv4   = "0.0.0.0/0"
    }
  }
}

module "db_sg" {
  source = "git::https://github.com/StevenDunn/platform-guardrails-aws.git//infra/modules/guarded-security-group?ref=cbe52e398362b97154943f724921c379aac4ba33" # v1.1.0

  name        = "${var.name_prefix}-db-sg"
  description = "Least-privilege SG for Aurora Serverless v2 accepting PostgreSQL 5432 only from App SG."
  vpc_id      = var.vpc_id

  ingress_rules = {
    from_app = {
      description                  = "Allow PostgreSQL 5432 exclusively from FastAPI Fargate tasks"
      ip_protocol                  = "tcp"
      from_port                    = 5432
      to_port                      = 5432
      referenced_security_group_id = module.app_sg.security_group_id
    }
  }
}

module "aurora" {
  source = "git::https://github.com/StevenDunn/platform-guardrails-aws.git//infra/modules/guarded-aurora-postgres?ref=cbe52e398362b97154943f724921c379aac4ba33" # v1.1.0

  cluster_identifier       = "${var.name_prefix}-aurora"
  database_name            = "supplychain"
  master_username          = "supplychain_app"
  db_subnet_group_name     = var.db_subnet_group_name
  vpc_security_group_ids   = [module.db_sg.security_group_id]
  min_capacity             = 0
  max_capacity             = 1
  seconds_until_auto_pause = 300
  deletion_protection      = var.deletion_protection
  skip_final_snapshot      = var.skip_final_snapshot
}

module "alb" {
  source = "git::https://github.com/StevenDunn/platform-guardrails-aws.git//infra/modules/guarded-alb?ref=cbe52e398362b97154943f724921c379aac4ba33" # v1.1.0

  name                       = "${var.name_prefix}-alb"
  vpc_id                     = var.vpc_id
  subnet_ids                 = var.public_subnet_ids
  security_group_ids         = [module.alb_sg.security_group_id]
  target_port                = 8000
  health_check_path          = "/healthz"
  certificate_arn            = var.certificate_arn
  enable_deletion_protection = var.deletion_protection
  alarm_5xx_threshold        = var.alarm_5xx_threshold
  alarm_p99_latency_seconds  = var.alarm_p99_latency_seconds
}

module "ecs" {
  source = "git::https://github.com/StevenDunn/platform-guardrails-aws.git//infra/modules/guarded-ecs-fargate?ref=cbe52e398362b97154943f724921c379aac4ba33" # v1.1.0

  name_prefix                = var.name_prefix
  private_subnet_ids         = var.private_app_subnet_ids
  security_group_ids         = [module.app_sg.security_group_id]
  container_name             = "app"
  container_image            = var.container_image
  container_port             = 8000
  container_user             = "65532:65532"
  desired_count              = var.desired_count
  deployment_controller_type = "CODE_DEPLOY"
  ecr_repository_arns        = [var.ecr_repository_arn]
  secret_arns                = [module.aurora.master_user_secret_arn]

  container_environment = {
    APP_ENV = var.environment
    DB_HOST = module.aurora.endpoint
    DB_PORT = tostring(module.aurora.port)
    DB_NAME = module.aurora.database_name
  }

  container_secrets = {
    DB_CREDENTIALS_JSON = module.aurora.master_user_secret_arn
  }

  load_balancers = [
    {
      target_group_arn = module.alb.blue_target_group_arn
      container_name   = "app"
      container_port   = 8000
    }
  ]
}

module "codedeploy" {
  source = "git::https://github.com/StevenDunn/platform-guardrails-aws.git//infra/modules/guarded-codedeploy-ecs?ref=cbe52e398362b97154943f724921c379aac4ba33" # v1.1.0

  app_name                = "${var.name_prefix}-codedeploy"
  deployment_group_name   = "${var.name_prefix}-canary"
  ecs_cluster_name        = module.ecs.cluster_name
  ecs_service_name        = module.ecs.service_name
  prod_listener_arn       = module.alb.prod_listener_arn
  blue_target_group_name  = module.alb.blue_target_group_name
  green_target_group_name = module.alb.green_target_group_name
  deployment_config_name  = "CodeDeployDefault.ECSCanary10Percent5Minutes"
  alarm_names             = module.alb.alarm_names
}
