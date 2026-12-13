from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db.database import get_db
from db.models import PromoCode, User
from dependencies import get_current_admin
from repositories.analytics_repo import get_top_spenders
from schemas import PromoCodeCreateIn, PromoCodeOut

router = APIRouter(tags=["Admin"])


@router.get("/analytics/top-spenders")
def read_top_spenders(
    limit: int = 5,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return get_top_spenders(db, limit)


@router.post(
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
