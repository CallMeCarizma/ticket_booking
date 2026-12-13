import pytest

from .conftest import auth_headers, client


def test_register_user_success() -> None:
    response = client.post(
        "/auth/register", json={"username": "newuser", "password": "secret"}
    )

    assert response.status_code == 201
    assert response.json()["username"] == "newuser"
    assert response.json()["balance"] == 0


def test_register_duplicate_user_returns_conflict() -> None:
    response = client.post(
        "/auth/register", json={"username": "alice", "password": "secret"}
    )

    assert response.status_code == 409


def test_login_success() -> None:
    response = client.post(
        "/auth/login", data={"username": "alice", "password": "123456"}
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_invalid_credentials_returns_unauthorized() -> None:
    response = client.post(
        "/auth/login", data={"username": "alice", "password": "wrong"}
    )

    assert response.status_code == 401


def test_admin_rbac_on_promocodes() -> None:
    payload = {"code": "ADMINONLY", "discount_percent": 10, "max_uses": 1}

    denied = client.post("/promocodes", json=payload, headers=auth_headers("anna"))
    created = client.post("/promocodes", json=payload, headers=auth_headers("alice"))

    assert denied.status_code == 403
    assert created.status_code == 201


@pytest.mark.parametrize(
    ("path", "method"),
    [("/bookings/cleanup", "post"), ("/analytics/top-spenders", "get")],
)
def test_cleanup_and_analytics_require_admin(path: str, method: str) -> None:
    request = getattr(client, method)

    assert request(path).status_code == 401
    assert request(path, headers=auth_headers("anna")).status_code == 403
    assert request(path, headers=auth_headers("alice")).status_code == 200
