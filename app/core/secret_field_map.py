"""Mapping between remote secret JSON keys and Settings attribute names."""

from typing import Final

# Remote secret payloads typically use env-style uppercase keys.
SECRET_KEY_TO_SETTINGS_FIELD: Final[dict[str, str]] = {
    "DATABASE_URL": "database_url",
    "JWT_SECRET": "jwt_secret",
    "JWT_ALGORITHM": "jwt_algorithm",
    "AWS_ACCESS_KEY_ID": "aws_access_key_id",
    "AWS_SECRET_ACCESS_KEY": "aws_secret_access_key",
    "S3_BUCKET_NAME": "s3_bucket_name",
    "CORS_ORIGINS": "cors_origins",
}