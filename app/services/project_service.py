from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_session
from app.models.attachment import Attachment
from app.models.project import Project
from app.models.task import Task
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.project import ProjectCreate, ProjectFilter, ProjectRead, ProjectUpdate
from app.services.pagination import paginate
from app.services.permissions import (
    accessible_projects_clause,
    ensure_can_edit_project,
    ensure_can_view_project,
)
from app.services.storage import FileStorage, get_file_storage


class ProjectService:
    def __init__(self, session: AsyncSession, storage: FileStorage) -> None:
        self.session = session
        self.storage = storage

    async def _get(self, project_id: int) -> Project:
        project = await self.session.get(Project, project_id)
        if project is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Project {project_id} not found")
        return project

    async def get_project(self, user: User, project_id: int) -> Project:
        project = await self._get(project_id)
        await ensure_can_view_project(self.session, user, project)
        return project

    async def list_projects(
        self, user: User, params: PageParams, filters: ProjectFilter
    ) -> Page[ProjectRead]:
        stmt = select(Project)
        if not user.is_privileged:
            stmt = stmt.where(accessible_projects_clause(user))
        if filters.owner_id is not None:
            stmt = stmt.where(Project.owner_id == filters.owner_id)
        if filters.q:
            stmt = stmt.where(Project.name.ilike(f"%{filters.q}%"))

        column = getattr(Project, filters.sort_by)
        stmt = stmt.order_by(column.desc() if filters.order == "desc" else column.asc(), Project.id)

        items, total = await paginate(self.session, stmt, params)
        return Page.create(items, total, params)

    async def create_project(self, user: User, data: ProjectCreate) -> Project:
        project = Project(**data.model_dump(), owner_id=user.id)
        self.session.add(project)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def update_project(self, user: User, project_id: int, data: ProjectUpdate) -> Project:
        project = await self._get(project_id)
        ensure_can_edit_project(user, project)
        for field, value in data.model_dump().items():
            setattr(project, field, value)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def delete_project(self, user: User, project_id: int) -> None:
        project = await self._get(project_id)
        ensure_can_edit_project(user, project)
        files = list(
            await self.session.scalars(
                select(Attachment.file_path)
                .join(Task, Attachment.task_id == Task.id)
                .where(Task.project_id == project_id)
            )
        )
        await self.session.delete(project)
        await self.session.commit()
        for stored_name in files:
            self.storage.delete(stored_name)

    # --- участники ---------------------------------------------------------

    async def _get_with_members(self, project_id: int) -> Project:
        project = await self.session.scalar(
            select(Project)
            .where(Project.id == project_id)
            .options(selectinload(Project.members))
        )
        if project is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Project {project_id} not found")
        return project

    async def list_members(self, user: User, project_id: int) -> list[User]:
        project = await self._get_with_members(project_id)
        await ensure_can_view_project(self.session, user, project)
        return project.members

    async def add_member(self, user: User, project_id: int, member_id: int) -> list[User]:
        project = await self._get_with_members(project_id)
        ensure_can_edit_project(user, project)
        member = await self.session.get(User, member_id)
        if member is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"User {member_id} not found")
        if member.id != project.owner_id and member not in project.members:
            project.members.append(member)
            await self.session.commit()
        return project.members

    async def remove_member(self, user: User, project_id: int, member_id: int) -> None:
        project = await self._get_with_members(project_id)
        ensure_can_edit_project(user, project)
        member = next((m for m in project.members if m.id == member_id), None)
        if member is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "User is not a project member")
        project.members.remove(member)
        await self.session.commit()


def get_project_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
) -> ProjectService:
    return ProjectService(session, storage)
