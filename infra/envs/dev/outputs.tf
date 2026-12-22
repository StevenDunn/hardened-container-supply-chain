output "alb_dns_name" {
  description = "DNS name of the canary Application Load Balancer."
  value       = module.alb.alb_dns_name
}

output "alb_url" {
  description = "Base URL of the canary Application Load Balancer."
  value       = var.certificate_arn != "" ? "https://${module.alb.alb_dns_name}" : "http://${module.alb.alb_dns_name}"
}

output "ecs_cluster_name" {
  description = "Name of the app-layer ECS Fargate cluster."
  value       = module.ecs.cluster_name
}

output "ecs_service_name" {
  description = "Name of the CodeDeploy-managed ECS Fargate service."
  value       = module.ecs.service_name
}

output "ecs_task_definition_arn" {
  description = "ARN of the hardened ECS Fargate task definition."
  value       = module.ecs.task_definition_arn
}

output "codedeploy_app_name" {
  description = "Name of the AWS CodeDeploy ECS application."
  value       = module.codedeploy.app_name
}

output "codedeploy_deployment_group_name" {
  description = "Name of the AWS CodeDeploy canary deployment group."
  value       = module.codedeploy.deployment_group_name
}

output "aurora_endpoint" {
  description = "Writer endpoint for the Aurora Serverless v2 PostgreSQL cluster."
  value       = module.aurora.endpoint
}

output "aurora_secret_arn" {
  description = "ARN of the Secrets Manager secret holding Aurora master credentials."
  value       = module.aurora.master_user_secret_arn
}

output "alarm_names" {
  description = "CloudWatch Alarm names wired to CodeDeploy automatic rollback."
  value       = module.alb.alarm_names
}
