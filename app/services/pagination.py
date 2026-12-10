from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.common import PageParams


async def paginate(
    session: AsyncSession,
    stmt: Select[Any],
    params: PageParams,
    *options: Any,
) -> tuple[list[Any], int]:
    """Возвращает одну страницу результатов и общее количество строк.

    `options` — опции жадной загрузки (selectinload/joinedload); они применяются
    только к выборке страницы, а не к подсчёту.
    """
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = await session.scalar(count_stmt) or 0
    page_stmt = stmt.options(*options).limit(params.size).offset(params.offset)
    items = (await session.scalars(page_stmt)).unique().all()
    return list(items), total
