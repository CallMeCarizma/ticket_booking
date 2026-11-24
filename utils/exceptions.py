class BookingError(Exception):
    pass


class SeatAlreadyBookedError(BookingError):
    pass


class InsufficientFundsError(BookingError):
    pass


class EntityNotFoundError(BookingError):
    pass


class PromoCodeError(BookingError):
    pass


class PermissionDeniedError(BookingError):
    pass
