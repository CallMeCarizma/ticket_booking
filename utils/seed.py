from datetime import datetime

from sqlalchemy import delete, text

from db.database import SessionLocal
from db.models import Booking, Event, PromoCode, Seat, User
from utils.security import hash_password


def seed_database():
    with SessionLocal() as session:
        if session.get_bind().dialect.name == "postgresql":
            session.execute(
                text(
                    "TRUNCATE TABLE bookings, seats, events, promocodes, users "
                    "RESTART IDENTITY"
                )
            )
        else:
            for model in (Booking, Seat, Event, PromoCode, User):
                session.execute(delete(model))
        users = [
            User(username="alice", balance=5000, hashed_password=hash_password("123456")),
            User(username="anna", balance=9000, hashed_password=hash_password("123456")),
            User(username="anton", balance=300, hashed_password=hash_password("123456")),
        ]

        Cinema_Night = Event(title="Cinema Night", date=datetime(2026, 11, 15, 19, 0))
        Cinema_Night.seats = [
            Seat(row=row, number=num, price=1500 if row == 1 else 800)
            for row in range(1, 4)
            for num in range(1, 5)
        ]
        Concert = Event(title="Concert", date=datetime(2026, 11, 16, 19, 0))
        Concert.seats = [
            Seat(row=row, number=num, price=1500 if row == 1 else 800)
            for row in range(1, 4)
            for num in range(1, 5)
        ]
        rock2026 = PromoCode(code="ROCK2026", discount_percent=20, max_uses=3)
        session.add_all(users)
        session.add(Cinema_Night)
        session.add(Concert)
        session.add(rock2026)
        session.commit()
