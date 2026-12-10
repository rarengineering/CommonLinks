from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from backend.core.security import ACCESS_TOKEN_COOKIE, JWT_ALGORITHM
from models.user import User
from tests.conftest import ADMIN_PASSWORD, ADMIN_USERNAME, TEST_JWT_SECRET


def test_login_sets_http_only_cookie(client: TestClient, admin_user: User) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    )

    assert response.status_code == 200
    assert response.json() == {"username": ADMIN_USERNAME}
    cookie_header = response.headers["set-cookie"].lower()
    assert f"{ACCESS_TOKEN_COOKIE}=" in cookie_header
    assert "httponly" in cookie_header
    assert "samesite=strict" in cookie_header
    assert "path=/api" in cookie_header


def test_login_with_wrong_password_fails(client: TestClient, admin_user: User) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"username": ADMIN_USERNAME, "password": "wrong-password"}
    )

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_login_with_unknown_user_gives_same_error(client: TestClient, admin_user: User) -> None:
    wrong_password = client.post(
        "/api/v1/auth/login", json={"username": ADMIN_USERNAME, "password": "wrong-password"}
    )
    unknown_user = client.post(
        "/api/v1/auth/login", json={"username": "nobody", "password": "whatever"}
    )

    assert unknown_user.status_code == 401
    assert unknown_user.json() == wrong_password.json()


def test_me_requires_login(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_logged_in_admin(admin_client: TestClient) -> None:
    response = admin_client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json() == {"username": ADMIN_USERNAME}


def test_logout_removes_cookie(admin_client: TestClient) -> None:
    response = admin_client.post("/api/v1/auth/logout")

    assert response.status_code == 204
    assert admin_client.get("/api/v1/auth/me").status_code == 401


def test_expired_token_is_rejected(client: TestClient, admin_user: User) -> None:
    expired = jwt.encode(
        {"sub": ADMIN_USERNAME, "exp": datetime.now(UTC) - timedelta(minutes=1)},
        TEST_JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    client.cookies.set(ACCESS_TOKEN_COOKIE, expired)

    assert client.get("/api/v1/auth/me").status_code == 401


def test_token_with_wrong_signature_is_rejected(client: TestClient, admin_user: User) -> None:
    forged = jwt.encode(
        {"sub": ADMIN_USERNAME, "exp": datetime.now(UTC) + timedelta(minutes=5)},
        "an-attacker-secret-that-is-also-32-bytes",
        algorithm=JWT_ALGORITHM,
    )
    client.cookies.set(ACCESS_TOKEN_COOKIE, forged)

    assert client.get("/api/v1/auth/me").status_code == 401


def test_token_of_deleted_user_is_rejected(client: TestClient) -> None:
    token = jwt.encode(
        {"sub": "ghost", "exp": datetime.now(UTC) + timedelta(minutes=5)},
        TEST_JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    client.cookies.set(ACCESS_TOKEN_COOKIE, token)

    assert client.get("/api/v1/auth/me").status_code == 401
