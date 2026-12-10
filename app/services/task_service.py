from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models.task import Task
from app.schemas.task import TaskCreate, TaskUpdate


class TaskService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_tasks(self) -> list[Task]:
        result = await self.session.scalars(select(Task).order_by(Task.id))
        return list(result)

    async def get_task(self, task_id: int) -> Task | None:
        return await self.session.get(Task, task_id)

    async def create_task(self, data: TaskCreate) -> Task:
        task = Task(**data.model_dump())
        self.session.add(task)
        await self.session.commit()
        await self.session.refresh(task)
        return task

    async def update_task(self, task_id: int, data: TaskUpdate) -> Task | None:
        task = await self.get_task(task_id)
        if task is None:
            return None
        for field, value in data.model_dump().items():
            setattr(task, field, value)
        await self.session.commit()
        await self.session.refresh(task)
        return task

    async def delete_task(self, task_id: int) -> bool:
        task = await self.get_task(task_id)
        if task is None:
            return False
        await self.session.delete(task)
        await self.session.commit()
        return True


def get_task_service(session: Annotated[AsyncSession, Depends(get_session)]) -> TaskService:
    return TaskService(session)
