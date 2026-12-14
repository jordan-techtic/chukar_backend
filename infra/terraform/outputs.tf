output "s3_bucket_name" {
  description = "Set as S3_BUCKET_NAME."
  value       = aws_s3_bucket.app.bucket
}

output "cloudwatch_log_group" {
  description = "Set as CLOUDWATCH_LOG_GROUP (with LOG_DESTINATION=cloudwatch)."
  value       = aws_cloudwatch_log_group.app.name
}

output "secrets_manager_secret_id" {
  description = "Set as AWS_SECRETS_MANAGER_SECRET_ID (with SECRET_MANAGER_TYPE=aws_secrets_manager)."
  value       = aws_secretsmanager_secret.app.name
}

output "app_policy_arn" {
  description = "Least-privilege policy for the app runtime role."
  value       = aws_iam_policy.app.arn
}

output "app_role_arn" {
  description = "ARN of the created app role (null when create_app_role = false)."
  value       = var.create_app_role ? aws_iam_role.app[0].arn : null
}

output "aws_region" {
  description = "Set as AWS_REGION."
  value       = var.aws_region
}
