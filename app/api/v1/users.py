from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.user import UserCreate, UserRead
from app.services.user_service import UserService, get_user_service

router = APIRouter(prefix="/users", tags=["users"])

ServiceDep = Annotated[UserService, Depends(get_user_service)]


# Временный эндпоинт до ЛР №5: потом пользователи создаются через /auth/register.
@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(data: UserCreate, service: ServiceDep) -> User:
    return await service.create_user(data)


@router.get("", response_model=Page[UserRead])
async def list_users(service: ServiceDep, page: Annotated[PageParams, Query()]) -> Page[UserRead]:
    return await service.list_users(page)


@router.get("/{user_id}", response_model=UserRead)
async def get_user(user_id: int, service: ServiceDep) -> User:
    return await service.get_user(user_id)
