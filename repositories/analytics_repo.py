from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from db.models import Booking, Seat, User


def get_event_stats(session: Session, event_id: int) -> dict:
    event = select(
        func.count(Seat.id).label("total_seats"),
        func.coalesce(func.sum(case((Seat.is_booked.is_(True), 1), else_=0)), 0).label(
            "sold_tickets"
        ),
        func.coalesce(func.sum(Booking.paid_price), 0).label("total_revenue"),
    ).select_from(Seat).outerjoin(Booking, Booking.seat_id == Seat.id).where(
        Seat.event_id == event_id
    )
    row = session.execute(event).one()
    return {
        "total_seats": row.total_seats,
        "sold_tickets": row.sold_tickets,
        "total_revenue": row.total_revenue,
        "free_seats": row.total_seats - row.sold_tickets,
    }


def get_top_spenders(session, limit: int = 5):
    total_spent = func.coalesce(func.sum(Seat.price), 0).label("total_spent")
    tickets_bought = func.count(Booking.id).label("tickets_bought")
    stmt = (
        select(User.username, total_spent, tickets_bought)
        .outerjoin(Booking, User.id == Booking.user_id)
        .outerjoin(Seat, Booking.seat_id == Seat.id)
        .group_by(User.username)
        .order_by(total_spent.desc())
        .limit(limit)
    )
    return session.execute(stmt).mappings().all()
