from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUser, UserServiceDep, require_roles
from app.models.user import User, UserRole
from app.schemas.common import Page, PageParams
from app.schemas.user import UserRead, UserRoleUpdate, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])

StaffOnly = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))
AdminOnly = Depends(require_roles(UserRole.ADMIN))


@router.get("/me", response_model=UserRead)
async def read_me(user: CurrentUser) -> User:
    return user


@router.put("/me", response_model=UserRead)
async def update_me(data: UserUpdate, user: CurrentUser, service: UserServiceDep) -> User:
    return await service.update_me(user, data)


@router.get("", response_model=Page[UserRead], dependencies=[StaffOnly])
async def list_users(
    service: UserServiceDep, page: Annotated[PageParams, Query()]
) -> Page[UserRead]:
    return await service.list_users(page)


@router.get("/{user_id}", response_model=UserRead, dependencies=[StaffOnly])
async def get_user(user_id: int, service: UserServiceDep) -> User:
    return await service.get_user(user_id)


@router.patch("/{user_id}/role", response_model=UserRead, dependencies=[AdminOnly])
async def set_role(user_id: int, data: UserRoleUpdate, service: UserServiceDep) -> User:
    return await service.set_role(user_id, data.role)
