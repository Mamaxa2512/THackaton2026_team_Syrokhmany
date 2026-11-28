"""Domain errors for `auth`."""

from app.core.errors import AppError


class InvalidCode(AppError):
    status_code = 400
    code = "invalid_code"

    def __init__(self, message: str = "The code is invalid or expired.") -> None:
        super().__init__(message)
