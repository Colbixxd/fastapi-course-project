from app.core.exceptions import NotFoundError
from app.models.task import Task
from app.models.user import User
from app.repositories.project import ProjectRepository
from app.repositories.tag import TagRepository
from app.repositories.task import TaskRepository
from app.schemas.common import Page, PageParams
from app.schemas.task import TaskCreate, TaskFilter, TaskRead, TaskUpdate
from app.services.access import AccessPolicy
from app.services.storage import FileStorage


class TaskService:
    def __init__(
        self,
        tasks: TaskRepository,
        projects: ProjectRepository,
        tags: TagRepository,
        access: AccessPolicy,
        storage: FileStorage,
    ) -> None:
        self.tasks = tasks
        self.projects = projects
        self.tags = tags
        self.access = access
        self.storage = storage

    async def _load(self, task_id: int, *, fresh: bool = False) -> Task:
        task = await self.tasks.get_full(task_id, populate_existing=fresh)
        if task is None:
            raise NotFoundError(f"Task {task_id} not found")
        return task

    async def get_task(self, user: User, task_id: int) -> Task:
        task = await self._load(task_id)
        await self.access.ensure_can_view_project(user, task.project)
        return task

    async def list_tasks(
        self, user: User, params: PageParams, filters: TaskFilter
    ) -> Page[TaskRead]:
        items, total = await self.tasks.list_page(
            params, filters, visible_to=self.access.visibility_scope(user)
        )
        return Page.create(items, total, params)

    async def create_task(self, user: User, project_id: int, data: TaskCreate) -> Task:
        project = await self.projects.get(project_id)
        if project is None:
            raise NotFoundError(f"Project {project_id} not found")
        # Создавать задачи могут участники проекта (а также менеджер и администратор).
        await self.access.ensure_can_view_project(user, project)
        task = await self.tasks.add(
            Task(
                **data.model_dump(exclude={"tags"}),
                project_id=project_id,
                creator_id=user.id,
                tags=await self.tags.get_or_create_many(data.tags),
            )
        )
        await self.tasks.commit()
        return await self._load(task.id, fresh=True)

    async def update_task(self, user: User, task_id: int, data: TaskUpdate) -> Task:
        task = await self.get_task(user, task_id)
        for field, value in data.model_dump(exclude={"tags"}).items():
            setattr(task, field, value)
        task.tags = await self.tags.get_or_create_many(data.tags)
        await self.tasks.commit()
        return await self._load(task_id, fresh=True)

    async def delete_task(self, user: User, task_id: int) -> None:
        task = await self.get_task(user, task_id)
        self.access.ensure_can_delete_task(user, task.project, task)
        files = await self.tasks.attachment_files(task_id)
        await self.tasks.delete(task)
        await self.tasks.commit()
        for stored_name in files:
            self.storage.delete(stored_name)
