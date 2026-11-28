"""Hashing and secrets for authentication."""

import hashlib
import hmac
import secrets
import string

CODE_ALPHABET = string.digits


def generate_numeric_code(length: int) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def hash_code(code: str, secret: str) -> str:
    """Keyed hash, so a database leak does not expose usable codes."""
    return hmac.new(secret.encode(), code.encode(), hashlib.sha256).hexdigest()


def codes_match(code: str, token_hash: str, secret: str) -> bool:
    return hmac.compare_digest(hash_code(code, secret), token_hash)


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Sessions have 256 bits of entropy, so a plain hash is enough."""
    return hashlib.sha256(token.encode()).hexdigest()
