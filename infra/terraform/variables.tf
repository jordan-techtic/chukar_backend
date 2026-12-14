variable "aws_region" {
  description = "AWS region for all resources (app setting AWS_REGION)."
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment name: development, staging or production."
  type        = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging or production."
  }
}

variable "bucket_name" {
  description = "Globally unique S3 bucket name for exports/uploads (app setting S3_BUCKET_NAME)."
  type        = string
}

variable "noncurrent_version_retention_days" {
  description = "Days to keep non-current (overwritten/deleted) object versions."
  type        = number
  default     = 30
}

variable "log_retention_days" {
  description = "CloudWatch Logs retention for the application log group."
  type        = number
  default     = 30
}

variable "secret_recovery_window_days" {
  description = "Secrets Manager deletion recovery window (0 = delete immediately; use 7-30 in prod)."
  type        = number
  default     = 30
}

variable "create_app_role" {
  description = "Create an IAM role for the app. Set false to attach the policy to an existing role."
  type        = bool
  default     = true
}

variable "app_role_name" {
  description = "Name of the app IAM role to create, or of the existing role when create_app_role = false."
  type        = string
  default     = "chukar-backend-app"
}

variable "app_role_trusted_services" {
  description = "AWS service principals allowed to assume the created role (ECS tasks by default)."
  type        = list(string)
  default     = ["ecs-tasks.amazonaws.com"]
}

variable "extra_tags" {
  description = "Additional tags applied to every resource."
  type        = map(string)
  default     = {}
}
