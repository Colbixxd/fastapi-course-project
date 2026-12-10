from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.session import get_session
from app.models.comment import Comment
from app.models.task import Task
from app.models.user import User
from app.schemas.comment import CommentCreate, CommentRead
from app.schemas.common import Page, PageParams
from app.services.pagination import paginate


class CommentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _ensure_task(self, task_id: int) -> None:
        if await self.session.get(Task, task_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Task {task_id} not found")

    async def list_comments(self, task_id: int, params: PageParams) -> Page[CommentRead]:
        await self._ensure_task(task_id)
        stmt = select(Comment).where(Comment.task_id == task_id).order_by(Comment.id)
        # joinedload: автор подтягивается в том же запросе через JOIN.
        items, total = await paginate(self.session, stmt, params, joinedload(Comment.author))
        return Page.create(items, total, params)

    async def create_comment(self, task_id: int, data: CommentCreate) -> Comment:
        await self._ensure_task(task_id)
        if await self.session.get(User, data.author_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"User {data.author_id} not found")
        comment = Comment(task_id=task_id, **data.model_dump())
        self.session.add(comment)
        await self.session.commit()
        return await self.session.scalar(
            select(Comment).where(Comment.id == comment.id).options(joinedload(Comment.author))
        )


def get_comment_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CommentService:
    return CommentService(session)
