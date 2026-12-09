"""AWS Secrets Manager client wrapper."""

from __future__ import annotations

import json
from typing import Any

import boto3
from botocore.client import BaseClient
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.exceptions.domain import SecretsRetrievalError


class AwsSecretsManagerClient:
    """Fetch application secrets from AWS Secrets Manager."""

    def __init__(self, settings: Settings, *, client: BaseClient | None = None) -> None:
        self._settings = settings
        self._client = client

    def _get_client(self) -> BaseClient:
        """Return boto3 Secrets Manager client."""
        if self._client is not None:
            return self._client
        session_kwargs: dict[str, str] = {"region_name": self._settings.aws_region}
        if self._settings.aws_access_key_id and self._settings.aws_secret_access_key:
            session_kwargs["aws_access_key_id"] = self._settings.aws_access_key_id
            session_kwargs["aws_secret_access_key"] = self._settings.aws_secret_access_key
        session = boto3.session.Session(**session_kwargs)
        self._client = session.client("secretsmanager")
        return self._client

    def fetch_secret_string(self, secret_id: str) -> dict[str, Any]:
        """
        Load and parse a Secrets Manager secret as JSON.

        Raises:
            SecretsRetrievalError: When AWS returns an error or payload is not JSON.
        """
        try:
            response = self._get_client().get_secret_value(SecretId=secret_id)
        except (BotoCoreError, ClientError) as exc:
            raise SecretsRetrievalError(
                message="Failed to retrieve secrets from AWS Secrets Manager.",
                code="AWS_SECRETS_MANAGER_ERROR",
            ) from exc
        raw = response.get("SecretString")
        if not raw:
            raise SecretsRetrievalError(
                message="AWS secret payload was empty.",
                code="AWS_SECRETS_MANAGER_EMPTY",
            )
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SecretsRetrievalError(
                message="AWS secret payload must be valid JSON.",
                code="AWS_SECRETS_MANAGER_INVALID_JSON",
            ) from exc
        if not isinstance(parsed, dict):
            raise SecretsRetrievalError(
                message="AWS secret JSON must be an object.",
                code="AWS_SECRETS_MANAGER_INVALID_JSON",
            )
        return parsed