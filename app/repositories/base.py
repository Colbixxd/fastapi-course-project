from typing import Any, Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.schemas.common import PageParams

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Общие операции доступа к данным. Наследники задают `model` и свои запросы."""

    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, obj_id: int) -> ModelT | None:
        return await self.session.get(self.model, obj_id)

    async def add(self, obj: ModelT) -> ModelT:
        self.session.add(obj)
        await self.session.flush()
        return obj

    async def delete(self, obj: ModelT) -> None:
        await self.session.delete(obj)
        await self.session.flush()

    async def commit(self) -> None:
        await self.session.commit()

    async def refresh(self, obj: ModelT) -> None:
        await self.session.refresh(obj)

    async def paginate(
        self, stmt: Select[Any], params: PageParams, *options: Any
    ) -> tuple[list[ModelT], int]:
        """Страница результатов и общее количество строк.

        `options` — опции жадной загрузки; применяются только к выборке страницы.
        """
        count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
        total = await self.session.scalar(count_stmt) or 0
        page_stmt = stmt.options(*options).limit(params.size).offset(params.offset)
        items = (await self.session.scalars(page_stmt)).unique().all()
        return list(items), total
