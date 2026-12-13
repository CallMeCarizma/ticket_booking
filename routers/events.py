from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from db.database import get_db
from db.models import Event, Seat, User
from dependencies import get_current_admin
from repositories.analytics_repo import get_event_stats
from repositories.event_repo import (
    get_available_seats,
    get_event_by_id,
    get_events_with_seats,
)
from schemas import (
    EventCreateIn,
    EventOut,
    EventStatsOut,
    EventUpdateIn,
    PaginatedEventsOut,
    SeatOut,
)

router = APIRouter(prefix="/events", tags=["Events"])


@router.get("/", response_model=PaginatedEventsOut)
def read_events_with_seats(
    city: str | None = Query(
        default=None, min_length=2, description="Фильтр по городу"
    ),
    search: str | None = Query(
        default=None, min_length=2, description="Поиск по названию"
    ),
    limit: int = Query(default=10, ge=1, le=50, description="Сколько записей вернуть"),
    offset: int = Query(default=0, ge=0, description="Сколько записей пропустить"),
    date_from: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
):
    items, total = get_events_with_seats(
        db, city=city, search=search, limit=limit, offset=offset, date_from=date_from
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/", response_model=EventOut, status_code=201, tags=["Events"])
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


@router.get("/{event_id}/stats", response_model=EventStatsOut)
def read_event_stats(event_id: int, db: Session = Depends(get_db)):
    return get_event_stats(db, event_id)


@router.get("/{event_id}/seats", response_model=list[SeatOut])
def read_aviable_seats(event_id: int, db: Session = Depends(get_db)):
    return get_available_seats(db, event_id)


@router.get("/{event_id}", response_model=EventOut)
def read_event_by_id(event_id: int, db: Session = Depends(get_db)):
    return get_event_by_id(db, event_id)


@router.patch("/{event_id}", response_model=EventOut)
def update_event(
    event_id: int,
    payload: EventUpdateIn,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    event = get_event_by_id(db, event_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(event, field, value)
    db.commit()
    db.refresh(event)
    return event
