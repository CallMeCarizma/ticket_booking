from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SeatOut(BaseModel):
    id: int
    row: int
    number: int
    price: int
    is_booked: bool

    model_config = ConfigDict(from_attributes=True)


class EventOut(BaseModel):
    id: int
    title: str
    date: datetime
    seats: list[SeatOut] = []
    venue: str
    city: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class EventPageOut(BaseModel):
    items: list[EventOut]
    total: int


class BookingCreateIn(BaseModel):
    seat_id: int = Field(gt=0)
    promo_code: str | None = Field(default=None, min_length=3, max_length=20)


class BookingOut(BaseModel):
    id: int
    user_id: int
    seat_id: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EventStatsOut(BaseModel):
    total_seats: int
    sold_tickets: int
    free_seats: int
    total_revenue: int

    model_config = ConfigDict(from_attributes=True)


class PromoCodeCreateIn(BaseModel):
    code: str = Field(min_length=4, max_length=15)
    discount_percent: int = Field(ge=1, le=90)
    max_uses: int = Field(gt=0)

    @field_validator("code")
    @classmethod
    def uppercase_code(cls, value: str) -> str:
        return value.upper()


class PromoCodeOut(BaseModel):
    id: int
    code: str
    discount_percent: int
    max_uses: int
    current_uses: int

    model_config = ConfigDict(from_attributes=True)


class CleanupOut(BaseModel):
    deleted_bookings: int


class UserRegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=4, max_length=64)
    balance: int = Field(default=5000, ge=0)


class TopUpIn(BaseModel):
    amount: int = Field(gt=0, le=100_000, description="Сумма пополнения")


class UserOut(BaseModel):
    id: int
    username: str
    balance: int

    model_config = ConfigDict(from_attributes=True)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EventCreateIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    date: datetime
    venue: str = Field(default="Main Arena", min_length=2, max_length=150)
    city: str = Field(default="Moscow", min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    rows: int = Field(ge=1, le=20, description="Количество рядов")
    seats_per_row: int = Field(ge=1, le=30, description="Мест в каждом ряду")
    base_price: int = Field(gt=0, description="Базовая цена билета")


class EventUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=150)
    date: datetime | None = None
    venue: str | None = Field(default=None, min_length=2, max_length=150)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class PaginatedEventsOut(BaseModel):
    items: list[EventOut]
    total: int
    limit: int
    offset: int
