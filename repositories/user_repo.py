from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import Booking, Event, Seat, User


def get_user_by_username(session: Session, username: str) -> User | None:
    stmt = select(User).where(User.username == username)
    return session.scalar(stmt)


def get_rich_users(session: Session, min_balance: int) -> list[User]:
    stmt = select(User).where(User.balance >= min_balance).order_by(User.balance.desc())
    return list(session.scalars(stmt).all())


def get_user_tickets(session: Session, user_id: int) -> list[dict]:
    stmt = (
        select(
            Booking.id.label("booking_id"),
            Event.title.label("event_title"),
            Event.date.label("event_date"),
            Seat.row.label("row"),
            Seat.number.label("seat_number"),
            Booking.paid_price.label("price"),
        )
        .select_from(Booking)
        .join(Seat, Booking.seat_id == Seat.id)
        .join(Event, Seat.event_id == Event.id)
        .where(
            Booking.user_id == user_id,
            Booking.status == "PAID",
        )
        .order_by(Event.date.asc())
    )

    return [dict(row) for row in session.execute(stmt).mappings()]
