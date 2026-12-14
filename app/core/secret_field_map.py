"""Mapping between remote secret JSON keys and Settings attribute names.

Remote payloads (AWS Secrets Manager JSON / Vault KV data) use env-style uppercase keys.
Only keys listed here are applied; anything else in the payload is ignored. Provider
selection keys (SECRET_MANAGER_TYPE, VAULT_*, ENVIRONMENT) are deliberately absent so a
remote payload cannot redirect where secrets come from or relax production checks.
"""

from typing import Final

SECRET_KEY_TO_SETTINGS_FIELD: Final[dict[str, str]] = {
    "DATABASE_URL": "database_url",
    "JWT_SECRET": "jwt_secret",
    "JWT_ALGORITHM": "jwt_algorithm",
    "CORS_ORIGINS": "cors_origins",
    "KLAVIYO_API_KEY": "klaviyo_api_key",
    "SENDGRID_API_KEY": "sendgrid_api_key",
    "S3_BUCKET_NAME": "s3_bucket_name",
    "INFRASTRUCTURE_API_KEY": "infrastructure_api_key",
    "METRICS_TOKEN": "metrics_token",
}
