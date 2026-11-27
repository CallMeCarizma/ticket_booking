import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from uuid import uuid4

from sqlalchemy import select

from db.database import SessionLocal, init_db
from db.models import Booking, Event, PromoCode, Seat, User
from services.booking_service import book_seat
from utils.exceptions import PromoCodeError
from utils.security import hash_password


def attempt_purchase(
    user_id: int,
    seat_id: int,
    barrier: threading.Barrier,
    promo_code: str,
) -> str:
    barrier.wait(timeout=30)
    with SessionLocal() as session:
        try:
            book_seat(
                session=session,
                user_id=user_id,
                seat_id=seat_id,
                promo_code=promo_code,
            )
            return "success"
        except PromoCodeError:
            return "promo_error"


def main() -> None:
    init_db()

    num_threads = 10
    run_id = uuid4().hex
    promo_code = f"ROCK2026_{run_id}"

    print("⚙️ Подготовка базы данных...")

    with SessionLocal() as session, session.begin():
        users = [
            User(
                username=f"hunter_{i}_{run_id}",
                balance=5000,
                hashed_password=hash_password("123456"),
            )
            for i in range(1, num_threads + 1)
        ]
        session.add_all(users)

        event = Event(
            title="Grand Finale Concert",
            date=datetime(2026, 12, 31, 20, 0),
        )

        event.seats = [
            Seat(row=1, number=i, price=1500) for i in range(1, num_threads + 1)
        ]
        session.add(event)

        promo = PromoCode(
            code=promo_code,
            discount_percent=20,
            max_uses=3,
            current_uses=0,
        )
        session.add(promo)

        session.flush()

        user_ids = [user.id for user in users]
        seat_ids = [seat.id for seat in event.seats]
        promo_id = promo.id

    print("\n🚀 Запуск 10 потоков с одним промокодом...\n")

    barrier = threading.Barrier(num_threads)
    results = []

    with ThreadPoolExecutor(max_workers=num_threads) as pool:
        futures = [
            pool.submit(
                attempt_purchase,
                user_id,
                seat_id,
                barrier,
                promo_code,
            )
            for user_id, seat_id in zip(user_ids, seat_ids)
        ]

        for future in as_completed(futures):
            results.append(future.result())

    success_count = results.count("success")
    error_count = results.count("promo_error")

    print(f"✅ Успешных покупок: {success_count}")
    print(f"❌ Ошибок промокода: {error_count}")

    assert success_count == 3, "Должно быть ровно 3 покупки"
    assert error_count == 7, "Должно быть ровно 7 PromoCodeError"

    print("\n--- ПРОВЕРКА ЦЕЛОСТНОСТИ БД ---")

    with SessionLocal() as session:
        promo = session.get(PromoCode, promo_id)

        assert promo is not None
        assert promo.current_uses == 3

        bookings = session.scalars(
            select(Booking).where(Booking.seat_id.in_(seat_ids))
        ).all()

        assert len(bookings) == 3

        users = session.scalars(select(User).where(User.id.in_(user_ids))).all()

        winners = [user for user in users if user.balance == 3800]
        losers = [user for user in users if user.balance == 5000]

        assert len(winners) == 3
        assert len(losers) == 7

        print(f"Использований промокода: {promo.current_uses}/3")
        print(f"Создано броней: {len(bookings)}")
        print(f"Пользователей со списанными деньгами: {len(winners)}")
        print(f"Пользователей с полным балансом: {len(losers)}")

    print("\n✅ СТРЕСС-ТЕСТ ПРОЙДЕН!")


if __name__ == "__main__":
    main()
