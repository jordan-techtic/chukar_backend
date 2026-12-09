"""Combined PostgreSQL/SQLite and moto S3 fixtures for platform infrastructure tests."""

from __future__ import annotations

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.clients.s3_client import S3Client
from app.core.config import Settings, get_bootstrap_settings, get_settings
from app.db.session import get_db
from app.dependencies.storage import get_storage_service
from app.main import create_app
from app.services.storage_service import StorageService
from tests.conftest import INFRASTRUCTURE_TEST_API_KEY
from tests.conftest_acceptance import JWT_TEST_SECRET, _token_for


@pytest.fixture
def infra_platform_client(session_factory, seeded_users, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """
    Hermetic client with test database, five seeded users, and moto-backed S3.

    Provides JWT auth headers and infrastructure operator API key headers.
    """
    settings = Settings(
        jwt_secret=JWT_TEST_SECRET,
        environment="test",
        s3_bucket_name="test-app-bucket",
        aws_region="us-east-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
        infrastructure_api_key=INFRASTRUCTURE_TEST_API_KEY,
        secret_manager_type="env",
        log_level="INFO",
        log_destination="stdout",
        monitoring_enabled=False,
    )
    monkeypatch.setenv("JWT_SECRET", JWT_TEST_SECRET)

    with mock_aws():
        boto3.client("s3", region_name=settings.aws_region).create_bucket(
            Bucket=settings.s3_bucket_name or "test-app-bucket"
        )
        s3_client = S3Client(
            settings,
            client=boto3.client("s3", region_name=settings.aws_region),
        )
        storage = StorageService(settings, s3_client=s3_client)

        def override_get_db():
            db = session_factory()
            try:
                yield db
            finally:
                db.close()

        app = create_app()
        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_storage_service] = lambda: storage
        get_settings.cache_clear()
        get_bootstrap_settings.cache_clear()

        tokens = {key: _token_for(user, settings) for key, user in seeded_users.items()}

        with TestClient(app) as client:
            client.settings = settings
            client.infra_headers = {"X-Infrastructure-Api-Key": INFRASTRUCTURE_TEST_API_KEY}
            client.admin_headers = {"Authorization": f"Bearer {tokens['admin']}"}
            client.member_headers = {"Authorization": f"Bearer {tokens['member']}"}
            client.viewer_headers = {"Authorization": f"Bearer {tokens['viewer']}"}
            client.inactive_headers = {"Authorization": f"Bearer {tokens['inactive']}"}
            yield client

        app.dependency_overrides.clear()
        get_settings.cache_clear()
        get_bootstrap_settings.cache_clear()
