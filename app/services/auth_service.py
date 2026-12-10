from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.auth import TokenPair
from app.schemas.user import UserCreate


class AuthService:
    def __init__(self, users: UserRepository) -> None:
        self.users = users

    async def register(self, data: UserCreate) -> User:
        if await self.users.email_exists(data.email):
            raise ConflictError("Email already registered")
        user = await self.users.add(
            User(
                email=data.email.lower(),
                full_name=data.full_name,
                hashed_password=hash_password(data.password),
            )
        )
        await self.users.commit()
        await self.users.refresh(user)
        return user

    async def login(self, email: str, password: str) -> TokenPair:
        user = await self.users.get_by_email(email)
        # Одинаковое сообщение для «нет пользователя» и «неверный пароль» —
        # чтобы нельзя было перебором узнать, какие email зарегистрированы.
        if user is None or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Incorrect email or password")
        if not user.is_active:
            raise UnauthorizedError("User is inactive")
        return self._issue_tokens(user)

    async def refresh(self, refresh_token: str) -> TokenPair:
        user_id = decode_token(refresh_token, "refresh")
        user = await self.users.get(user_id) if user_id is not None else None
        if user is None or not user.is_active:
            raise UnauthorizedError("Invalid refresh token")
        return self._issue_tokens(user)

    async def authenticate(self, access_token: str) -> User:
        """Пользователь по access-токену (используется зависимостью get_current_user)."""
        user_id = decode_token(access_token, "access")
        user = await self.users.get(user_id) if user_id is not None else None
        if user is None or not user.is_active:
            raise UnauthorizedError()
        return user

    @staticmethod
    def _issue_tokens(user: User) -> TokenPair:
        return TokenPair(
            access_token=create_access_token(user.id),
            refresh_token=create_refresh_token(user.id),
        )
