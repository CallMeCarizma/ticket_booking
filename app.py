from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from db.database import SessionLocal
from routers import admin, auth, bookings, events, users
from utils.exceptions import (
    BookingError,
    EntityNotFoundError,
    InsufficientFundsError,
    PermissionDeniedError,
    PromoCodeError,
    SeatAlreadyBookedError,
)
from utils.seed import seed_database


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


app.include_router(auth.router)
app.include_router(events.router)
app.include_router(bookings.router)
app.include_router(users.router)
app.include_router(admin.router)
