from dataclasses import asdict, dataclass

from app.core.exceptions import NotFoundError
from app.models.attachment import Attachment
from app.models.task import Task
from app.models.user import User
from app.repositories.attachment import AttachmentRepository
from app.repositories.task import TaskRepository
from app.schemas.attachment import AttachmentRead
from app.schemas.common import Page, PageParams
from app.services.access import AccessPolicy
from app.services.storage import (
    AsyncReadable,
    FileStorage,
    sanitize_filename,
    validate_extension,
)


@dataclass(frozen=True)
class UploadEvent:
    """Данные для фоновой задачи уведомления о загрузке."""

    attachment_id: int
    filename: str
    size: int
    task_id: int
    project_owner_email: str
    uploaded_by: str

    def as_kwargs(self) -> dict:
        return asdict(self)


class AttachmentService:
    def __init__(
        self,
        attachments: AttachmentRepository,
        tasks: TaskRepository,
        access: AccessPolicy,
        storage: FileStorage,
        allowed_extensions: set[str],
    ) -> None:
        self.attachments = attachments
        self.tasks = tasks
        self.access = access
        self.storage = storage
        self.allowed_extensions = allowed_extensions

    async def _get_task(self, user: User, task_id: int) -> Task:
        task = await self.tasks.get_full(task_id)
        if task is None:
            raise NotFoundError(f"Task {task_id} not found")
        await self.access.ensure_can_view_project(user, task.project)
        return task

    async def _get_attachment(self, user: User, attachment_id: int) -> Attachment:
        attachment = await self.attachments.get_with_project(attachment_id)
        if attachment is None:
            raise NotFoundError(f"Attachment {attachment_id} not found")
        await self.access.ensure_can_view_project(user, attachment.task.project)
        return attachment

    async def upload(
        self, user: User, task_id: int, filename: str | None, content: AsyncReadable
    ) -> tuple[Attachment, UploadEvent]:
        task = await self._get_task(user, task_id)
        clean_name = sanitize_filename(filename)
        ext = validate_extension(clean_name, self.allowed_extensions)

        stored_name, size = await self.storage.save(content, ext)
        try:
            attachment = await self.attachments.add(
                Attachment(
                    filename=clean_name,
                    file_path=stored_name,
                    content_type=self.storage.guess_content_type(clean_name),
                    size=size,
                    task_id=task.id,
                    user_id=user.id,
                )
            )
            await self.attachments.commit()
        except Exception:
            self.storage.delete(stored_name)  # не оставляем «осиротевший» файл
            raise
        await self.attachments.refresh(attachment)

        event = UploadEvent(
            attachment_id=attachment.id,
            filename=attachment.filename,
            size=attachment.size,
            task_id=task.id,
            project_owner_email=task.project.owner.email,
            uploaded_by=user.email,
        )
        return attachment, event

    async def list_attachments(
        self, user: User, task_id: int, params: PageParams
    ) -> Page[AttachmentRead]:
        await self._get_task(user, task_id)
        items, total = await self.attachments.list_for_task(task_id, params)
        return Page.create(items, total, params)

    async def get_for_download(self, user: User, attachment_id: int) -> tuple[Attachment, str]:
        attachment = await self._get_attachment(user, attachment_id)
        path = self.storage.path(attachment.file_path)
        if not path.is_file():
            raise NotFoundError("File is missing on the server")
        return attachment, str(path)

    async def delete(self, user: User, attachment_id: int) -> None:
        attachment = await self._get_attachment(user, attachment_id)
        self.access.ensure_can_delete_attachment(user, attachment.task.project, attachment)
        stored_name = attachment.file_path
        await self.attachments.delete(attachment)
        await self.attachments.commit()
        self.storage.delete(stored_name)
