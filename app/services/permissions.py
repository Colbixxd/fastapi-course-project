"""Правила доступа к проектам и задачам.

| Действие                      | Кто может                                              |
|-------------------------------|--------------------------------------------------------|
| просмотр проекта и его задач  | владелец, участник, менеджер, администратор            |
| изменение / удаление проекта  | владелец, администратор                                |
| управление участниками        | владелец, администратор                                |
| создание / изменение задачи   | владелец, участник, менеджер, администратор            |
| удаление задачи               | автор задачи, владелец проекта, менеджер, администратор |
"""

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Project, project_members
from app.models.task import Task
from app.models.user import User, UserRole


def forbidden() -> HTTPException:
    return HTTPException(
        status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action"
    )


def accessible_projects_clause(user: User) -> ColumnElement[bool]:
    """Условие WHERE: проекты, где пользователь владелец или участник."""
    return or_(Project.owner_id == user.id, Project.members.any(User.id == user.id))


async def is_project_participant(session: AsyncSession, user: User, project: Project) -> bool:
    if project.owner_id == user.id:
        return True
    stmt = select(
        exists().where(
            project_members.c.project_id == project.id,
            project_members.c.user_id == user.id,
        )
    )
    return bool(await session.scalar(stmt))


async def ensure_can_view_project(session: AsyncSession, user: User, project: Project) -> None:
    if user.is_privileged or await is_project_participant(session, user, project):
        return
    raise forbidden()


def ensure_can_edit_project(user: User, project: Project) -> None:
    if user.role == UserRole.ADMIN or project.owner_id == user.id:
        return
    raise forbidden()


def ensure_can_delete_task(user: User, project: Project, task: Task) -> None:
    if user.is_privileged or user.id in (task.creator_id, project.owner_id):
        return
    raise forbidden()
