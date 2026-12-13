import time
from collections import defaultdict

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from db.database import get_db
from db.models import User
from utils.security import decode_access_token

LOGIN_ATTEMPTS: dict[str, int] = defaultdict(int)
LAST_ATTEMPT: dict[str, float] = defaultdict(float)
BLOCKED_UNTIL: dict[str, float] = defaultdict(float)

MAX_LOGIN_ATTEMPTS = 5
BASE_DELAY = 1
MAX_DELAY = 300
RESET_SECONDS = 600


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


def rate_limit_login(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()

    if now - LAST_ATTEMPT[client_ip] >= RESET_SECONDS:
        LOGIN_ATTEMPTS[client_ip] = 0
        BLOCKED_UNTIL[client_ip] = 0

    if now < BLOCKED_UNTIL[client_ip]:
        remaining = int(BLOCKED_UNTIL[client_ip] - now) + 1

        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Попробуйте через {remaining} сек.",
            headers={"Retry-After": str(remaining)},
        )

    LOGIN_ATTEMPTS[client_ip] += 1
    LAST_ATTEMPT[client_ip] = now

    attempts = LOGIN_ATTEMPTS[client_ip]

    if attempts > MAX_LOGIN_ATTEMPTS:
        delay = min(
            BASE_DELAY * 2 ** (attempts - MAX_LOGIN_ATTEMPTS - 1),
            MAX_DELAY,
        )

        BLOCKED_UNTIL[client_ip] = now + delay
