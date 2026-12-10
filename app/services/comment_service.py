from app.core.exceptions import NotFoundError
from app.models.comment import Comment
from app.models.user import User
from app.repositories.comment import CommentRepository
from app.repositories.task import TaskRepository
from app.schemas.comment import CommentCreate, CommentRead
from app.schemas.common import Page, PageParams
from app.services.access import AccessPolicy


class CommentService:
    def __init__(
        self, comments: CommentRepository, tasks: TaskRepository, access: AccessPolicy
    ) -> None:
        self.comments = comments
        self.tasks = tasks
        self.access = access

    async def _ensure_task_access(self, user: User, task_id: int) -> None:
        task = await self.tasks.get_full(task_id)
        if task is None:
            raise NotFoundError(f"Task {task_id} not found")
        await self.access.ensure_can_view_project(user, task.project)

    async def list_comments(
        self, user: User, task_id: int, params: PageParams
    ) -> Page[CommentRead]:
        await self._ensure_task_access(user, task_id)
        items, total = await self.comments.list_for_task(task_id, params)
        return Page.create(items, total, params)

    async def create_comment(self, user: User, task_id: int, data: CommentCreate) -> Comment:
        await self._ensure_task_access(user, task_id)
        comment = await self.comments.add(
            Comment(task_id=task_id, author_id=user.id, text=data.text)
        )
        await self.comments.commit()
        return await self.comments.get_with_author(comment.id)
