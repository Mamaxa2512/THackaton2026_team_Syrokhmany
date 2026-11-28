"""Reject unsafe requests that come from a foreign origin.

Requests without an `Origin` header (curl, server-to-server, tests) are
allowed: browsers always send `Origin` for unsafe methods, so the check still
protects cookie-authenticated requests.
"""

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})


class OriginCheckMiddleware:
    def __init__(self, app: ASGIApp, *, allowed_origins: set[str]) -> None:
        self.app = app
        self.allowed_origins = allowed_origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in SAFE_METHODS:
            await self.app(scope, receive, send)
            return

        origin = Headers(scope=scope).get("origin")
        if origin is not None and origin.rstrip("/") not in self.allowed_origins:
            response = JSONResponse(
                status_code=403,
                content={
                    "error": {
                        "code": "forbidden",
                        "message": "Origin not allowed",
                    }
                },
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
