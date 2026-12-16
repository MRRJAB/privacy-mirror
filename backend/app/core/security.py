"""Protection of the local HTTP server against other websites open in the same browser.

* Host allow-list: defeats DNS rebinding.
* Origin allow-list: cross-site requests are refused before any handler runs. CORS is never enabled.
* Session token: random per process, readable only by same-origin pages, required in a custom header. A cross-site
  page can neither read it nor send the header without a preflight, which is refused.

Other programs running under the same operating-system account are outside this boundary (see docs/THREAT_MODEL.md).
"""

from __future__ import annotations

import secrets
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

SESSION_TOKEN = secrets.token_urlsafe(32)
TOKEN_HEADER = "x-pm-token"  # noqa: S105 - header name
API = "/api/v1/"
_PUBLIC = {"/api/v1/health", "/api/v1/session"}
_LOCAL = {"127.0.0.1", "localhost", "[::1]"}

_HEADERS = {
    "content-security-policy": (
        "default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self' ws://127.0.0.1:* ws://localhost:*; object-src 'none'; base-uri 'none'; "
        "form-action 'none'; frame-ancestors 'none'"
    ),
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-resource-policy": "same-origin",
    "permissions-policy": "camera=(), microphone=(), geolocation=(), display-capture=(self)",
}


def host_allowed(host: str | None) -> bool:
    if not host:
        return False
    name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
    return name.lower() in _LOCAL


def origin_allowed(origin: str | None) -> bool:
    if origin is None:
        return True  # not a browser cross-origin request; the token is still required
    parts = urlsplit(origin)
    try:
        port = parts.port
    except ValueError:
        return False
    return (parts.scheme == "http" and parts.hostname in {"127.0.0.1", "localhost", "::1"}
            and port in {settings.port, settings.dev_origin_port})


def token_valid(value: str | None) -> bool:
    return value is not None and secrets.compare_digest(value.encode(), SESSION_TOKEN.encode())


class LocalGuard:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        path = scope["path"]
        reason = None
        if not host_allowed(headers.get("host")):
            reason = "host"
        elif not origin_allowed(headers.get("origin")) or headers.get("sec-fetch-site") == "cross-site":
            # A cross-site top-level navigation (a plain link to the app) is harmless and stays possible.
            if path.startswith(API) or headers.get("sec-fetch-mode") != "navigate":
                reason = "origin"
        elif (scope["type"] == "http" and path.startswith(API) and path not in _PUBLIC
              and not token_valid(headers.get(TOKEN_HEADER))):
            reason = "token"
        if reason:
            if scope["type"] == "websocket":
                await receive()
                await send({"type": "websocket.close", "code": 1008})
                return
            response = JSONResponse({"code": "forbidden", "message": f"Request refused ({reason})."}, 403)
            await response(scope, receive, send)
            return

        async def guarded_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                extra = dict(_HEADERS)
                if path.startswith("/api/"):
                    extra["cache-control"] = "no-store"
                message["headers"] = [*message["headers"], *((k.encode(), v.encode()) for k, v in extra.items())]
            await send(message)

        await self.app(scope, receive, guarded_send)


class BodyLimit:
    """Refuse oversized bodies while they arrive, whatever Content-Length says."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        video = scope["path"] == "/api/v1/videos/analyze"
        limit = settings.max_video_bytes if video else settings.max_image_bytes + 2_000_000
        too_large = JSONResponse({"code": "too_large", "message": f"The file exceeds the {limit // 2**20} MB limit."}, 413)
        declared = Headers(scope=scope).get("content-length", "0")
        if declared.isdigit() and int(declared) > limit:
            await too_large(scope, receive, send)
            return
        seen = 0

        async def limited() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    return {"type": "http.disconnect"}
            return message

        answered = False

        async def explained(message: Message) -> None:
            """The handler only sees a cut connection: give the client the real reason instead of its parsing error."""
            nonlocal answered
            if seen <= limit:
                await send(message)
            elif not answered:
                answered = True
                await too_large(scope, receive, send)

        await self.app(scope, limited, explained)
