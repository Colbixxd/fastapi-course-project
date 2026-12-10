from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import CurrentUser
from app.models.project import Project
from app.models.task import Task
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.project import (
    MemberAdd,
    ProjectCreate,
    ProjectFilter,
    ProjectRead,
    ProjectUpdate,
)
from app.schemas.task import TaskCreate, TaskRead
from app.schemas.user import UserShort
from app.services.project_service import ProjectService, get_project_service
from app.services.task_service import TaskService, get_task_service

router = APIRouter(prefix="/projects", tags=["projects"])

ServiceDep = Annotated[ProjectService, Depends(get_project_service)]


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(data: ProjectCreate, user: CurrentUser, service: ServiceDep) -> Project:
    return await service.create_project(user, data)


@router.get("", response_model=Page[ProjectRead])
async def list_projects(
    user: CurrentUser,
    service: ServiceDep,
    page: Annotated[PageParams, Query()],
    filters: Annotated[ProjectFilter, Query()],
) -> Page[ProjectRead]:
    return await service.list_projects(user, page, filters)


@router.get("/{project_id}", response_model=ProjectRead)
async def get_project(project_id: int, user: CurrentUser, service: ServiceDep) -> Project:
    return await service.get_project(user, project_id)


@router.put("/{project_id}", response_model=ProjectRead)
async def update_project(
    project_id: int, data: ProjectUpdate, user: CurrentUser, service: ServiceDep
) -> Project:
    return await service.update_project(user, project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: int, user: CurrentUser, service: ServiceDep) -> Response:
    await service.delete_project(user, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- участники проекта -----------------------------------------------------


@router.get("/{project_id}/members", response_model=list[UserShort])
async def list_members(project_id: int, user: CurrentUser, service: ServiceDep) -> list[User]:
    return await service.list_members(user, project_id)


@router.post("/{project_id}/members", response_model=list[UserShort])
async def add_member(
    project_id: int, data: MemberAdd, user: CurrentUser, service: ServiceDep
) -> list[User]:
    return await service.add_member(user, project_id, data.user_id)


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    project_id: int, user_id: int, user: CurrentUser, service: ServiceDep
) -> Response:
    await service.remove_member(user, project_id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- задачи проекта ----------------------------------------------------------


@router.post(
    "/{project_id}/tasks",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    tags=["tasks"],
)
async def create_task(
    project_id: int,
    data: TaskCreate,
    user: CurrentUser,
    tasks: Annotated[TaskService, Depends(get_task_service)],
) -> Task:
    return await tasks.create_task(user, project_id, data)
