"""CF-288: remote secrets loading, validation through Settings and fail-closed policy."""

import json

import boto3
import httpx
import pytest
from moto import mock_aws
from pydantic import ValidationError

from app.clients.aws_secrets_manager_client import AwsSecretsManagerClient
from app.clients.vault_client import VaultClient
from app.core.config import get_settings, load_settings
from app.core.secret_field_map import SECRET_KEY_TO_SETTINGS_FIELD
from app.exceptions.infrastructure import SecretsConfigurationError, SecretsRetrievalError
from app.services.secrets_service import (
    SecretProviderSettings,
    SecretsService,
    resolve_database_url,
)

STRONG_SECRET = "remote-jwt-secret-that-is-at-least-32-bytes"
SECRET_ID = "chukar/test/app"


@pytest.fixture(autouse=True)
def _aws_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    yield
    get_settings.cache_clear()


def _create_secret(payload: dict) -> None:
    boto3.client("secretsmanager", region_name="us-east-1").create_secret(
        Name=SECRET_ID, SecretString=json.dumps(payload)
    )


def _use_aws(monkeypatch: pytest.MonkeyPatch, environment: str = "staging") -> None:
    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.setenv("SECRET_MANAGER_TYPE", "aws_secrets_manager")
    monkeypatch.setenv("AWS_SECRETS_MANAGER_SECRET_ID", SECRET_ID)
    monkeypatch.setenv("AWS_REGION", "us-east-1")


def test_field_map_covers_integration_keys() -> None:
    for key in ("DATABASE_URL", "JWT_SECRET", "KLAVIYO_API_KEY", "SENDGRID_API_KEY"):
        assert key in SECRET_KEY_TO_SETTINGS_FIELD
    assert "SECRET_MANAGER_TYPE" not in SECRET_KEY_TO_SETTINGS_FIELD
    assert "ENVIRONMENT" not in SECRET_KEY_TO_SETTINGS_FIELD


def test_env_mode_makes_no_remote_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_MANAGER_TYPE", "env")
    assert SecretsService(SecretProviderSettings()).load_overrides() == {}


@mock_aws
def test_aws_secrets_are_merged_and_validated(monkeypatch: pytest.MonkeyPatch) -> None:
    _create_secret(
        {
            "JWT_SECRET": STRONG_SECRET,
            "DATABASE_URL": "postgresql+psycopg://u:p@db:5432/app",
            "KLAVIYO_API_KEY": "pk_live",
            "SENDGRID_API_KEY": "SG.key",
            "CORS_ORIGINS": "https://a.example,https://b.example",
            "UNRELATED": "ignored",
        }
    )
    _use_aws(monkeypatch)
    settings = load_settings()
    assert settings.jwt_secret == STRONG_SECRET
    assert settings.database_url == "postgresql+psycopg://u:p@db:5432/app"
    assert settings.klaviyo_api_key == "pk_live"
    assert settings.sendgrid_api_key == "SG.key"
    # Went through the Settings validators (string -> list), not a raw model_copy.
    assert settings.cors_origins == ["https://a.example", "https://b.example"]


@mock_aws
def test_invalid_remote_values_fail_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    _create_secret({"JWT_SECRET": "short"})
    _use_aws(monkeypatch)
    with pytest.raises(ValidationError):
        load_settings()


@mock_aws
def test_production_fails_closed_when_provider_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _use_aws(monkeypatch, environment="production")  # secret was never created
    with pytest.raises(SecretsRetrievalError):
        load_settings()


@mock_aws
def test_non_production_falls_back_to_env(monkeypatch: pytest.MonkeyPatch) -> None:
    _use_aws(monkeypatch, environment="staging")
    settings = load_settings()
    assert settings.jwt_secret == "test-secret-key-32chars-minimum!!"


def test_production_fails_closed_when_provider_misconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_MANAGER_TYPE", "vault")
    monkeypatch.delenv("VAULT_ADDR", raising=False)
    with pytest.raises(SecretsConfigurationError):
        load_settings()


@mock_aws
def test_resolve_database_url_for_alembic(monkeypatch: pytest.MonkeyPatch) -> None:
    _create_secret({"DATABASE_URL": "postgresql://remote/db"})
    _use_aws(monkeypatch)
    assert resolve_database_url("postgresql://env/db") == "postgresql://remote/db"
    monkeypatch.setenv("SECRET_MANAGER_TYPE", "env")
    assert resolve_database_url("postgresql://env/db") == "postgresql://env/db"


def test_aws_client_rejects_non_json() -> None:
    class FakeClient:
        def get_secret_value(self, *, SecretId: str) -> dict[str, str]:
            return {"SecretString": "not-json"}

    with pytest.raises(SecretsRetrievalError):
        AwsSecretsManagerClient("us-east-1", client=FakeClient()).fetch_secret_json("id")


def test_vault_client_reads_kv_v2() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["token"] = request.headers["X-Vault-Token"]
        return httpx.Response(200, json={"data": {"data": {"JWT_SECRET": STRONG_SECRET}}})

    vault = VaultClient(
        vault_addr="http://vault:8200/",
        vault_token="s.token",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert vault.fetch_secret_data("/secret/data/chukar")["JWT_SECRET"] == STRONG_SECRET
    assert seen == {"url": "http://vault:8200/v1/secret/data/chukar", "token": "s.token"}


def test_vault_http_error_raises_retrieval_error() -> None:
    vault = VaultClient(
        vault_addr="http://vault:8200",
        vault_token="bad",
        client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403))),
    )
    with pytest.raises(SecretsRetrievalError):
        vault.fetch_secret_data("secret/data/chukar")


def test_vault_overrides_loaded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        VaultClient, "fetch_secret_data", lambda self, path: {"JWT_SECRET": STRONG_SECRET}
    )
    monkeypatch.setenv("SECRET_MANAGER_TYPE", "vault")
    monkeypatch.setenv("VAULT_ADDR", "http://127.0.0.1:8200")
    monkeypatch.setenv("VAULT_SECRET_PATH", "secret/data/chukar")
    monkeypatch.setenv("VAULT_TOKEN", "s.token")
    assert load_settings().jwt_secret == STRONG_SECRET


def test_verify_connectivity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_MANAGER_TYPE", "env")
    assert SecretsService(SecretProviderSettings()).verify_connectivity() is True
    monkeypatch.setenv("SECRET_MANAGER_TYPE", "vault")
    monkeypatch.delenv("VAULT_ADDR", raising=False)
    assert SecretsService(SecretProviderSettings()).verify_connectivity() is False
