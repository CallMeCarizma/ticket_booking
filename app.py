import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from config import settings
from db.database import SessionLocal, get_db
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


app = FastAPI(title="Ticket Booking API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


@app.get("/health", tags=["System"])
def healthcheck(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "version": app.version,
            "database": "connected",
            "timestamp": datetime.now(UTC).isoformat(),
        }
    except Exception as exc:
        logger.error("Ошибка подключения к БД в /health: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        )


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("ticket_api")


@app.middleware("http")
async def log_requests_middleware(request: Request, call_next):
    start_time = time.perf_counter()
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    # Передаем запрос дальше в нужный роут и ждем ответ
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("[%s] Необработанная ошибка сервера", request_id)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal Server Error", "request_id": request_id},
        )
    process_time_ms = (time.perf_counter() - start_time) * 1000
    response.headers["X-Process-Time-Ms"] = f"{process_time_ms:.2f}"
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "[%s] %s %s -> %s (%.2f ms)",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        process_time_ms,
    )
    return response
