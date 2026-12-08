from datetime import datetime

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from db.models import Event, Seat
from utils.exceptions import EntityNotFoundError


def _filtered_events_statement(
    city: str | None,
    search: str | None,
) -> Select[Event]:
    stmt = select(Event)

    if city:
        stmt = stmt.where(Event.city.ilike(city))
    if search:
        stmt = stmt.where(Event.title.ilike(f"%{search}%"))
    return stmt


def get_available_seats(session: Session, event_id: int):
    stmt = (
        select(Seat)
        .where(Seat.event_id == event_id, Seat.is_booked.is_(False))
        .order_by(Seat.row, Seat.number)
    )
    return list(session.scalars(stmt).all())


def get_events_with_seats(
    session: Session,
    city: str | None = None,
    search: str | None = None,
    limit: int = 10,
    offset: int = 0,
    date_from: datetime | None = None,
):
    stmt = select(Event).options(selectinload(Event.seats)).order_by(Event.date)

    if city:
        stmt = stmt.where(Event.city.ilike(city))
    if search:
        stmt = stmt.where(Event.title.ilike(f"%{search}%"))
    if date_from:
        stmt = stmt.where(Event.date >= date_from)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    events_stmt = (
        stmt.options(selectinload(Event.seats))
        .order_by(Event.date)
        .limit(limit)
        .offset(offset)
    )
    events = list(session.scalars(events_stmt).all())
    return events, total


def get_event_by_id(session: Session, event_id: int) -> Event:
    event = session.scalar(
        select(Event).options(selectinload(Event.seats)).where(Event.id == event_id)
    )
    if not event:
        raise EntityNotFoundError(f"Мероприятие id={event_id} не найдено")
    return event
