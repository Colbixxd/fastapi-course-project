from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.models.task import Task
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate
from app.services.task_service import TaskService, get_task_service

router = APIRouter(prefix="/tasks", tags=["tasks"])

ServiceDep = Annotated[TaskService, Depends(get_task_service)]


def _not_found(task_id: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Task {task_id} not found")


@router.get("", response_model=list[TaskRead])
async def list_tasks(service: ServiceDep) -> list[Task]:
    return await service.list_tasks()


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(task_id: int, service: ServiceDep) -> Task:
    task = await service.get_task(task_id)
    if task is None:
        raise _not_found(task_id)
    return task


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(data: TaskCreate, service: ServiceDep) -> Task:
    return await service.create_task(data)


@router.put("/{task_id}", response_model=TaskRead)
async def update_task(task_id: int, data: TaskUpdate, service: ServiceDep) -> Task:
    task = await service.update_task(task_id, data)
    if task is None:
        raise _not_found(task_id)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: int, service: ServiceDep) -> Response:
    if not await service.delete_task(task_id):
        raise _not_found(task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
