from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, TaskServiceDep
from app.models.task import Task
from app.schemas.common import Page, PageParams
from app.schemas.task import TaskFilter, TaskRead, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=Page[TaskRead])
async def list_tasks(
    user: CurrentUser,
    service: TaskServiceDep,
    page: Annotated[PageParams, Query()],
    filters: Annotated[TaskFilter, Query()],
) -> Page[TaskRead]:
    return await service.list_tasks(user, page, filters)


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(task_id: int, user: CurrentUser, service: TaskServiceDep) -> Task:
    return await service.get_task(user, task_id)


@router.put("/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: int, data: TaskUpdate, user: CurrentUser, service: TaskServiceDep
) -> Task:
    return await service.update_task(user, task_id, data)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: int, user: CurrentUser, service: TaskServiceDep) -> Response:
    await service.delete_task(user, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
