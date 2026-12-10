from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.session import engine


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Схема БД создаётся только миграциями: `alembic upgrade head`.
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    description="Сервис управления проектами и задачами",
    version="0.3.0",
    debug=settings.app_debug,
    lifespan=lifespan,
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["service"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
