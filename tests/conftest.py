from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import app
from db.database import Base, get_db
from dependencies import (
    BLOCKED_UNTIL,
    LAST_ATTEMPT,
    LOGIN_ATTEMPTS,
)
from utils.seed import seed_database

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=test_engine, expire_on_commit=False)


def override_get_db():
    with TestingSessionLocal() as session:
        yield session


@pytest.fixture(autouse=True)
def setup_test_db():
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    with TestingSessionLocal() as session:
        seed_database(session)

    yield

    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    LOGIN_ATTEMPTS.clear()
    LAST_ATTEMPT.clear()
    BLOCKED_UNTIL.clear()

    yield

    LOGIN_ATTEMPTS.clear()
    LAST_ATTEMPT.clear()
    BLOCKED_UNTIL.clear()


client = TestClient(app)


def auth_headers(username: str, password: str = "123456") -> dict[str, str]:
    login = client.post(
        "/auth/login", data={"username": username, "password": password}
    )
    assert login.status_code == 200, f"Login failed for {username}: {login.text}"
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.fixture(autouse=True)
def mock_notifications(monkeypatch):
    receipt = MagicMock()
    cancellation = MagicMock()

    monkeypatch.setattr("routers.bookings.send_booking_receipt", receipt)
    monkeypatch.setattr("routers.bookings.send_cancellation_notice", cancellation)

    return {
        "receipt": receipt,
        "cancellation": cancellation,
    }
