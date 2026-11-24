from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from db.models import Event, Seat


def get_available_seats(session: Session, event_id: int):
    stmt = (
        select(Seat)
        .where(Seat.event_id == event_id, Seat.is_booked.is_(False))
        .order_by(Seat.row, Seat.number)
    )
    return list(session.scalars(stmt).all())


def get_events_with_seats(session: Session):
    stmt = select(Event).options(selectinload(Event.seats))
    # stmt = select(Event)
    return list(session.scalars(stmt).all())
