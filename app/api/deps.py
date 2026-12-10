"""Внедрение зависимостей: из сессии БД собираются репозитории, из них — сервисы.

Маршруты получают готовый сервис через `Depends`, а тесты могут подменить
любое звено (`app.dependency_overrides[get_session] = ...`).
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ForbiddenError
from app.db.session import get_session
from app.models.user import User, UserRole
from app.repositories import (
    AttachmentRepository,
    CommentRepository,
    ProjectRepository,
    TagRepository,
    TaskRepository,
    UserRepository,
)
from app.services.access import AccessPolicy
from app.services.attachment_service import AttachmentService
from app.services.auth_service import AuthService
from app.services.comment_service import CommentService
from app.services.project_service import ProjectService
from app.services.storage import FileStorage
from app.services.task_service import TaskService
from app.services.user_service import UserService

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_file_storage() -> FileStorage:
    return FileStorage(settings.upload_dir, settings.max_upload_size)


StorageDep = Annotated[FileStorage, Depends(get_file_storage)]


# --- сервисы ---------------------------------------------------------------------


def get_auth_service(session: SessionDep) -> AuthService:
    return AuthService(UserRepository(session))


def get_user_service(session: SessionDep) -> UserService:
    return UserService(UserRepository(session))


def get_project_service(session: SessionDep, storage: StorageDep) -> ProjectService:
    projects = ProjectRepository(session)
    return ProjectService(projects, UserRepository(session), AccessPolicy(projects), storage)


def get_task_service(session: SessionDep, storage: StorageDep) -> TaskService:
    projects = ProjectRepository(session)
    return TaskService(
        TaskRepository(session), projects, TagRepository(session), AccessPolicy(projects), storage
    )


def get_comment_service(session: SessionDep) -> CommentService:
    return CommentService(
        CommentRepository(session),
        TaskRepository(session),
        AccessPolicy(ProjectRepository(session)),
    )


def get_attachment_service(session: SessionDep, storage: StorageDep) -> AttachmentService:
    return AttachmentService(
        AttachmentRepository(session),
        TaskRepository(session),
        AccessPolicy(ProjectRepository(session)),
        storage,
        settings.allowed_extensions,
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]
TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]
CommentServiceDep = Annotated[CommentService, Depends(get_comment_service)]
AttachmentServiceDep = Annotated[AttachmentService, Depends(get_attachment_service)]


# --- текущий пользователь -----------------------------------------------------------

# tokenUrl нужен Swagger UI для кнопки Authorize.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], auth: AuthServiceDep
) -> User:
    """Проверяет access-токен из заголовка `Authorization: Bearer ...`."""
    return await auth.authenticate(token)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole):
    """Зависимость, пропускающая только пользователей с указанными ролями."""

    async def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ForbiddenError("Not enough permissions")
        return user

    return checker
