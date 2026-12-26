import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.error_handlers import register_error_handlers
from app.core.logging import setup_logging
from app.core.middleware import BodySizeLimitMiddleware, RequestLoggingMiddleware
from app.db.session import engine

logger = logging.getLogger("app")

# Запас на служебные части multipart-запроса (границы, заголовки, другие поля формы).
MULTIPART_OVERHEAD = 64 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Схема БД создаётся только миграциями: `alembic upgrade head`.
    logger.info("Starting %s (debug=%s)", settings.app_name, settings.app_debug)
    yield
    await engine.dispose()
    logger.info("Stopped")


def create_app() -> FastAPI:
    setup_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        description="Сервис управления проектами и задачами",
        version="0.10.0",
        debug=settings.app_debug,
        lifespan=lifespan,
    )

    # Порядок: последний добавленный middleware выполняется первым.
    app.add_middleware(
        BodySizeLimitMiddleware, max_body_size=settings.max_upload_size + MULTIPART_OVERHEAD
    )
    app.add_middleware(RequestLoggingMiddleware)
    register_error_handlers(app)

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", tags=["service"])
    async def health() -> dict[str, str]:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}

    return app


app = create_app()
