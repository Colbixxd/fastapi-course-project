from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUser, require_roles
from app.models.user import User, UserRole
from app.schemas.common import Page, PageParams
from app.schemas.user import UserRead, UserRoleUpdate, UserUpdate
from app.services.user_service import UserService, get_user_service

router = APIRouter(prefix="/users", tags=["users"])

ServiceDep = Annotated[UserService, Depends(get_user_service)]
StaffDep = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))
AdminDep = Depends(require_roles(UserRole.ADMIN))


@router.get("/me", response_model=UserRead)
async def read_me(user: CurrentUser) -> User:
    return user


@router.put("/me", response_model=UserRead)
async def update_me(data: UserUpdate, user: CurrentUser, service: ServiceDep) -> User:
    return await service.update_me(user, data)


@router.get("", response_model=Page[UserRead], dependencies=[StaffDep])
async def list_users(service: ServiceDep, page: Annotated[PageParams, Query()]) -> Page[UserRead]:
    return await service.list_users(page)


@router.get("/{user_id}", response_model=UserRead, dependencies=[StaffDep])
async def get_user(user_id: int, service: ServiceDep) -> User:
    return await service.get_user(user_id)


@router.patch("/{user_id}/role", response_model=UserRead, dependencies=[AdminDep])
async def set_role(user_id: int, data: UserRoleUpdate, service: ServiceDep) -> User:
    return await service.set_role(user_id, data.role)
