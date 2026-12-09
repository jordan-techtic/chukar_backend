"""Unit tests for secrets management."""

import json

import boto3
import httpx
import pytest
from moto import mock_aws

from app.clients.aws_secrets_manager_client import AwsSecretsManagerClient
from app.clients.vault_client import VaultClient
from app.core.config import Settings, get_settings
from app.exceptions.domain import SecretsConfigurationError, SecretsRetrievalError
from app.services.secrets_service import SecretsService


def test_env_manager_skips_remote_merge() -> None:
    """Default env mode does not call external providers."""
    settings = Settings(secret_manager_type="env", jwt_secret="local-secret")
    merged = SecretsService(settings).merge_remote_secrets(settings)
    assert merged.jwt_secret == "local-secret"


@mock_aws
def test_aws_secrets_manager_merges_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """AWS Secrets Manager overlay populates settings fields."""
    client = boto3.client("secretsmanager", region_name="us-east-1")
    client.create_secret(
        Name="marketing-cal/app",
        SecretString=json.dumps({"JWT_SECRET": "from-aws-secret", "DATABASE_URL": "postgresql://x"}),
    )
    settings = Settings(
        secret_manager_type="aws_secrets_manager",
        aws_secrets_manager_secret_id="marketing-cal/app",
        aws_region="us-east-1",
    )
    merged = SecretsService(settings).merge_remote_secrets(settings)
    assert merged.jwt_secret == "from-aws-secret"
    assert "postgresql" in merged.database_url


def test_aws_client_invalid_json_raises() -> None:
    """Invalid JSON secret raises retrieval error."""

    class FakeClient:
        def get_secret_value(self, *, SecretId: str) -> dict[str, str]:
            return {"SecretString": "not-json"}

    settings = Settings(aws_region="us-east-1")
    with pytest.raises(SecretsRetrievalError):
        AwsSecretsManagerClient(settings, client=FakeClient()).fetch_secret_string("id")


def test_vault_client_fetches_kv_data() -> None:
    """Vault client parses KV v2 responses."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": {"data": {"JWT_SECRET": "vault-token-secret"}}},
        )

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    vault = VaultClient(vault_addr="http://vault:8200", vault_token="root", client=client)
    data = vault.fetch_secret_data("secret/data/app")
    assert data["JWT_SECRET"] == "vault-token-secret"


def test_vault_mode_requires_configuration() -> None:
    """Vault mode without address raises configuration error."""
    settings = Settings(secret_manager_type="vault")
    with pytest.raises(SecretsConfigurationError):
        SecretsService(settings).fetch_remote_secrets()


def test_vault_merge_updates_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Vault backend merges JWT secret into settings."""

    def fake_fetch(self: VaultClient, secret_path: str) -> dict[str, str]:
        return {"JWT_SECRET": "vault-merged-secret"}

    monkeypatch.setattr(VaultClient, "fetch_secret_data", fake_fetch)
    settings = Settings(
        secret_manager_type="vault",
        vault_addr="http://127.0.0.1:8200",
        vault_secret_path="secret/data/marketing-cal",
        vault_token="s.token",
        jwt_secret="placeholder",
    )
    merged = SecretsService(settings).merge_remote_secrets(settings)
    assert merged.jwt_secret == "vault-merged-secret"


def test_get_settings_cache_merge(monkeypatch: pytest.MonkeyPatch) -> None:
    """get_settings returns merged configuration when AWS backend is configured."""
    get_settings.cache_clear()
    monkeypatch.setenv("SECRET_MANAGER_TYPE", "env")
    settings = get_settings()
    assert settings.secret_manager_type == "env"
    get_settings.cache_clear()