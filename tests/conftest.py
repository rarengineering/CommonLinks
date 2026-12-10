from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlmodel import Session

from backend.core.config import Settings
from backend.core.security import hash_password
from backend.main import create_app
from models.user import User

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "correct-horse-battery"
TEST_JWT_SECRET = "test-secret-that-is-at-least-32-bytes-long"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Settings that point to a fresh temp directory; never touches real data."""
    return Settings(
        _env_file=None,  # ignore the developer's .env
        data_dir=tmp_path,
        jwt_secret=SecretStr(TEST_JWT_SECRET),
        cookie_secure=False,  # TestClient talks plain http
        bcrypt_rounds=4,  # fast hashing in tests
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_user(app: FastAPI, settings: Settings) -> User:
    user = User(
        username=ADMIN_USERNAME,
        password_hash=hash_password(ADMIN_PASSWORD, settings.bcrypt_rounds),
    )
    with Session(app.state.engine) as session:
        session.add(user)
        session.commit()
        session.refresh(user)
    return user


@pytest.fixture
def admin_client(client: TestClient, admin_user: User) -> TestClient:
    """A client that is logged in as admin."""
    response = client.post(
        "/api/v1/auth/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200
    return client
