from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db.database import get_db
from db.models import User
from schemas import TokenOut, UserOut, UserRegisterIn
from utils.security import create_access_token, hash_password, verify_password
from dependencies import rate_limit_login
router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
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


@router.post("/login", response_model=TokenOut)
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
    dependencies=[Depends(rate_limit_login)]
):
    user = db.scalar(select(User).where(User.username == form_data.username))

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=401, detail="Неверное имя пользователя или пароль"
        )

    access_token = create_access_token(user.id)
    return {"access_token": access_token, "token_type": "bearer"}
