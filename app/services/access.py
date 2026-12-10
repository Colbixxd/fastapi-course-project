"""Правила доступа к проектам, задачам и вложениям.

| Действие                      | Кто может                                               |
|-------------------------------|---------------------------------------------------------|
| просмотр проекта и его задач  | владелец, участник, менеджер, администратор             |
| изменение / удаление проекта  | владелец, администратор                                 |
| управление участниками        | владелец, администратор                                 |
| создание / изменение задачи   | владелец, участник, менеджер, администратор             |
| удаление задачи               | автор задачи, владелец проекта, менеджер, администратор |
| удаление вложения             | автор вложения, владелец проекта, менеджер, администратор |
"""

from app.core.exceptions import ForbiddenError
from app.models.attachment import Attachment
from app.models.project import Project
from app.models.task import Task
from app.models.user import User, UserRole
from app.repositories.project import ProjectRepository


class AccessPolicy:
    def __init__(self, projects: ProjectRepository) -> None:
        self.projects = projects

    async def is_participant(self, user: User, project: Project) -> bool:
        return project.owner_id == user.id or await self.projects.is_member(project.id, user.id)

    async def ensure_can_view_project(self, user: User, project: Project) -> None:
        if user.is_privileged or await self.is_participant(user, project):
            return
        raise ForbiddenError()

    @staticmethod
    def ensure_can_edit_project(user: User, project: Project) -> None:
        if user.role == UserRole.ADMIN or project.owner_id == user.id:
            return
        raise ForbiddenError()

    @staticmethod
    def ensure_can_delete_task(user: User, project: Project, task: Task) -> None:
        if user.is_privileged or user.id in (task.creator_id, project.owner_id):
            return
        raise ForbiddenError()

    @staticmethod
    def ensure_can_delete_attachment(user: User, project: Project, attachment: Attachment) -> None:
        if user.is_privileged or user.id in (attachment.user_id, project.owner_id):
            return
        raise ForbiddenError()

    @staticmethod
    def visibility_scope(user: User) -> int | None:
        """id пользователя для фильтрации списков; None — видно всё (manager, admin)."""
        return None if user.is_privileged else user.id
