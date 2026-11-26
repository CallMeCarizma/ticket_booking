from db.database import SessionLocal, init_db
from repositories.event_repo import get_available_seats, get_events_with_seats
from utils.seed import seed_database


def main():
    print("--- 1. Инициализация таблиц ---")
    init_db()

    print("\n--- 2. Заполнение тестовыми данными ---")
    with SessionLocal() as session:
        seed_database(session)
        print("\n--- 3. Выборка свободных мест концерта #1 ---")
        free_seats = get_available_seats(session, event_id=1)
        print(f"Найдено свободных мест: {len(free_seats)}")
        print("Первые 3 места:", free_seats[:3])

        print("\n--- 4. Проверка жадной загрузки (selectinload) ---")
        events = get_events_with_seats(session)
        for ev in events:
            print(f"Мероприятие '{ev.title}', всего мест в зале: {len(ev.seats)}")


if __name__ == "__main__":
    main()
