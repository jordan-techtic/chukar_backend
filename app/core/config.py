"""Application configuration loaded from environment variables."""

import json
import logging
from functools import lru_cache
from typing import Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.exceptions.domain import SecretsConfigurationError, SecretsRetrievalError

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Central application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str = Field(
        default="postgresql://postgres:postgres@127.0.0.1:5432/marketing_cal",
        alias="DATABASE_URL",
    )
    port: int = Field(default=8000, alias="PORT")
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"], alias="CORS_ORIGINS")
    jwt_secret: str = Field(default="change-me-in-production", alias="JWT_SECRET")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    refresh_token_expire_days: int = Field(default=7, alias="REFRESH_TOKEN_EXPIRE_DAYS")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_destination: Literal["stdout", "cloudwatch"] = Field(default="stdout", alias="LOG_DESTINATION")
    cloudwatch_log_group: str | None = Field(default=None, alias="CLOUDWATCH_LOG_GROUP")
    cloudwatch_log_stream: str | None = Field(default=None, alias="CLOUDWATCH_LOG_STREAM")
    environment: str = Field(default="development", alias="ENVIRONMENT")
    rate_limit_per_minute: int = Field(default=60, alias="RATE_LIMIT_PER_MINUTE")

    s3_bucket_name: str | None = Field(default=None, alias="S3_BUCKET_NAME")
    aws_region: str = Field(default="us-east-1", alias="AWS_REGION")
    aws_access_key_id: str | None = Field(default=None, alias="AWS_ACCESS_KEY_ID")
    aws_secret_access_key: str | None = Field(default=None, alias="AWS_SECRET_ACCESS_KEY")
    s3_endpoint_url: str | None = Field(default=None, alias="S3_ENDPOINT_URL")

    monitoring_enabled: bool = Field(default=False, alias="MONITORING_ENABLED")

    secret_manager_type: Literal["env", "aws_secrets_manager", "vault"] = Field(
        default="env",
        alias="SECRET_MANAGER_TYPE",
    )
    aws_secrets_manager_secret_id: str | None = Field(
        default=None,
        alias="AWS_SECRETS_MANAGER_SECRET_ID",
    )
    vault_addr: str | None = Field(default=None, alias="VAULT_ADDR")
    vault_secret_path: str | None = Field(default=None, alias="VAULT_SECRET_PATH")
    vault_token: str | None = Field(default=None, alias="VAULT_TOKEN")

    infrastructure_api_key: str | None = Field(
        default=None,
        alias="INFRASTRUCTURE_API_KEY",
        description="Shared secret for operator-only infrastructure HTTP routes.",
    )

    @field_validator("monitoring_enabled", mode="before")
    @classmethod
    def parse_monitoring_enabled(cls, value: Any) -> bool:
        """Parse MONITORING_ENABLED from bool or string env values."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Parse CORS origins from JSON array or comma-separated string."""
        if value is None:
            return ["http://localhost:3000"]
        if isinstance(value, list):
            return [str(item) for item in value]
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return ["http://localhost:3000"]
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                return [str(item) for item in parsed]
            return [part.strip() for part in stripped.split(",") if part.strip()]
        return [str(value)]

    @property
    def s3_configured(self) -> bool:
        """Return True when a bucket name is set for object storage."""
        return bool(self.s3_bucket_name and self.s3_bucket_name.strip())

    @property
    def is_production(self) -> bool:
        """Return True when running in a production environment."""
        return self.environment.strip().lower() in {"production", "prod"}


@lru_cache
def get_bootstrap_settings() -> Settings:
    """Return settings from environment only (no remote secrets merge)."""
    return Settings()


@lru_cache
def get_settings() -> Settings:
    """
    Return cached settings with optional remote secrets overlay.

    When ``SECRET_MANAGER_TYPE`` is ``aws_secrets_manager`` or ``vault``, sensitive
    values are loaded from the configured provider and merged into settings.
    In non-production, failures fall back to environment variables so migrations
    and local development can proceed.
    """
    from app.services.secrets_service import SecretsService

    base_settings = get_bootstrap_settings()
    if base_settings.secret_manager_type == "env":
        return base_settings
    try:
        return SecretsService(base_settings).merge_remote_secrets(base_settings)
    except (SecretsConfigurationError, SecretsRetrievalError) as exc:
        if base_settings.is_production:
            raise
        logger.warning(
            "Remote secrets unavailable (%s); using environment variables only.",
            exc.message,
        )
        return base_settings
