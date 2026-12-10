from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_session
from app.models.attachment import Attachment
from app.models.project import Project
from app.models.tag import Tag
from app.models.task import Task
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.task import TaskCreate, TaskFilter, TaskRead, TaskUpdate
from app.services.pagination import paginate
from app.services.permissions import (
    accessible_projects_clause,
    ensure_can_delete_task,
    ensure_can_view_project,
)
from app.services.storage import FileStorage, get_file_storage


class TaskService:
    def __init__(self, session: AsyncSession, storage: FileStorage) -> None:
        self.session = session
        self.storage = storage

    async def _load(self, task_id: int) -> Task:
        # selectinload: теги подгружаются одним дополнительным запросом (без N+1).
        task = await self.session.scalar(
            select(Task)
            .where(Task.id == task_id)
            .options(selectinload(Task.tags), selectinload(Task.project))
        )
        if task is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Task {task_id} not found")
        return task

    async def get_task(self, user: User, task_id: int) -> Task:
        task = await self._load(task_id)
        await ensure_can_view_project(self.session, user, task.project)
        return task

    async def list_tasks(
        self, user: User, params: PageParams, filters: TaskFilter
    ) -> Page[TaskRead]:
        stmt = select(Task)
        if not user.is_privileged:
            stmt = stmt.where(Task.project.has(accessible_projects_clause(user)))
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

        items, total = await paginate(self.session, stmt, params, selectinload(Task.tags))
        return Page.create(items, total, params)

    async def create_task(self, user: User, project_id: int, data: TaskCreate) -> Task:
        project = await self.session.get(Project, project_id)
        if project is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Project {project_id} not found")
        # Создавать задачи могут участники проекта (а также менеджер и администратор).
        await ensure_can_view_project(self.session, user, project)
        task = Task(
            **data.model_dump(exclude={"tags"}),
            project_id=project_id,
            creator_id=user.id,
            tags=await self._get_or_create_tags(data.tags),
        )
        self.session.add(task)
        await self.session.commit()
        return await self._load(task.id)

    async def update_task(self, user: User, task_id: int, data: TaskUpdate) -> Task:
        task = await self.get_task(user, task_id)
        for field, value in data.model_dump(exclude={"tags"}).items():
            setattr(task, field, value)
        task.tags = await self._get_or_create_tags(data.tags)
        await self.session.commit()
        self.session.expire(task)
        return await self._load(task_id)

    async def delete_task(self, user: User, task_id: int) -> None:
        task = await self.get_task(user, task_id)
        ensure_can_delete_task(user, task.project, task)
        files = list(
            await self.session.scalars(
                select(Attachment.file_path).where(Attachment.task_id == task_id)
            )
        )
        await self.session.delete(task)
        await self.session.commit()
        for stored_name in files:
            self.storage.delete(stored_name)

    async def _get_or_create_tags(self, names: list[str]) -> list[Tag]:
        if not names:
            return []
        existing = {
            tag.name: tag
            for tag in await self.session.scalars(select(Tag).where(Tag.name.in_(names)))
        }
        tags = []
        for name in names:
            tag = existing.get(name)
            if tag is None:
                tag = Tag(name=name)
                self.session.add(tag)
            tags.append(tag)
        return tags


def get_task_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
) -> TaskService:
    return TaskService(session, storage)
