"""AWS Secrets Manager client wrapper (isolates boto3 from services)."""

from __future__ import annotations

import json
from typing import Any

import boto3
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.exceptions.infrastructure import SecretsRetrievalError

_BOTO_CONFIG = Config(connect_timeout=5, read_timeout=10, retries={"max_attempts": 3})


class AwsSecretsManagerClient:
    """Fetch a JSON secret from AWS Secrets Manager.

    Credentials come from the default boto3 chain (IAM role, AWS_* env vars, profile).
    """

    def __init__(self, region_name: str, *, client: BaseClient | None = None) -> None:
        self._region_name = region_name
        self._client = client

    def _get_client(self) -> BaseClient:
        if self._client is None:
            self._client = boto3.client(
                "secretsmanager", region_name=self._region_name, config=_BOTO_CONFIG
            )
        return self._client

    def fetch_secret_json(self, secret_id: str) -> dict[str, Any]:
        """Load a secret and parse its SecretString as a JSON object.

        Raises:
            SecretsRetrievalError: AWS error, empty payload, or non-object JSON.
        """
        try:
            response = self._get_client().get_secret_value(SecretId=secret_id)
        except (BotoCoreError, ClientError) as exc:
            raise SecretsRetrievalError(
                f"Failed to retrieve secret from AWS Secrets Manager ({type(exc).__name__}).",
                code="AWS_SECRETS_MANAGER_ERROR",
            ) from exc
        raw = response.get("SecretString")
        if not raw:
            raise SecretsRetrievalError(
                "AWS secret payload was empty.", code="AWS_SECRETS_MANAGER_EMPTY"
            )
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SecretsRetrievalError(
                "AWS secret payload must be valid JSON.", code="AWS_SECRETS_MANAGER_INVALID_JSON"
            ) from exc
        if not isinstance(parsed, dict):
            raise SecretsRetrievalError(
                "AWS secret JSON must be an object.", code="AWS_SECRETS_MANAGER_INVALID_JSON"
            )
        return parsed
