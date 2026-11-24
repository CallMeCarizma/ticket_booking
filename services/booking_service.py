from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db.database import SessionLocal
from db.models import Booking, PromoCode, Seat, User
from utils.exceptions import (
    EntityNotFoundError,
    InsufficientFundsError,
    PromoCodeError,
    SeatAlreadyBookedError,
    PermissionDeniedError,
)


def book_seat(
    session: Session,
    user_id: int,
    seat_id: int,
    promo_code: str | None = None,
) -> Booking:
    try:
        user = session.get(User, user_id, with_for_update=True)
        if user is None:
            raise EntityNotFoundError("Пользователь не найден")

        seat = session.get(Seat, seat_id, with_for_update=True)
        if seat is None:
            raise EntityNotFoundError("Место не найдено")

        if seat.is_booked:
            raise SeatAlreadyBookedError("Место уже занято")

        price = seat.price
        promo = None
        if promo_code:
            promo = session.scalar(
                select(PromoCode).where(PromoCode.code == promo_code).with_for_update()
            )

            if promo is None:
                raise PromoCodeError("Промокод не найден")

            if promo.current_uses >= promo.max_uses:
                raise PromoCodeError("Лимит использований промокода исчерпан")

            price = seat.price * (100 - promo.discount_percent) // 100
            promo.current_uses += 1

        if user.balance < price:
            raise InsufficientFundsError(
                f"Недостаточно средств: нужно {price}, доступно {user.balance}"
            )
        user.balance -= price
        seat.is_booked = True

        booking = Booking(
            user_id=user.id,
            seat_id=seat.id,
            paid_price=price,
            promo_code_id=promo.id if promo else None,
        )

        session.add(booking)
        session.commit()
        session.refresh(booking)

        return booking

    except IntegrityError:
        session.rollback()
        raise SeatAlreadyBookedError("Место было выкуплено другим пользователем")
    except Exception:
        session.rollback()
        raise


def cancel_booking(session: Session, booking_id: int, user_id: int) -> None:
    with SessionLocal() as session, session.begin():
        booking = session.get(Booking, booking_id)
        if booking is None:
            raise EntityNotFoundError("Бронь не найдена")
        if booking.user_id != user_id:
            raise PermissionDeniedError("Доступ запрещён")
        user = session.get(User, booking.user_id, with_for_update=True)
        seat = session.get(Seat, booking.seat_id, with_for_update=True)
        if user is None:
            raise EntityNotFoundError("Пользователь не найден")

        if seat is None:
            raise EntityNotFoundError("Место не найдено")
        user.balance += booking.paid_price
        seat.is_booked = False

        session.delete(booking)


def cleanup_expired_bookings(timeout_minutes: int = 15) -> int:
    cutoff = datetime.now() - timedelta(minutes=timeout_minutes)

    with SessionLocal() as session, session.begin():
        expired_bookings = session.scalars(
            select(Booking)
            .where(
                Booking.status == "RESERVED",
                Booking.created_at < cutoff,
            )
            .order_by(Booking.user_id, Booking.id)
            .with_for_update()
        ).all()

        for booking in expired_bookings:
            user = session.get(User, booking.user_id, with_for_update=True)
            seat = session.get(Seat, booking.seat_id, with_for_update=True)

            if user is None:
                raise EntityNotFoundError("Пользователь не найден")
            if seat is None:
                raise EntityNotFoundError("Место не найдено")

            user.balance += booking.paid_price
            seat.is_booked = False
            session.delete(booking)

    return len(expired_bookings)
