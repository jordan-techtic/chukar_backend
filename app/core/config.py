"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEFAULT_JWT_SECRET_PLACEHOLDER = "change-me-to-a-long-random-secret-at-least-32-chars"
_PLACEHOLDER_JWT_SECRETS = frozenset(
    {
        "",
        DEFAULT_JWT_SECRET_PLACEHOLDER,
        "changeme",
        "change-me",
        "secret",
        "your-secret-key",
    }
)
MIN_JWT_SECRET_BYTES = 32


class Settings(BaseSettings):
    """Central application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/marketing_cal",
        validation_alias="DATABASE_URL",
    )
    port: int = Field(default=8000, validation_alias="PORT")
    # NoDecode: let parse_cors_origins handle plain comma-separated strings (the
    # documented format) instead of pydantic-settings forcing JSON decoding first.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"],
        validation_alias="CORS_ORIGINS",
    )
    jwt_secret: str = Field(
        default=DEFAULT_JWT_SECRET_PLACEHOLDER,
        validation_alias="JWT_SECRET",
    )
    jwt_algorithm: str = Field(default="HS256", validation_alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(
        default=30,
        validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES",
    )
    refresh_token_expire_days: int = Field(default=7, validation_alias="REFRESH_TOKEN_EXPIRE_DAYS")
    invite_expire_hours: int = Field(
        default=72,
        ge=1,
        validation_alias="INVITE_EXPIRE_HOURS",
        description="Lifetime of single-use user invite tokens.",
    )
    frontend_base_url: str = Field(
        default="http://localhost:3000",
        validation_alias="FRONTEND_BASE_URL",
        description="Base URL of the web app; used to build invite acceptance links.",
    )
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")
    rate_limit_per_minute: int = Field(default=60, validation_alias="RATE_LIMIT_PER_MINUTE")
    environment: Literal["development", "staging", "production"] = Field(
        default="production",
        validation_alias="ENVIRONMENT",
        description="Deployment environment; defaults to production (fail-safe).",
    )
    docs_enabled: bool | None = Field(
        default=None,
        validation_alias="DOCS_ENABLED",
        description="Expose /docs, /redoc, /openapi.json. Default: off in production only.",
    )
    db_pool_size: int = Field(default=5, ge=1, validation_alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=10, ge=0, validation_alias="DB_MAX_OVERFLOW")
    db_pool_timeout_seconds: int = Field(
        default=30, ge=1, validation_alias="DB_POOL_TIMEOUT_SECONDS"
    )
    db_pool_recycle_seconds: int = Field(
        default=1800, ge=-1, validation_alias="DB_POOL_RECYCLE_SECONDS"
    )
    db_connect_timeout_seconds: int = Field(
        default=5, ge=1, validation_alias="DB_CONNECT_TIMEOUT_SECONDS"
    )
    db_statement_timeout_ms: int = Field(
        default=30000, ge=0, validation_alias="DB_STATEMENT_TIMEOUT_MS"
    )
    klaviyo_api_key: str | None = Field(default=None, validation_alias="KLAVIYO_API_KEY")
    sendgrid_api_key: str | None = Field(default=None, validation_alias="SENDGRID_API_KEY")

    # --- Third-party integrations (SendGrid / Klaviyo HTTP clients) ---
    sendgrid_base_url: str = Field(
        default="https://api.sendgrid.com", validation_alias="SENDGRID_BASE_URL"
    )
    sendgrid_from_email: str | None = Field(default=None, validation_alias="SENDGRID_FROM_EMAIL")
    sendgrid_from_name: str = Field(
        default="Marketing Calendar", validation_alias="SENDGRID_FROM_NAME"
    )
    sendgrid_activity_notification_recipients: str | None = Field(
        default=None,
        validation_alias="SENDGRID_ACTIVITY_NOTIFICATION_RECIPIENTS",
        description="Comma-separated recipients for 'Email send' activity notifications.",
    )
    klaviyo_base_url: str = Field(
        default="https://a.klaviyo.com", validation_alias="KLAVIYO_BASE_URL"
    )
    klaviyo_api_revision: str = Field(default="2024-10-15", validation_alias="KLAVIYO_API_REVISION")
    klaviyo_conversion_metric_id: str | None = Field(
        default=None,
        validation_alias="KLAVIYO_CONVERSION_METRIC_ID",
        description="Klaviyo metric id used for conversions/revenue (e.g. 'Placed Order').",
    )
    integration_connect_timeout_seconds: float = Field(
        default=5.0, gt=0, validation_alias="INTEGRATION_CONNECT_TIMEOUT_SECONDS"
    )
    integration_read_timeout_seconds: float = Field(
        default=10.0, gt=0, validation_alias="INTEGRATION_READ_TIMEOUT_SECONDS"
    )
    integration_max_retries: int = Field(
        default=2, ge=0, le=5, validation_alias="INTEGRATION_MAX_RETRIES"
    )
    integration_retry_backoff_seconds: float = Field(
        default=0.5, ge=0, validation_alias="INTEGRATION_RETRY_BACKOFF_SECONDS"
    )

    # --- Infrastructure (CF-286..CF-289); see docs/infrastructure.md ---
    log_destination: Literal["stdout", "cloudwatch"] = Field(
        default="stdout", validation_alias="LOG_DESTINATION"
    )
    cloudwatch_log_group: str | None = Field(default=None, validation_alias="CLOUDWATCH_LOG_GROUP")
    cloudwatch_log_stream: str | None = Field(
        default=None, validation_alias="CLOUDWATCH_LOG_STREAM"
    )
    aws_region: str = Field(default="us-east-1", validation_alias="AWS_REGION")
    s3_bucket_name: str | None = Field(default=None, validation_alias="S3_BUCKET_NAME")
    s3_endpoint_url: str | None = Field(default=None, validation_alias="S3_ENDPOINT_URL")
    storage_max_upload_bytes: int = Field(
        default=25 * 1024 * 1024, ge=1, validation_alias="STORAGE_MAX_UPLOAD_BYTES"
    )
    storage_allowed_content_types: list[str] = Field(
        default_factory=lambda: [
            "application/pdf",
            "image/png",
            "image/jpeg",
            "image/webp",
            "text/csv",
            "text/plain",
        ],
        validation_alias="STORAGE_ALLOWED_CONTENT_TYPES",
    )
    infrastructure_api_key: str | None = Field(
        default=None,
        validation_alias="INFRASTRUCTURE_API_KEY",
        description="Operator key for /api/v1/infrastructure/* (X-Infrastructure-Api-Key).",
    )
    monitoring_enabled: bool = Field(default=False, validation_alias="MONITORING_ENABLED")
    metrics_token: str | None = Field(
        default=None,
        validation_alias="METRICS_TOKEN",
        description="Bearer token required to scrape /metrics; /metrics is off without it.",
    )

    @field_validator("storage_allowed_content_types", mode="before")
    @classmethod
    def parse_storage_content_types(cls, value: Any) -> Any:
        """Accept comma-separated string or JSON list for allowed upload MIME types."""
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                value = json.loads(stripped)
            else:
                value = stripped.split(",")
        if isinstance(value, list):
            return [str(item).strip().lower() for item in value if str(item).strip()]
        return value

    @property
    def s3_configured(self) -> bool:
        """True when a bucket name is configured for object storage."""
        return bool(self.s3_bucket_name and self.s3_bucket_name.strip())

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Accept comma-separated string or JSON list for CORS origins."""
        if value is None or value == "":
            return ["http://localhost:3000"]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [part.strip() for part in value.split(",") if part.strip()]
        raise ValueError("CORS_ORIGINS must be a comma-separated string or JSON array")

    @field_validator("environment", mode="before")
    @classmethod
    def normalize_environment(cls, value: Any) -> Any:
        """Accept ENVIRONMENT case-insensitively (e.g. ``Production``)."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @model_validator(mode="after")
    def require_strong_jwt_secret(self) -> "Settings":
        """Refuse to start outside development with a missing/placeholder/short JWT secret."""
        if self.environment == "development":
            return self
        secret = (self.jwt_secret or "").strip()
        if secret.lower() in _PLACEHOLDER_JWT_SECRETS or secret.lower().startswith("change-me"):
            raise ValueError(
                f"JWT_SECRET must be set to a real secret when ENVIRONMENT={self.environment}."
            )
        if len(secret.encode("utf-8")) < MIN_JWT_SECRET_BYTES:
            raise ValueError(
                f"JWT_SECRET must be at least {MIN_JWT_SECRET_BYTES} bytes when "
                f"ENVIRONMENT={self.environment}."
            )
        return self

    @property
    def is_production(self) -> bool:
        """True when running with ENVIRONMENT=production."""
        return self.environment == "production"

    @property
    def api_docs_enabled(self) -> bool:
        """Docs/OpenAPI exposed unless production (override with DOCS_ENABLED)."""
        if self.docs_enabled is not None:
            return self.docs_enabled
        return not self.is_production


def load_settings() -> Settings:
    """Build settings from env, overlaid with remote secrets when SECRET_MANAGER_TYPE != env.

    Remote values are passed as init kwargs so they go through full Settings validation.
    """
    from app.services.secrets_service import load_remote_setting_overrides

    return Settings(**load_remote_setting_overrides())


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance (env + optional remote secrets)."""
    return load_settings()


def get_bootstrap_settings() -> Settings:
    """Return settings without cache (for tests that monkeypatch env)."""
    get_settings.cache_clear()
    return Settings()
