import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import app
from db.database import Base, get_db
from db.models import User
from utils.seed import seed_database

TEST_DB_URL = "sqlite:///test_tickets.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=test_engine, expire_on_commit=False)


def override_get_db():
    with TestingSessionLocal() as session:
        yield session


@pytest.fixture(autouse=True)
def setup_test_db():
    # Подменяем get_db в FastAPI на тестовую БД
    app.dependency_overrides[get_db] = override_get_db

    Base.metadata.create_all(bind=test_engine)
    with TestingSessionLocal() as session:
        seed_database(session)

    yield

    app.dependency_overrides.clear()
    test_engine.dispose()
    if os.path.exists("test_tickets.db"):
        os.remove("test_tickets.db")


client = TestClient(app)


def auth_headers(username: str, password: str = "123456") -> dict[str, str]:
    login = client.post(
        "/auth/login", data={"username": username, "password": password}
    )
    assert login.status_code == 200, f"Login failed for {username}: {login.text}"
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_get_events() -> None:
    response = client.get("/events")

    assert response.status_code == 200
    events = response.json()
    assert {event["title"] for event in events} == {"Cinema Night", "Concert"}


def test_booking_and_conflict() -> None:
    headers = auth_headers("alice")
    payload = {"seat_id": 1}

    response = client.post("/bookings", json=payload, headers=headers)
    conflict = client.post("/bookings", json=payload, headers=headers)

    assert response.status_code == 201
    assert response.json()["seat_id"] == 1
    assert conflict.status_code == 409


def test_create_promo_and_book_with_discount() -> None:
    payload = {"code": "HALFOFF", "discount_percent": 50, "max_uses": 2}
    headers = auth_headers("alice")

    created = client.post("/promocodes", json=payload, headers=headers)
    duplicate = client.post("/promocodes", json=payload, headers=headers)
    booking = client.post(
        "/bookings",
        json={"seat_id": 1, "promo_code": "HALFOFF"},
        headers=headers,
    )
    stats = client.get("/events/1/stats")

    assert created.status_code == 201
    assert created.json() == {
        "id": 2,
        "code": "HALFOFF",
        "discount_percent": 50,
        "max_uses": 2,
        "current_uses": 0,
    }
    assert duplicate.status_code == 409
    assert booking.status_code == 201
    assert stats.status_code == 200
    assert stats.json()["total_revenue"] == 750


def test_invalid_payload_validation() -> None:
    headers = auth_headers("alice")
    invalid_booking = client.post("/bookings", json={"seat_id": 0}, headers=headers)
    invalid_promo = client.post(
        "/promocodes",
        json={"code": "BAD", "discount_percent": 100, "max_uses": 0},
        headers=headers,
    )
    invalid_cleanup = client.post(
        "/bookings/cleanup?timeout_minutes=0", headers=headers
    )

    assert invalid_booking.status_code == 422
    assert invalid_promo.status_code == 422
    assert invalid_cleanup.status_code == 422


def test_booking_requires_auth() -> None:
    response = client.post("/bookings", json={"seat_id": 1})

    assert response.status_code == 401


def test_cannot_cancel_foreign_booking() -> None:
    booking = client.post(
        "/bookings", json={"seat_id": 1}, headers=auth_headers("alice")
    )
    assert booking.status_code == 201

    cancelled = client.delete(
        f"/bookings/{booking.json()['id']}", headers=auth_headers("anna")
    )
    owner_cancelled = client.delete(
        f"/bookings/{booking.json()['id']}", headers=auth_headers("alice")
    )

    assert cancelled.status_code == 403
    assert owner_cancelled.status_code == 204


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


def test_top_up_credits_only_authenticated_user() -> None:
    response = client.post(
        "/users/me/top-up", json={"amount": 100}, headers=auth_headers("anna")
    )

    with TestingSessionLocal() as session:
        anna = session.query(User).filter_by(username="anna").one()
        alice = session.query(User).filter_by(username="alice").one()

        assert response.status_code == 200
        assert response.json()["username"] == "anna"
        assert anna.balance == 9100
        assert alice.balance == 5000


@pytest.mark.parametrize("amount", [0, -1, 100001])
def test_top_up_rejects_invalid_amounts(amount: int) -> None:
    response = client.post(
        "/users/me/top-up",
        json={"amount": amount},
        headers=auth_headers("anna"),
    )

    assert response.status_code == 422


def test_top_up_requires_auth_and_accepts_maximum_amount() -> None:
    unauthenticated = client.post("/users/me/top-up", json={"amount": 100000})
    accepted = client.post(
        "/users/me/top-up", json={"amount": 100000}, headers=auth_headers("anna")
    )

    assert unauthenticated.status_code == 401
    assert accepted.status_code == 200
    assert accepted.json()["balance"] == 109000

def test_create_event_admin_only() -> None:
    payload = {
        "title": "Большой концерт",
        "date": "2026-12-31T20:00:00",
        "venue": "Main Arena",
        "city": "Moscow",
        "description": "Новогодний концерт",
        "rows": 3,
        "seats_per_row": 4,
        "base_price": 1000,
    }
    response = client.post(
        "/events",
        json=payload,
        headers=auth_headers("anna"),
    )
    assert response.status_code == 403
    response = client.post(
        "/events",
        json=payload,
        headers=auth_headers("alice"),
    )
    assert response.status_code == 201
