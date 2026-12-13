from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.database import get_db
from db.models import User
from dependencies import get_current_user
from repositories.user_repo import get_user_tickets
from schemas import TopUpIn, UserOut

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/{user_id}/tickets")
def read_user_tickets(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    return get_user_tickets(db, current_user.id)


@router.post("/me/top-up", response_model=UserOut, tags=["Users"])
def top_up_balance(
    payload: TopUpIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user.balance += payload.amount
    db.commit()
    db.refresh(current_user)
    return current_user
