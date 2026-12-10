from typing import Annotated

from fastapi import BackgroundTasks, Depends, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_session
from app.models.attachment import Attachment
from app.models.project import Project
from app.models.task import Task
from app.models.user import User
from app.schemas.attachment import AttachmentRead
from app.schemas.common import Page, PageParams
from app.services.notifications import notify_attachment_uploaded
from app.services.pagination import paginate
from app.services.permissions import ensure_can_view_project, forbidden
from app.services.storage import (
    FileStorage,
    get_file_storage,
    sanitize_filename,
    validate_extension,
)


class AttachmentService:
    def __init__(self, session: AsyncSession, storage: FileStorage) -> None:
        self.session = session
        self.storage = storage

    async def _get_task(self, user: User, task_id: int) -> Task:
        task = await self.session.scalar(
            select(Task)
            .where(Task.id == task_id)
            .options(selectinload(Task.project).selectinload(Project.owner))
        )
        if task is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Task {task_id} not found")
        await ensure_can_view_project(self.session, user, task.project)
        return task

    async def _get_attachment(self, user: User, attachment_id: int) -> Attachment:
        attachment = await self.session.scalar(
            select(Attachment)
            .where(Attachment.id == attachment_id)
            .options(selectinload(Attachment.task).selectinload(Task.project))
        )
        if attachment is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Attachment {attachment_id} not found")
        await ensure_can_view_project(self.session, user, attachment.task.project)
        return attachment

    async def upload(
        self,
        user: User,
        task_id: int,
        upload: UploadFile,
        background_tasks: BackgroundTasks,
    ) -> Attachment:
        task = await self._get_task(user, task_id)
        filename = sanitize_filename(upload.filename)
        ext = validate_extension(filename)

        stored_name, size = await self.storage.save(upload, ext)
        attachment = Attachment(
            filename=filename,
            file_path=stored_name,
            content_type=self.storage.guess_content_type(filename),
            size=size,
            task_id=task.id,
            user_id=user.id,
        )
        self.session.add(attachment)
        try:
            await self.session.commit()
        except Exception:
            self.storage.delete(stored_name)  # не оставляем «осиротевший» файл
            raise
        await self.session.refresh(attachment)

        background_tasks.add_task(
            notify_attachment_uploaded,
            attachment_id=attachment.id,
            filename=attachment.filename,
            size=attachment.size,
            task_id=task.id,
            project_owner_email=task.project.owner.email,
            uploaded_by=user.email,
        )
        return attachment

    async def list_attachments(
        self, user: User, task_id: int, params: PageParams
    ) -> Page[AttachmentRead]:
        await self._get_task(user, task_id)
        stmt = select(Attachment).where(Attachment.task_id == task_id).order_by(Attachment.id)
        items, total = await paginate(self.session, stmt, params)
        return Page.create(items, total, params)

    async def get_for_download(self, user: User, attachment_id: int) -> tuple[Attachment, str]:
        attachment = await self._get_attachment(user, attachment_id)
        path = self.storage.path(attachment.file_path)
        if not path.is_file():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "File is missing on the server")
        return attachment, str(path)

    async def delete(self, user: User, attachment_id: int) -> None:
        attachment = await self._get_attachment(user, attachment_id)
        project = attachment.task.project
        if not (user.is_privileged or user.id in (attachment.user_id, project.owner_id)):
            raise forbidden()
        stored_name = attachment.file_path
        await self.session.delete(attachment)
        await self.session.commit()
        self.storage.delete(stored_name)


def get_attachment_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
) -> AttachmentService:
    return AttachmentService(session, storage)
