from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session

from db.database import get_db
from db.models import User
from dependencies import get_current_admin, get_current_user
from schemas import (
    BookingCreateIn,
    BookingOut,
    CleanupOut,
)
from services.booking_service import book_seat, cancel_booking, cleanup_expired_bookings
from services.notification_service import send_booking_receipt, send_cancellation_notice

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: BookingCreateIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking = book_seat(
        session=db,
        user_id=current_user.id,
        seat_id=payload.seat_id,
        promo_code=payload.promo_code,
    )

    background_tasks.add_task(
        send_booking_receipt,
        username=current_user.username,
        booking_id=booking.id,
        seat_id=booking.seat_id,
    )

    return booking


@router.delete("/{booking_id}", status_code=204)
def delete_booking(
    booking_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cancel_booking(session=db, booking_id=booking_id, user_id=current_user.id)
    background_tasks.add_task(
        send_cancellation_notice,
        username=current_user.username,
        booking_id=booking_id,
    )


@router.post("/cleanup", response_model=CleanupOut)
def cleanup_bookings(
    db: Session = Depends(get_db),
    timeout_minutes: int = Query(default=15, gt=0),
    admin: User = Depends(get_current_admin),
) -> CleanupOut:
    return CleanupOut(deleted_bookings=cleanup_expired_bookings(db, timeout_minutes))
