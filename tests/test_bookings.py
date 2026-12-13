from unittest.mock import MagicMock

import pytest

from db.models import User

from .conftest import TestingSessionLocal, auth_headers, client





def test_booking_and_conflict(mock_notifications) -> None:
    headers = auth_headers("alice")
    payload = {"seat_id": 1}

    response = client.post("/bookings", json=payload, headers=headers)
    conflict = client.post("/bookings", json=payload, headers=headers)

    assert response.status_code == 201
    assert response.json()["seat_id"] == 1
    assert conflict.status_code == 409

    mock_notifications["receipt"].assert_called_once_with(
        username="alice",
        booking_id=response.json()["id"],
        seat_id=1,
    )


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


def test_cannot_cancel_foreign_booking(mock_notifications) -> None:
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
    mock_notifications["cancellation"].assert_called_once_with(
        username="alice",
        booking_id=booking.json()["id"],
    )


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
