"""Outbound Web Push behind an interface, so tests never touch the network.

`WebPushSender` mirrors `EmailSender`: a protocol plus one real adapter.
The adapter never logs the endpoint or the keys; on 410/404 it reports the
subscription as gone so the caller can mark it revoked.
"""

import base64
import binascii
import logging
from typing import Any, Protocol

from pywebpush import WebPushException, webpush_async

from app.core.config import Settings

logger = logging.getLogger(__name__)

_GONE_STATUS_CODES = frozenset({404, 410})


class WebPushDelivery:
    """The outcome of one delivery attempt."""

    __slots__ = ("delivered", "gone")

    def __init__(self, *, delivered: bool, gone: bool = False) -> None:
        self.delivered = delivered
        self.gone = gone


class WebPushSender(Protocol):
    async def send(
        self,
        *,
        endpoint: str,
        p256dh: str,
        auth: str,
        payload: str,
    ) -> WebPushDelivery: ...


def _decode_vapid_private_key(raw: str) -> str:
    """Return a base64url DER key for pywebpush from a raw EC key string."""
    raw = raw.strip()
    padding = "=" * (-len(raw) % 4)
    try:
        raw_bytes = base64.urlsafe_b64decode(raw + padding)
    except binascii.Error, ValueError:
        return raw
    # A raw P-256 private key is exactly 32 bytes; DER-encoded EC keys are longer.
    if len(raw_bytes) == 32:
        return (
            base64.urlsafe_b64encode(
                b"\x30\x77\x02\x01\x01\x04\x20"
                + raw_bytes
                + b"\xa0\x0a\x06\x08\x2a\x86\x48\xce\x3d\x03\x01\x07"
            )
            .rstrip(b"=")
            .decode()
        )
    return raw


class PyWebPushSender:
    """Delivers Web Push notifications with pywebpush and the VAPID keys."""

    def __init__(self, settings: Settings) -> None:
        self._vapid_private_key = settings.vapid_private_key
        self._vapid_subject = settings.vapid_subject

    async def send(
        self,
        *,
        endpoint: str,
        p256dh: str,
        auth: str,
        payload: str,
    ) -> WebPushDelivery:
        try:
            await webpush_async(
                subscription_info={
                    "endpoint": endpoint,
                    "keys": {"p256dh": p256dh, "auth": auth},
                },
                data=payload,
                vapid_private_key=_decode_vapid_private_key(self._vapid_private_key),
                vapid_claims={"sub": self._vapid_subject},
                timeout=15,
            )
        except WebPushException as exc:
            gone = self._is_gone(exc)
            if not gone:
                logger.warning("web push delivery failed without a subscription problem")
            return WebPushDelivery(delivered=False, gone=gone)
        except Exception:
            logger.exception("web push delivery failed unexpectedly")
            return WebPushDelivery(delivered=False)

        return WebPushDelivery(delivered=True)

    @staticmethod
    def _is_gone(exc: WebPushException) -> bool:
        response = exc.response
        status_code: Any = None
        if response is not None:
            status_code = getattr(response, "status_code", None) or getattr(
                response, "status", None
            )
        return status_code in _GONE_STATUS_CODES


class DisabledWebPushSender:
    """A sender for environments without VAPID keys; every send is a no-op."""

    async def send(
        self,
        *,
        endpoint: str,
        p256dh: str,
        auth: str,
        payload: str,
    ) -> WebPushDelivery:
        logger.info("web push is disabled; notification was not sent")
        return WebPushDelivery(delivered=False)
