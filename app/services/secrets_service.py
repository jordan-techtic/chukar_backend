"""Application secrets loading from external providers."""

from __future__ import annotations

import logging
from typing import Any

from app.clients.aws_secrets_manager_client import AwsSecretsManagerClient
from app.clients.vault_client import VaultClient
from app.core.config import Settings
from app.core.secret_field_map import SECRET_KEY_TO_SETTINGS_FIELD
from app.exceptions.domain import SecretsConfigurationError, SecretsRetrievalError

logger = logging.getLogger(__name__)


class SecretsService:
    """Resolve Settings fields from env and optional secrets backends."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def merge_remote_secrets(self, settings: Settings) -> Settings:
        """
        Overlay remote secret values onto Settings when configured.

        Returns:
            Settings with sensitive fields populated from the secrets provider.
        """
        if settings.secret_manager_type == "env":
            return settings
        raw_secrets = self.fetch_remote_secrets()
        updates = self._map_secret_payload(raw_secrets)
        if not updates:
            raise SecretsRetrievalError(
                message="Secrets provider returned no recognized configuration keys.",
                code="SECRETS_EMPTY_PAYLOAD",
            )
        logger.info(
            "Loaded %s configuration keys from %s secrets manager.",
            len(updates),
            settings.secret_manager_type,
        )
        return settings.model_copy(update=updates)

    def fetch_remote_secrets(self) -> dict[str, Any]:
        """
        Fetch the raw secret payload from the configured provider.

        Raises:
            SecretsConfigurationError: Missing provider configuration.
            SecretsRetrievalError: Provider request failed.
        """
        manager_type = self._settings.secret_manager_type
        if manager_type == "aws_secrets_manager":
            secret_id = self._settings.aws_secrets_manager_secret_id
            if not secret_id:
                raise SecretsConfigurationError(
                    message="AWS_SECRETS_MANAGER_SECRET_ID is required when SECRET_MANAGER_TYPE=aws_secrets_manager.",
                    code="AWS_SECRETS_MANAGER_NOT_CONFIGURED",
                )
            return AwsSecretsManagerClient(self._settings).fetch_secret_string(secret_id)
        if manager_type == "vault":
            if not self._settings.vault_addr or not self._settings.vault_secret_path:
                raise SecretsConfigurationError(
                    message="VAULT_ADDR and VAULT_SECRET_PATH are required when SECRET_MANAGER_TYPE=vault.",
                    code="VAULT_NOT_CONFIGURED",
                )
            if not self._settings.vault_token:
                raise SecretsConfigurationError(
                    message="VAULT_TOKEN is required when SECRET_MANAGER_TYPE=vault.",
                    code="VAULT_NOT_CONFIGURED",
                )
            return VaultClient(
                vault_addr=self._settings.vault_addr,
                vault_token=self._settings.vault_token,
            ).fetch_secret_data(self._settings.vault_secret_path)
        raise SecretsConfigurationError(
            message=f"Unsupported SECRET_MANAGER_TYPE: {manager_type}.",
            code="SECRETS_NOT_CONFIGURED",
        )

    def verify_connectivity(self) -> bool:
        """
        Return True when secrets can be retrieved without error.

        For ``env`` mode this always returns True.
        """
        if self._settings.secret_manager_type == "env":
            return True
        try:
            payload = self.fetch_remote_secrets()
        except (SecretsConfigurationError, SecretsRetrievalError):
            return False
        return bool(self._map_secret_payload(payload))

    @staticmethod
    def _map_secret_payload(payload: dict[str, Any]) -> dict[str, Any]:
        """Map remote secret keys onto Settings field names."""
        mapped: dict[str, Any] = {}
        for secret_key, value in payload.items():
            field_name = SECRET_KEY_TO_SETTINGS_FIELD.get(secret_key)
            if field_name is None or value in (None, ""):
                continue
            mapped[field_name] = value
        return mapped