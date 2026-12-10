from sqlalchemy import ColumnElement, exists, or_, select
from sqlalchemy.orm import selectinload

from app.models.attachment import Attachment
from app.models.project import Project, project_members
from app.models.task import Task
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.common import PageParams
from app.schemas.project import ProjectFilter


def accessible_projects_clause(user_id: int) -> ColumnElement[bool]:
    """Условие WHERE: проекты, где пользователь владелец или участник."""
    return or_(Project.owner_id == user_id, Project.members.any(User.id == user_id))


class ProjectRepository(BaseRepository[Project]):
    model = Project

    async def get_with_members(self, project_id: int) -> Project | None:
        return await self.session.scalar(
            select(Project).where(Project.id == project_id).options(selectinload(Project.members))
        )

    async def list_page(
        self, params: PageParams, filters: ProjectFilter, visible_to: int | None
    ) -> tuple[list[Project], int]:
        """`visible_to` — id пользователя, чьи проекты показывать; None — все проекты."""
        stmt = select(Project)
        if visible_to is not None:
            stmt = stmt.where(accessible_projects_clause(visible_to))
        if filters.owner_id is not None:
            stmt = stmt.where(Project.owner_id == filters.owner_id)
        if filters.q:
            stmt = stmt.where(Project.name.ilike(f"%{filters.q}%"))

        column = getattr(Project, filters.sort_by)
        stmt = stmt.order_by(column.desc() if filters.order == "desc" else column.asc(), Project.id)
        return await self.paginate(stmt, params)

    async def is_member(self, project_id: int, user_id: int) -> bool:
        stmt = select(
            exists().where(
                project_members.c.project_id == project_id,
                project_members.c.user_id == user_id,
            )
        )
        return bool(await self.session.scalar(stmt))

    async def attachment_files(self, project_id: int) -> list[str]:
        stmt = (
            select(Attachment.file_path)
            .join(Task, Attachment.task_id == Task.id)
            .where(Task.project_id == project_id)
        )
        return list(await self.session.scalars(stmt))
