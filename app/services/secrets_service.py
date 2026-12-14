"""Load application secrets from AWS Secrets Manager or HashiCorp Vault (CF-288).

Flow (see ``app.core.config.load_settings``):

1. ``SecretProviderSettings`` reads *only* provider selection from env / ``.env``.
2. When ``SECRET_MANAGER_TYPE`` is ``aws_secrets_manager`` or ``vault`` the JSON payload is
   fetched and mapped through ``SECRET_KEY_TO_SETTINGS_FIELD``.
3. The mapped values are passed to ``Settings(**overrides)`` so they get full validation
   (types, JWT strength checks, etc.) — remote values win over env values.

Failure policy: in production any provider failure raises (fail closed). Outside
production it logs a warning and falls back to env-only configuration.
"""

from __future__ import annotations

import logging
from typing import Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.clients.aws_secrets_manager_client import AwsSecretsManagerClient
from app.clients.vault_client import VaultClient
from app.core.secret_field_map import SECRET_KEY_TO_SETTINGS_FIELD
from app.exceptions.infrastructure import SecretsConfigurationError, SecretsRetrievalError

logger = logging.getLogger(__name__)

SecretManagerType = Literal["env", "aws_secrets_manager", "vault"]


class SecretProviderSettings(BaseSettings):
    """Provider selection; read from env only (never from the remote payload)."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", populate_by_name=True
    )

    environment: str = Field(default="production", validation_alias="ENVIRONMENT")
    secret_manager_type: SecretManagerType = Field(
        default="env", validation_alias="SECRET_MANAGER_TYPE"
    )
    aws_region: str = Field(default="us-east-1", validation_alias="AWS_REGION")
    aws_secrets_manager_secret_id: str | None = Field(
        default=None, validation_alias="AWS_SECRETS_MANAGER_SECRET_ID"
    )
    vault_addr: str | None = Field(default=None, validation_alias="VAULT_ADDR")
    vault_secret_path: str | None = Field(default=None, validation_alias="VAULT_SECRET_PATH")
    vault_token: str | None = Field(default=None, validation_alias="VAULT_TOKEN")
    secrets_timeout_seconds: float = Field(
        default=10.0, gt=0, validation_alias="SECRETS_TIMEOUT_SECONDS"
    )

    @field_validator("environment", "secret_manager_type", mode="before")
    @classmethod
    def _lower(cls, value: Any) -> Any:
        return value.strip().lower() if isinstance(value, str) else value

    @property
    def is_production(self) -> bool:
        """Same rule as Settings.is_production (default environment is production)."""
        return self.environment == "production"


class SecretsService:
    """Fetch and map remote secrets for the configured provider."""

    def __init__(
        self,
        provider: SecretProviderSettings,
        *,
        aws_client: AwsSecretsManagerClient | None = None,
        vault_client: VaultClient | None = None,
    ) -> None:
        self._provider = provider
        self._aws_client = aws_client
        self._vault_client = vault_client

    def fetch_remote_secrets(self) -> dict[str, Any]:
        """Return the raw secret payload (empty for ``env``).

        Raises:
            SecretsConfigurationError: provider selected but not configured.
            SecretsRetrievalError: provider call failed.
        """
        p = self._provider
        if p.secret_manager_type == "env":
            return {}
        if p.secret_manager_type == "aws_secrets_manager":
            if not p.aws_secrets_manager_secret_id:
                raise SecretsConfigurationError(
                    "AWS_SECRETS_MANAGER_SECRET_ID is required when "
                    "SECRET_MANAGER_TYPE=aws_secrets_manager.",
                    code="AWS_SECRETS_MANAGER_NOT_CONFIGURED",
                )
            client = self._aws_client or AwsSecretsManagerClient(p.aws_region)
            return client.fetch_secret_json(p.aws_secrets_manager_secret_id)
        if not (p.vault_addr and p.vault_secret_path and p.vault_token):
            raise SecretsConfigurationError(
                "VAULT_ADDR, VAULT_SECRET_PATH and VAULT_TOKEN are required when "
                "SECRET_MANAGER_TYPE=vault.",
                code="VAULT_NOT_CONFIGURED",
            )
        client = self._vault_client or VaultClient(
            vault_addr=p.vault_addr,
            vault_token=p.vault_token,
            timeout_seconds=p.secrets_timeout_seconds,
        )
        return client.fetch_secret_data(p.vault_secret_path)

    @staticmethod
    def map_secret_payload(payload: dict[str, Any]) -> dict[str, Any]:
        """Map remote keys to Settings field names, dropping unknown/empty values."""
        return {
            field: value
            for key, value in payload.items()
            if (field := SECRET_KEY_TO_SETTINGS_FIELD.get(key)) is not None
            and value not in (None, "")
        }

    def load_overrides(self) -> dict[str, Any]:
        """Fetch + map remote secrets, applying the fail-closed-in-production policy."""
        if self._provider.secret_manager_type == "env":
            return {}
        try:
            overrides = self.map_secret_payload(self.fetch_remote_secrets())
            if not overrides:
                raise SecretsRetrievalError(
                    "Secrets provider returned no recognized configuration keys.",
                    code="SECRETS_EMPTY_PAYLOAD",
                )
        except (SecretsConfigurationError, SecretsRetrievalError) as exc:
            if self._provider.is_production:
                logger.critical("Secrets provider failed in production: %s", exc.message)
                raise
            logger.warning(
                "Secrets provider %s unavailable (%s); using environment variables only.",
                self._provider.secret_manager_type,
                exc.message,
            )
            return {}
        logger.info(
            "Loaded %d configuration keys from %s.",
            len(overrides),
            self._provider.secret_manager_type,
        )
        return overrides

    def verify_connectivity(self) -> bool:
        """True when the provider returns at least one recognized key (always True for env)."""
        if self._provider.secret_manager_type == "env":
            return True
        try:
            return bool(self.map_secret_payload(self.fetch_remote_secrets()))
        except (SecretsConfigurationError, SecretsRetrievalError):
            return False


def load_remote_setting_overrides() -> dict[str, Any]:
    """Settings overrides from the configured secret provider ({} in env mode)."""
    return SecretsService(SecretProviderSettings()).load_overrides()


def resolve_database_url(fallback: str, *, env_file: str | None = None) -> str:
    """Return DATABASE_URL from the secret provider, else ``fallback``.

    Intended for Alembic ``env.py`` so migrations use the same remote DATABASE_URL as the
    app without loading the full runtime Settings (no JWT/other secrets required).
    Raises in production if the provider fails (fail closed).

    Args:
        fallback: URL from the environment / .env (used in env mode or on non-prod failure).
        env_file: Optional explicit .env path for reading provider selection.
    """
    provider = (
        SecretProviderSettings(_env_file=env_file) if env_file else SecretProviderSettings()
    )
    overrides = SecretsService(provider).load_overrides()
    return str(overrides.get("database_url") or fallback)
