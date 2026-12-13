import logging
import time

logger = logging.getLogger("ticket_api.notifications")


def send_booking_receipt(username: str, booking_id: int, seat_id: int) -> None:
    logger.info(
        "Начинаем формирование квитанции для %s (бронь #%s)...", username, booking_id
    )
    time.sleep(2)
    logger.info(
        "Квитанция успешно отправлена пользователю %s (бронь #%s, место #%s)",
        username,
        booking_id,
        seat_id,
    )


def send_cancellation_notice(username: str, booking_id: int) -> None:
    time.sleep(1)
    logger.info(
        "Возврат средств успешно произведен пользователю %s (бронь #%s)",
        username,
        booking_id,
    )
