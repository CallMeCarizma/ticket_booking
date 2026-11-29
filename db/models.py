from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    balance: Mapped[int] = mapped_column(default=0)
    is_admin: Mapped[bool] = mapped_column(default=False)

    bookings: Mapped[list["Booking"]] = relationship(back_populates="user")

    hashed_password: Mapped[str] = mapped_column(String(255))


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    date: Mapped[datetime] = mapped_column(index=True)
    venue: Mapped[str] = mapped_column(String(150), server_default="Main Arena")
    city: Mapped[str] = mapped_column(String(100), server_default="Moscow")
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    seats: Mapped[list["Seat"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )


class Seat(Base):
    __tablename__ = "seats"
    __table_args__ = ( 
        UniqueConstraint("event_id", "row", "number", name="uq_event_seat"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"))
    row: Mapped[int]
    number: Mapped[int]
    price: Mapped[int]
    is_booked: Mapped[bool] = mapped_column(default=False)
    booking: Mapped["Booking"] = relationship(back_populates="seat")

    event: Mapped["Event"] = relationship(back_populates="seats")


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    seat_id: Mapped[int] = mapped_column(ForeignKey("seats.id"), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    user: Mapped["User"] = relationship(back_populates="bookings")
    seat: Mapped["Seat"] = relationship(back_populates="booking")
    paid_price: Mapped[int]
    promo_code_id: Mapped[int | None] = mapped_column(
        ForeignKey("promocodes.id"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(default="RESERVED")


class PromoCode(Base):
    __tablename__ = "promocodes"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(unique=True)
    discount_percent: Mapped[int]
    max_uses: Mapped[int]
    current_uses: Mapped[int] = mapped_column(default=0)
