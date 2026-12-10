from sqlalchemy import select

from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.common import PageParams


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email.lower()))

    async def email_exists(self, email: str) -> bool:
        stmt = select(User.id).where(User.email == email.lower())
        return await self.session.scalar(stmt) is not None

    async def list_page(self, params: PageParams) -> tuple[list[User], int]:
        return await self.paginate(select(User).order_by(User.id), params)
