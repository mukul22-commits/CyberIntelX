"""Request correlation IDs.

Every HTTP request receives a UUID that is echoed in the `X-Request-ID`
response header and made available via the `get_request_id()` contextvar so
logs, audit rows, and security events all share one correlation ID.
"""
import logging
import uuid
from contextvars import ContextVar

_request_id: ContextVar[str] = ContextVar("request_id", default="")

logger = logging.getLogger(__name__)


def get_request_id() -> str:
    return _request_id.get()


class RequestIDMiddleware:
    """Generate a request_id, stash it in context, and echo it as a header."""

    HEADER = "X-Request-ID"

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid.uuid4())
        token = _request_id.set(request_id)

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = message.get("headers", [])
                if all(k.lower() != self.HEADER.lower() for k, _ in headers):
                    headers = [
                        *headers,
                        (self.HEADER.encode("latin-1"), request_id.encode("latin-1")),
                    ]
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            _request_id.reset(token)