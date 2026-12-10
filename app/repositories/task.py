from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.attachment import Attachment
from app.models.project import Project
from app.models.tag import Tag
from app.models.task import Task
from app.repositories.base import BaseRepository
from app.repositories.project import accessible_projects_clause
from app.schemas.common import PageParams
from app.schemas.task import TaskFilter


class TaskRepository(BaseRepository[Task]):
    model = Task

    async def get_full(self, task_id: int, *, populate_existing: bool = False) -> Task | None:
        """Задача с тегами и проектом (владелец проекта тоже подгружается).

        selectinload: связанные данные загружаются отдельными запросами по IN (...),
        без N+1. `populate_existing` перечитывает объект, если он уже есть в сессии.
        """
        stmt = (
            select(Task)
            .where(Task.id == task_id)
            .options(
                selectinload(Task.tags),
                selectinload(Task.project).selectinload(Project.owner),
            )
        )
        if populate_existing:
            stmt = stmt.execution_options(populate_existing=True)
        return await self.session.scalar(stmt)

    async def list_page(
        self, params: PageParams, filters: TaskFilter, visible_to: int | None
    ) -> tuple[list[Task], int]:
        stmt = select(Task)
        if visible_to is not None:
            stmt = stmt.where(Task.project.has(accessible_projects_clause(visible_to)))
        if filters.status is not None:
            stmt = stmt.where(Task.status == filters.status)
        if filters.project_id is not None:
            stmt = stmt.where(Task.project_id == filters.project_id)
        if filters.tag:
            stmt = stmt.where(Task.tags.any(Tag.name == filters.tag.strip().lower()))
        if filters.q:
            stmt = stmt.where(Task.title.ilike(f"%{filters.q}%"))

        column = getattr(Task, filters.sort_by)
        stmt = stmt.order_by(column.desc() if filters.order == "desc" else column.asc(), Task.id)
        return await self.paginate(stmt, params, selectinload(Task.tags))

    async def attachment_files(self, task_id: int) -> list[str]:
        stmt = select(Attachment.file_path).where(Attachment.task_id == task_id)
        return list(await self.session.scalars(stmt))
