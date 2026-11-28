"""Encryption for third-party tokens at rest.

Provider access and refresh tokens must never be readable from a database
dump. `FernetTokenCipher` uses symmetric authenticated encryption
(AES-128-CBC + HMAC) with a key that comes from the environment.
"""

import base64
import hashlib
import logging
from typing import Protocol

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


class TokenEncryptionUnavailable(AppError):
    status_code = 503
    code = "token_encryption_unavailable"


class TokenCipher(Protocol):
    """Encrypt and decrypt short secret strings."""

    def encrypt(self, value: str) -> str: ...

    def decrypt(self, value: str) -> str: ...


class FernetTokenCipher:
    def __init__(self, key: str | bytes) -> None:
        try:
            self._fernet = Fernet(key)
        except (TypeError, ValueError) as exc:
            raise TokenEncryptionUnavailable(
                "CALENDAR_TOKEN_ENCRYPTION_KEY is not a valid Fernet key"
            ) from exc

    def encrypt(self, value: str) -> str:
        return self._fernet.encrypt(value.encode()).decode()

    def decrypt(self, value: str) -> str:
        try:
            return self._fernet.decrypt(value.encode()).decode()
        except InvalidToken as exc:
            raise TokenEncryptionUnavailable("Stored token cannot be decrypted") from exc


def _derive_key(secret: str) -> str:
    """Derive a stable local-only key; production must set its own key."""
    digest = hashlib.sha256(f"event-experience:calendar:{secret}".encode()).digest()
    return base64.urlsafe_b64encode(digest).decode()


def get_token_cipher(settings: Settings) -> TokenCipher:
    key = settings.calendar_token_encryption_key.strip()
    if not key:
        if settings.app_env != "local":
            raise TokenEncryptionUnavailable("CALENDAR_TOKEN_ENCRYPTION_KEY is not configured")
        logger.warning(
            "CALENDAR_TOKEN_ENCRYPTION_KEY is empty; deriving a local key from SESSION_SECRET"
        )
        key = _derive_key(settings.session_secret)
    return FernetTokenCipher(key)
