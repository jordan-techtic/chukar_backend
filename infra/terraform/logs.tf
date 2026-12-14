# CF-286: CloudWatch log group for LOG_DESTINATION=cloudwatch.
# The app does NOT create log groups (create_log_group=False), so this must exist first.

resource "aws_cloudwatch_log_group" "app" {
  name              = "/chukar/backend/${var.environment}"
  retention_in_days = var.log_retention_days
}
