"""Pytest fixtures."""

pytest_plugins = [
    "tests.conftest_marketing",
    "tests.conftest_acceptance",
    "tests.conftest_infrastructure",
]

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import Settings, get_bootstrap_settings, get_settings
from app.dependencies.storage import get_storage_service
from app.main import create_app
from app.services.storage_service import StorageService

INFRASTRUCTURE_TEST_API_KEY = "test-infra-operator-key"


@pytest.fixture
def mock_s3_settings() -> Settings:
    """Settings pointing at a moto-backed bucket."""
    return Settings(
        s3_bucket_name="test-app-bucket",
        aws_region="us-east-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
        infrastructure_api_key=INFRASTRUCTURE_TEST_API_KEY,
    )


@pytest.fixture
def moto_s3_client(mock_s3_settings: Settings):
    """Create bucket in moto and yield boto3 client."""
    with mock_aws():
        client = boto3.client("s3", region_name=mock_s3_settings.aws_region)
        client.create_bucket(Bucket=mock_s3_settings.s3_bucket_name)
        yield client


@pytest.fixture
def storage_service(mock_s3_settings: Settings, moto_s3_client) -> StorageService:
    """Storage service wired to moto S3."""
    from app.clients.s3_client import S3Client

    s3_client = S3Client(mock_s3_settings, client=moto_s3_client)
    return StorageService(mock_s3_settings, s3_client=s3_client)


@pytest.fixture
def api_client(mock_s3_settings: Settings, storage_service: StorageService) -> TestClient:
    """FastAPI test client with storage dependencies overridden."""
    app = create_app()

    def _settings_override() -> Settings:
        return mock_s3_settings

    def _storage_override() -> StorageService:
        return storage_service

    app.dependency_overrides[get_settings] = _settings_override
    app.dependency_overrides[get_storage_service] = _storage_override
    get_settings.cache_clear()
    get_bootstrap_settings.cache_clear()
    with TestClient(app) as client:
        client.infra_headers = {"X-Infrastructure-Api-Key": INFRASTRUCTURE_TEST_API_KEY}
        yield client
    get_settings.cache_clear()
    get_bootstrap_settings.cache_clear()
    app.dependency_overrides.clear()
