from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.repositories.user import UserRepository
from app.schemas.common import Page, PageParams
from app.schemas.user import UserRead, UserUpdate


class UserService:
    def __init__(self, users: UserRepository) -> None:
        self.users = users

    async def get_user(self, user_id: int) -> User:
        user = await self.users.get(user_id)
        if user is None:
            raise NotFoundError(f"User {user_id} not found")
        return user

    async def list_users(self, params: PageParams) -> Page[UserRead]:
        items, total = await self.users.list_page(params)
        return Page.create(items, total, params)

    async def update_me(self, user: User, data: UserUpdate) -> User:
        email = data.email.lower()
        if email != user.email:
            if await self.users.email_exists(email):
                raise ConflictError("Email already registered")
            user.email = email
        user.full_name = data.full_name
        if data.password:
            user.hashed_password = hash_password(data.password)
        await self.users.commit()
        await self.users.refresh(user)
        return user

    async def set_role(self, user_id: int, role: UserRole) -> User:
        user = await self.get_user(user_id)
        user.role = role
        await self.users.commit()
        await self.users.refresh(user)
        return user
