from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.models.project import Project
from app.models.task import Task
from app.schemas.common import Page, PageParams
from app.schemas.project import ProjectCreate, ProjectFilter, ProjectRead, ProjectUpdate
from app.schemas.task import TaskCreate, TaskRead
from app.services.project_service import ProjectService, get_project_service
from app.services.task_service import TaskService, get_task_service

router = APIRouter(prefix="/projects", tags=["projects"])

ServiceDep = Annotated[ProjectService, Depends(get_project_service)]


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(data: ProjectCreate, service: ServiceDep) -> Project:
    return await service.create_project(data)


@router.get("", response_model=Page[ProjectRead])
async def list_projects(
    service: ServiceDep,
    page: Annotated[PageParams, Query()],
    filters: Annotated[ProjectFilter, Query()],
) -> Page[ProjectRead]:
    return await service.list_projects(page, filters)


@router.get("/{project_id}", response_model=ProjectRead)
async def get_project(project_id: int, service: ServiceDep) -> Project:
    return await service.get_project(project_id)


@router.put("/{project_id}", response_model=ProjectRead)
async def update_project(project_id: int, data: ProjectUpdate, service: ServiceDep) -> Project:
    return await service.update_project(project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: int, service: ServiceDep) -> Response:
    await service.delete_project(project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{project_id}/tasks",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    tags=["tasks"],
)
async def create_task(
    project_id: int,
    data: TaskCreate,
    tasks: Annotated[TaskService, Depends(get_task_service)],
) -> Task:
    return await tasks.create_task(project_id, data)
