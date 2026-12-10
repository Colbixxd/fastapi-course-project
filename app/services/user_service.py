from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.session import get_session
from app.models.user import User, UserRole
from app.schemas.common import Page, PageParams
from app.schemas.user import UserRead, UserUpdate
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

    async def update_me(self, user: User, data: UserUpdate) -> User:
        email = data.email.lower()
        if email != user.email:
            taken = await self.session.scalar(select(User.id).where(User.email == email))
            if taken:
                raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
            user.email = email
        user.full_name = data.full_name
        if data.password:
            user.hashed_password = hash_password(data.password)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def set_role(self, user_id: int, role: UserRole) -> User:
        user = await self.get_user(user_id)
        user.role = role
        await self.session.commit()
        await self.session.refresh(user)
        return user


def get_user_service(session: Annotated[AsyncSession, Depends(get_session)]) -> UserService:
    return UserService(session)
