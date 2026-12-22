module "app" {
  source = "../../modules/canary-app-stack"

  environment               = var.environment
  name_prefix               = var.name_prefix
  vpc_id                    = var.vpc_id
  vpc_cidr_block            = var.vpc_cidr_block
  public_subnet_ids         = var.public_subnet_ids
  private_app_subnet_ids    = var.private_app_subnet_ids
  db_subnet_group_name      = var.db_subnet_group_name
  ecr_repository_arn        = var.ecr_repository_arn
  container_image           = var.container_image
  desired_count             = var.desired_count
  certificate_arn           = var.certificate_arn
  deletion_protection       = var.deletion_protection
  skip_final_snapshot       = var.skip_final_snapshot
  alarm_5xx_threshold       = var.alarm_5xx_threshold
  alarm_p99_latency_seconds = var.alarm_p99_latency_seconds
}
