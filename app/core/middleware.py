import logging
import time
import uuid

from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.error_handlers import error_response
from app.core.logging import request_id_var

logger = logging.getLogger("app.requests")


class RequestLoggingMiddleware:
    """Логирует каждый запрос (метод, путь, статус, время) и выставляет X-Request-ID."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope["headers"])
        incoming = headers.get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming[:64] if incoming.isprintable() and incoming else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                message.setdefault("headers", []).append((b"x-request-id", request_id.encode()))
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.info(
                "%s %s -> %s (%.1f ms)", scope["method"], scope["path"], status_code, elapsed_ms
            )
            request_id_var.reset(token)


class BodySizeLimitMiddleware:
    """Отклоняет запрос с телом больше лимита ещё до его разбора (multipart и т.п.).

    Без этого python-multipart сначала сохранил бы весь файл во временную папку,
    и только потом сервис проверил бы размер.
    """

    def __init__(self, app: ASGIApp, max_body_size: int) -> None:
        self.app = app
        self.max_body_size = max_body_size

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        content_length = dict(scope["headers"]).get(b"content-length")
        if content_length is not None:
            try:
                too_large = int(content_length) > self.max_body_size
            except ValueError:
                too_large = False
            if too_large:
                await self._reject(scope, receive, send)
                return

        # Тело без Content-Length (chunked) — считаем байты на лету.
        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body_size:
                    raise BodyTooLarge(self.max_body_size)
            return message

        try:
            await self.app(scope, limited_receive, send)
        except BodyTooLarge:
            await self._reject(scope, receive, send)

    async def _reject(self, scope: Scope, receive: Receive, send: Send) -> None:
        limit_mb = self.max_body_size // (1024 * 1024)
        response = error_response(
            413, "payload_too_large", f"Request body is larger than {limit_mb} MB"
        )
        await response(scope, receive, send)


class BodyTooLarge(HTTPException):
    """HTTPException, чтобы FastAPI не превратил её в 400 при разборе тела формы."""

    def __init__(self, limit: int) -> None:
        super().__init__(413, f"Request body is larger than {limit // (1024 * 1024)} MB")
