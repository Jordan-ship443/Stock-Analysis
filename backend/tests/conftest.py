import os

import pytest
from moto import mock_aws

# Make sure tests never talk to real AWS.
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ["JWT_SECRET"] = "test-secret-key-that-is-long-enough-for-hs256"
os.environ.pop("DYNAMODB_ENDPOINT", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings, get_settings, reset_settings  # noqa: E402
from app.db import Database  # noqa: E402
from app.dependencies import get_db, get_stock_service  # noqa: E402
from app.main import create_app  # noqa: E402
from app.stock_service import StockService  # noqa: E402

from .fakes import FakeIndustry, FakeTicker  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    reset_settings()
    return get_settings()


@pytest.fixture
def db(settings):
    with mock_aws():
        database = Database(settings)
        database.create_tables()
        yield database


@pytest.fixture
def stock_service() -> StockService:
    return StockService(ticker_factory=FakeTicker, industry_factory=FakeIndustry)


@pytest.fixture
def client(db, stock_service):
    app = create_app(run_lifespan=False)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_stock_service] = lambda: stock_service
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client):
    response = client.post(
        "/api/auth/register", json={"username": "jordan", "password": "secret123"}
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['token']}"}
