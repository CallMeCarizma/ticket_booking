import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import app
from db.database import Base, get_db
from utils.seed import seed_database

TEST_DB_URL = "sqlite:///test_tickets.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=test_engine, expire_on_commit=False)


def override_get_db():
    with TestingSessionLocal() as session:
        yield session


@pytest.fixture(autouse=True)
def setup_test_db():
    # Подменяем SessionLocal в сервисах и get_db в FastAPI на тестовую БД
    app.dependency_overrides[get_db] = override_get_db

    Base.metadata.create_all(bind=test_engine)
    seed_database()

    yield

    app.dependency_overrides.clear()
    test_engine.dispose()
    if os.path.exists("test_tickets.db"):
        os.remove("test_tickets.db")


client = TestClient(app)


def test_get_events() -> None:
    response = client.get("/events")

    assert response.status_code == 200
    events = response.json()
    assert {event["title"] for event in events} == {"Cinema Night", "Concert"}


def test_booking_and_conflict() -> None:
    payload = {"user_id": 1, "seat_id": 1}

    response = client.post("/bookings", json=payload)
    conflict = client.post("/bookings", json=payload)

    assert response.status_code == 201
    assert response.json()["seat_id"] == 1
    assert conflict.status_code == 409


def test_create_promo_and_book_with_discount() -> None:
    payload = {"code": "HALFOFF", "discount_percent": 50, "max_uses": 2}

    created = client.post("/promocodes", json=payload)
    duplicate = client.post("/promocodes", json=payload)
    booking = client.post(
        "/bookings",
        json={"user_id": 1, "seat_id": 1, "promo_code": "HALFOFF"},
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
    invalid_booking = client.post(
        "/bookings", json={"user_id": -10, "seat_id": 1}
    )
    invalid_promo = client.post(
        "/promocodes",
        json={"code": "BAD", "discount_percent": 100, "max_uses": 0},
    )
    invalid_cleanup = client.post("/bookings/cleanup?timeout_minutes=0")

    assert invalid_booking.status_code == 422
    assert invalid_promo.status_code == 422
    assert invalid_cleanup.status_code == 422
