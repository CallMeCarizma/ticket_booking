from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db.database import SessionLocal, get_db
from db.models import Event, PromoCode, Seat, User
from repositories.analytics_repo import get_event_stats, get_top_spenders
from repositories.event_repo import get_available_seats, get_events_with_seats
from repositories.user_repo import get_user_tickets
from schemas import (
    BookingCreateIn,
    BookingOut,
    CleanupOut,
    EventCreateIn,
    EventOut,
    EventStatsOut,
    PromoCodeCreateIn,
    PromoCodeOut,
    SeatOut,
    TokenOut,
    TopUpIn,
    UserOut,
    UserRegisterIn,
)
from services.booking_service import book_seat, cancel_booking, cleanup_expired_bookings
from utils.exceptions import (
    BookingError,
    EntityNotFoundError,
    InsufficientFundsError,
    PermissionDeniedError,
    PromoCodeError,
    SeatAlreadyBookedError,
)
from utils.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from utils.seed import seed_database

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    user_id = decode_access_token(token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невалидный или просроченный токен",
        )
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Пользователь не найден"
        )
    return user


def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ разрешен только администраторам",
        )
    return current_user


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as session:
        seed_database(session)
    yield


app = FastAPI(title="Ticket Booking API", lifespan=lifespan)


@app.exception_handler(BookingError)
async def booking_exception_handler(request: Request, exc: BookingError):
    if isinstance(exc, EntityNotFoundError):
        code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, SeatAlreadyBookedError):
        code = status.HTTP_409_CONFLICT
    elif isinstance(exc, (InsufficientFundsError, PromoCodeError)):
        code = status.HTTP_400_BAD_REQUEST
    elif isinstance(exc, PermissionDeniedError):
        code = status.HTTP_403_FORBIDDEN

    return JSONResponse(
        status_code=code,
        content={"error": exc.__class__.__name__, "detail": str(exc)},
    )


@app.get("/events", response_model=list[EventOut])
def read_events_with_seats(db: Session = Depends(get_db)):
    return get_events_with_seats(db)


@app.get("/events/{event_id}/seats", response_model=list[SeatOut])
def read_aviable_seats(event_id: int, db: Session = Depends(get_db)):
    return get_available_seats(db, event_id)


@app.get("/users/{user_id}/tickets")
def read_user_tickets(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    return get_user_tickets(db, current_user.id)


@app.get("/events/{event_id}/stats", response_model=EventStatsOut)
def read_event_stats(event_id: int, db: Session = Depends(get_db)):
    return get_event_stats(db, event_id)


@app.get("/analytics/top-spenders")
def read_top_spenders(
    limit: int = 5,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return get_top_spenders(db, limit)


@app.post("/bookings", response_model=BookingOut, status_code=201)
def create_booking(
    payload: BookingCreateIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return book_seat(
        session=db,
        user_id=current_user.id,
        seat_id=payload.seat_id,
        promo_code=payload.promo_code,
    )


@app.post(
    "/promocodes", response_model=PromoCodeOut, status_code=status.HTTP_201_CREATED
)
def create_promocode(
    payload: PromoCodeCreateIn,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    promo_code = PromoCode(
        code=payload.code,
        discount_percent=payload.discount_percent,
        max_uses=payload.max_uses,
    )
    db.add(promo_code)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT) from exc
    db.refresh(promo_code)
    return promo_code


@app.post("/bookings/cleanup", response_model=CleanupOut)
def cleanup_bookings(
    db: Session = Depends(get_db),
    timeout_minutes: int = Query(default=15, gt=0),
    admin: User = Depends(get_current_admin),
) -> CleanupOut:
    return CleanupOut(deleted_bookings=cleanup_expired_bookings(db, timeout_minutes))


@app.delete("/bookings/{booking_id}", status_code=204)
def delete_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cancel_booking(session=db, booking_id=booking_id, user_id=current_user.id)


@app.post("/auth/register", response_model=UserOut, status_code=201, tags=["Auth"])
def register_user(payload: UserRegisterIn, db: Session = Depends(get_db)):
    new_user = User(
        username=payload.username, hashed_password=hash_password(payload.password)
    )
    db.add(new_user)
    try:
        db.commit()
        db.refresh(new_user)
        return new_user
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Пользователь с таким именем уже существует"
        )


@app.post("/auth/login", response_model=TokenOut, tags=["Auth"])
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
):
    user = db.scalar(select(User).where(User.username == form_data.username))

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=401, detail="Неверное имя пользователя или пароль"
        )

    access_token = create_access_token(user.id)
    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/users/me/top-up", response_model=UserOut, tags=["Users"])
def top_up_balance(
    payload: TopUpIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user.balance += payload.amount
    db.commit()
    db.refresh(current_user)
    return current_user


@app.post("/events", response_model=EventOut, status_code=201, tags=["Events"])
def create_event(
    payload: EventCreateIn,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    new_event = Event(
        title=payload.title,
        date=payload.date,
        venue=payload.venue,
        city=payload.city,
        description=payload.description,
    )
    for row in range(1, payload.rows + 1):
        price = int(payload.base_price * 1.5) if row == 1 else payload.base_price

        for number in range(1, payload.seats_per_row + 1):
            new_event.seats.append(
                Seat(
                    row=row,
                    number=number,
                    price=price,
                )
            )
    db.add(new_event)
    db.commit()
    db.refresh(new_event)

    return new_event
