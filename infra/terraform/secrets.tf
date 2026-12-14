# CF-288: Secrets Manager secret holding the app's sensitive settings as a JSON object.
# Terraform creates the container only; values are set out-of-band so they never land in
# Terraform state. Example (keys from app/core/secret_field_map.py):
#
#   aws secretsmanager put-secret-value --secret-id chukar/<env>/app --secret-string file://secret.json
#
#   {"DATABASE_URL": "...", "JWT_SECRET": "...", "SENDGRID_API_KEY": "...",
#    "KLAVIYO_API_KEY": "...", "INFRASTRUCTURE_API_KEY": "...", "METRICS_TOKEN": "..."}

resource "aws_secretsmanager_secret" "app" {
  name                    = "chukar/${var.environment}/app"
  description             = "Chukar backend runtime secrets (JSON). Read via SECRET_MANAGER_TYPE=aws_secrets_manager."
  recovery_window_in_days = var.secret_recovery_window_days
  # Encrypted with the AWS-managed aws/secretsmanager key. If you switch to a customer
  # managed KMS key, also grant kms:Decrypt on it in iam.tf.
}
