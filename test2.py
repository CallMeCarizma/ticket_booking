from db.database import SessionLocal, init_db
from db.models import Seat, User
from repositories.analytics_repo import get_event_stats, get_top_spenders
from services.booking_service import book_seat, cancel_booking
from utils.exceptions import InsufficientFundsError, SeatAlreadyBookedError
from utils.seed import seed_database


def main():
    init_db()
    seed_database()
    with SessionLocal() as session:
        print("\n--- 1. Успешная покупка билета ---")
        # Пользователь sanchous (id=1, баланс 5000) покупает место id=1 (1 ряд, цена 1500)
        booking1 = book_seat(session, user_id=1, seat_id=1)
        booking2 = book_seat(session, user_id=1, seat_id=5)  # 2 ряд, цена 800
        print(f"✅ Созданы брони: {booking1}, {booking2}")

        print("\n--- 2. Проверка защиты от повторной покупки того же места ---")
        try:
            # Пользователь alice (id=2) пытается купить уже занятое место id=1
            book_seat(session, user_id=2, seat_id=1)
        except SeatAlreadyBookedError as e:
            print(f"🛡 Ожидаемая ошибка перехвачена: {e}")

        print("\n--- 3. Проверка защиты при нехватке баланса (тест отката транзакции) ---")
        try:
            # Пользователь bob (id=3, баланс 300) пытается купить место id=2 (цена 1500)
            book_seat(session, user_id=3, seat_id=2)
        except InsufficientFundsError as e:
            print(f"🛡 Ожидаемая ошибка перехвачена: {e}")

        print("\n--- 4. Аналитика по мероприятию и пользователям ---")
        stats = get_event_stats(session, event_id=1)
        print("📊 Статистика концерта #1:", stats)
        assert stats["sold_tickets"] == 2
        assert stats["total_revenue"] == 2300  # 1500 + 800

        top_users = get_top_spenders(session)
        print("🏆 Топ покупателей:")
        for u in top_users:
            print(
                f"   - {u['username']}: билетов {u['tickets_bought']}, потрачено {u['total_spent']}"
            )

        print("\n--- 5. Тестируем отмену брони и возврат средств ---")
        cancel_booking(session, booking1.id, 1)
        user = session.get(User, 1)
        seat = session.get(Seat, 1)
        assert user is not None and seat is not None
        print(
            f"🔄 После возврата: баланс {user.username} = {user.balance}, место #1 свободно = {not seat.is_booked}"
        )
        assert (
            user.balance == 4200
        )  # Было 5000 -> купил 1500 и 800 (2700) -> вернул 1500 (4200)
        assert seat.is_booked is False

        print("\n Все транзакции и агрегации работают штатно.")


if __name__ == "__main__":
    main()
