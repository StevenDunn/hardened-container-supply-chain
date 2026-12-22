output "alb_dns_name" {
  description = "DNS name of the canary Application Load Balancer."
  value       = module.app.alb_dns_name
}

output "alb_url" {
  description = "Base URL of the canary Application Load Balancer."
  value       = module.app.alb_url
}

output "ecs_cluster_name" {
  description = "Name of the app-layer ECS Fargate cluster."
  value       = module.app.ecs_cluster_name
}

output "ecs_service_name" {
  description = "Name of the CodeDeploy-managed ECS Fargate service."
  value       = module.app.ecs_service_name
}

output "ecs_task_definition_arn" {
  description = "ARN of the hardened ECS Fargate task definition."
  value       = module.app.ecs_task_definition_arn
}

output "codedeploy_app_name" {
  description = "Name of the AWS CodeDeploy ECS application."
  value       = module.app.codedeploy_app_name
}

output "codedeploy_deployment_group_name" {
  description = "Name of the AWS CodeDeploy canary deployment group."
  value       = module.app.codedeploy_deployment_group_name
}

output "aurora_endpoint" {
  description = "Writer endpoint for the Aurora Serverless v2 PostgreSQL cluster."
  value       = module.app.aurora_endpoint
}

output "aurora_secret_arn" {
  description = "ARN of the Secrets Manager secret holding Aurora master credentials."
  value       = module.app.aurora_secret_arn
}

output "alarm_names" {
  description = "CloudWatch Alarm names wired to CodeDeploy automatic rollback."
  value       = module.app.alarm_names
}
