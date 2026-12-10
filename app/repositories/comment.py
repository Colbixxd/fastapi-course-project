from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.models.comment import Comment
from app.repositories.base import BaseRepository
from app.schemas.common import PageParams


class CommentRepository(BaseRepository[Comment]):
    model = Comment

    async def get_with_author(self, comment_id: int) -> Comment | None:
        # joinedload: автор подтягивается в том же запросе через JOIN.
        return await self.session.scalar(
            select(Comment).where(Comment.id == comment_id).options(joinedload(Comment.author))
        )

    async def list_for_task(self, task_id: int, params: PageParams) -> tuple[list[Comment], int]:
        stmt = select(Comment).where(Comment.task_id == task_id).order_by(Comment.id)
        return await self.paginate(stmt, params, joinedload(Comment.author))
