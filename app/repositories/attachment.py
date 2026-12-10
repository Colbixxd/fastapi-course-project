from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.attachment import Attachment
from app.models.task import Task
from app.repositories.base import BaseRepository
from app.schemas.common import PageParams


class AttachmentRepository(BaseRepository[Attachment]):
    model = Attachment

    async def get_with_project(self, attachment_id: int) -> Attachment | None:
        return await self.session.scalar(
            select(Attachment)
            .where(Attachment.id == attachment_id)
            .options(selectinload(Attachment.task).selectinload(Task.project))
        )

    async def list_for_task(
        self, task_id: int, params: PageParams
    ) -> tuple[list[Attachment], int]:
        stmt = select(Attachment).where(Attachment.task_id == task_id).order_by(Attachment.id)
        return await self.paginate(stmt, params)
