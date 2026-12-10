from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models.project import Project
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.project import ProjectCreate, ProjectFilter, ProjectRead, ProjectUpdate
from app.services.pagination import paginate


class ProjectService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_project(self, project_id: int) -> Project:
        project = await self.session.get(Project, project_id)
        if project is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Project {project_id} not found")
        return project

    async def list_projects(
        self, params: PageParams, filters: ProjectFilter
    ) -> Page[ProjectRead]:
        stmt = select(Project)
        if filters.owner_id is not None:
            stmt = stmt.where(Project.owner_id == filters.owner_id)
        if filters.q:
            stmt = stmt.where(Project.name.ilike(f"%{filters.q}%"))

        column = getattr(Project, filters.sort_by)
        stmt = stmt.order_by(column.desc() if filters.order == "desc" else column.asc(), Project.id)

        items, total = await paginate(self.session, stmt, params)
        return Page.create(items, total, params)

    async def create_project(self, data: ProjectCreate) -> Project:
        if await self.session.get(User, data.owner_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"User {data.owner_id} not found")
        project = Project(**data.model_dump())
        self.session.add(project)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def update_project(self, project_id: int, data: ProjectUpdate) -> Project:
        project = await self.get_project(project_id)
        for field, value in data.model_dump().items():
            setattr(project, field, value)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def delete_project(self, project_id: int) -> None:
        project = await self.get_project(project_id)
        await self.session.delete(project)
        await self.session.commit()


def get_project_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ProjectService:
    return ProjectService(session)
