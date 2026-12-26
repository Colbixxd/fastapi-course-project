from collections.abc import AsyncIterator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

# pool_pre_ping: после перезапуска БД «мёртвые» соединения заменяются новыми, а не дают ошибку 500.
engine = create_async_engine(settings.database_url, echo=settings.app_debug, pool_pre_ping=True)

if engine.dialect.name == "sqlite":
    # В SQLite проверка внешних ключей (и ON DELETE CASCADE) по умолчанию выключена.
    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Зависимость FastAPI: одна сессия БД на запрос."""
    async with SessionLocal() as session:
        yield session
