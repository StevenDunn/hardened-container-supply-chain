variable "aws_region" {
  description = "AWS region for the ephemeral app-layer canary delivery stack."
  type        = string
  default     = "us-east-1"
  nullable    = false
}

variable "environment" {
  description = "Workload environment name (dev, staging, or prod)."
  type        = string
  default     = "staging"
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "owner" {
  description = "Owner tag applied to all app-layer resources."
  type        = string
  default     = "platform-engineering"
  nullable    = false
}

variable "name_prefix" {
  description = "Short lowercase prefix (3-20 chars) for app-layer ALB, ECS, Aurora, and CodeDeploy resources."
  type        = string
  default     = "hcsc-staging"
  nullable    = false

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.name_prefix))
    error_message = "name_prefix must be 3-20 lowercase alphanumeric characters or hyphens, starting with a letter."
  }
}

variable "vpc_id" {
  description = "VPC ID exported by platform-guardrails-aws infra/envs/<env>."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^vpc-[0-9a-f]+$", var.vpc_id))
    error_message = "vpc_id must be a valid AWS VPC ID (vpc-...)."
  }
}

variable "vpc_cidr_block" {
  description = "Primary IPv4 CIDR block exported by platform-guardrails-aws infra/envs/<env>."
  type        = string
  nullable    = false

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr_block))
    error_message = "vpc_cidr_block must be a valid IPv4 CIDR block."
  }
}

variable "public_subnet_ids" {
  description = "Public subnet IDs exported by platform-guardrails-aws for the internet-facing ALB."
  type        = list(string)
  nullable    = false

  validation {
    condition     = length(var.public_subnet_ids) >= 2
    error_message = "public_subnet_ids must include at least two subnets in distinct AZs."
  }
}

variable "private_app_subnet_ids" {
  description = "Private application subnet IDs exported by platform-guardrails-aws for ECS Fargate tasks."
  type        = list(string)
  nullable    = false

  validation {
    condition     = length(var.private_app_subnet_ids) >= 2
    error_message = "private_app_subnet_ids must include at least two subnets in distinct AZs."
  }
}

variable "db_subnet_group_name" {
  description = "Private data DB subnet group name exported by platform-guardrails-aws."
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.db_subnet_group_name)) > 0
    error_message = "db_subnet_group_name must be non-empty."
  }
}

variable "ecr_repository_arn" {
  description = "Amazon ECR repository ARN exported by platform-guardrails-aws."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^arn:aws(-[a-z]+)?:ecr:[a-z0-9-]+:[0-9]{12}:repository/.+$", var.ecr_repository_arn))
    error_message = "ecr_repository_arn must be a valid Amazon ECR repository ARN."
  }
}

variable "container_image" {
  description = "Digest-pinned container image URI (<ecr_repo_url>@sha256:<64-hex>)."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[^@\\s]+@sha256:[a-f0-9]{64}$", var.container_image))
    error_message = "container_image must be pinned to an immutable @sha256:<64-hex> digest."
  }
}

variable "desired_count" {
  description = "Number of running Fargate tasks (defaults to 0 to preserve $0.00/mo idle compute cost)."
  type        = number
  default     = 0
  nullable    = false

  validation {
    condition     = var.desired_count >= 0 && floor(var.desired_count) == var.desired_count
    error_message = "desired_count must be an integer >= 0."
  }
}

variable "certificate_arn" {
  description = "Optional ACM certificate ARN for HTTPS on the ALB (empty uses HTTP for ephemeral demos)."
  type        = string
  default     = ""
  nullable    = false
}

variable "deletion_protection" {
  description = "Deletion protection for ALB and Aurora (false in ephemeral dev demos so teardown succeeds cleanly)."
  type        = bool
  default     = false
  nullable    = false
}

variable "skip_final_snapshot" {
  description = "Skip final Aurora snapshot on teardown (true in ephemeral dev demos)."
  type        = bool
  default     = true
  nullable    = false
}

variable "alarm_5xx_threshold" {
  description = "ALB target 5xx error count per minute triggering automatic CodeDeploy canary rollback."
  type        = number
  default     = 2
  nullable    = false
}

variable "alarm_p99_latency_seconds" {
  description = "ALB p99 response time in seconds triggering automatic CodeDeploy canary rollback."
  type        = number
  default     = 0.8
  nullable    = false
}
