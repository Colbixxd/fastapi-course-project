from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.user import UserCreate, UserRead
from app.services.pagination import paginate


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user(self, user_id: int) -> User:
        user = await self.session.get(User, user_id)
        if user is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"User {user_id} not found")
        return user

    async def list_users(self, params: PageParams) -> Page[UserRead]:
        items, total = await paginate(self.session, select(User).order_by(User.id), params)
        return Page.create(items, total, params)

    async def create_user(self, data: UserCreate) -> User:
        exists = await self.session.scalar(select(User.id).where(User.email == data.email))
        if exists:
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
        user = User(**data.model_dump())
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user


def get_user_service(session: Annotated[AsyncSession, Depends(get_session)]) -> UserService:
    return UserService(session)
