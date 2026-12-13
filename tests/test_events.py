from datetime import datetime

from db.models import Event
from .conftest import TestingSessionLocal, auth_headers, client


def test_get_events() -> None:
    response = client.get("/events")

    assert response.status_code == 200
    data = response.json()
    assert {event["title"] for event in data["items"]} == {
        "Cinema Night",
        "Concert",
    }
    assert data["total"] == 2
    assert data["limit"] == 10
    assert data["offset"] == 0


def test_events_pagination_and_filters() -> None:
    with TestingSessionLocal() as session:
        session.add_all(
            [
                Event(
                    title="Jazz Evening",
                    date=datetime(2026, 12, 1, 19),
                    venue="Blue Hall",
                    city="Paris",
                ),
                Event(
                    title="Jazz Matinee",
                    date=datetime(2026, 12, 2, 15),
                    venue="River Hall",
                    city="Paris",
                ),
                Event(
                    title="Jazz Night",
                    date=datetime(2026, 12, 3, 20),
                    venue="Red Hall",
                    city="London",
                ),
                Event(
                    title="Classical Evening",
                    date=datetime(2026, 12, 4, 19),
                    venue="Blue Hall",
                    city="Paris",
                ),
            ]
        )
        session.commit()

    response = client.get(
        "/events", params={"city": "Paris", "search": "Jazz", "limit": 1}
    )
    data = response.json()

    assert response.status_code == 200
    assert len(data["items"]) == 1
    assert data["items"][0]["title"] == "Jazz Evening"
    assert data["items"][0]["city"] == "Paris"
    assert data["total"] == 2
    assert data["limit"] == 1
    assert data["offset"] == 0

    next_page = client.get(
        "/events",
        params={"city": "Paris", "search": "Jazz", "limit": 1, "offset": 1},
    )
    assert next_page.status_code == 200
    assert [event["title"] for event in next_page.json()["items"]] == ["Jazz Matinee"]
    assert next_page.json()["total"] == 2
    assert next_page.json()["limit"] == 1
    assert next_page.json()["offset"] == 1


def test_events_date_from_is_inclusive_and_total_precedes_pagination() -> None:
    with TestingSessionLocal() as session:
        session.add(
            Event(
                title="Late Concert",
                date=datetime(2026, 11, 17, 19),
                venue="Main Hall",
                city="Moscow",
            )
        )
        session.commit()

    response = client.get(
        "/events",
        params={"date_from": "2026-11-16T19:00:00", "limit": 1, "offset": 1},
    )
    data = response.json()

    assert response.status_code == 200
    assert [event["title"] for event in data["items"]] == ["Late Concert"]
    assert data["total"] == 2
    assert data["limit"] == 1
    assert data["offset"] == 1


def test_events_date_from_returns_empty_results_and_page() -> None:
    empty_results = client.get("/events", params={"date_from": "2026-11-17T19:00:00"})
    empty_page = client.get("/events", params={"limit": 1, "offset": 2})

    assert empty_results.status_code == 200
    assert empty_results.json()["items"] == []
    assert empty_results.json()["total"] == 0
    assert empty_page.status_code == 200
    assert empty_page.json()["items"] == []
    assert empty_page.json()["total"] == 2


def test_events_rejects_invalid_date_from() -> None:
    response = client.get("/events", params={"date_from": "not-a-date"})

    assert response.status_code == 422


def test_get_single_event_and_404() -> None:
    found = client.get("/events/1")
    missing = client.get("/events/9999")

    assert found.status_code == 200
    assert found.json()["id"] == 1
    assert found.json()["title"] == "Cinema Night"
    assert missing.status_code == 404


def test_patch_event_admin_only() -> None:
    denied = client.patch(
        "/events/1", json={"venue": "Renamed Arena"}, headers=auth_headers("anna")
    )
    updated = client.patch(
        "/events/1",
        json={"venue": "Renamed Arena"},
        headers=auth_headers("alice"),
    )
    persisted = client.get("/events/1")

    assert denied.status_code == 403
    assert updated.status_code == 200
    assert updated.json()["venue"] == "Renamed Arena"
    assert persisted.status_code == 200
    assert persisted.json()["venue"] == "Renamed Arena"
    assert persisted.json()["title"] == "Cinema Night"
    assert persisted.json()["city"] == "Moscow"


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
    response = client.post("/events", json=payload, headers=auth_headers("anna"))
    assert response.status_code == 403
    response = client.post("/events", json=payload, headers=auth_headers("alice"))
    assert response.status_code == 201
