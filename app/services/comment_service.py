from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.db.session import get_session
from app.models.comment import Comment
from app.models.task import Task
from app.models.user import User
from app.schemas.comment import CommentCreate, CommentRead
from app.schemas.common import Page, PageParams
from app.services.pagination import paginate
from app.services.permissions import ensure_can_view_project


class CommentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _ensure_task_access(self, user: User, task_id: int) -> None:
        task = await self.session.scalar(
            select(Task).where(Task.id == task_id).options(selectinload(Task.project))
        )
        if task is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Task {task_id} not found")
        await ensure_can_view_project(self.session, user, task.project)

    async def list_comments(
        self, user: User, task_id: int, params: PageParams
    ) -> Page[CommentRead]:
        await self._ensure_task_access(user, task_id)
        stmt = select(Comment).where(Comment.task_id == task_id).order_by(Comment.id)
        # joinedload: автор подтягивается в том же запросе через JOIN.
        items, total = await paginate(self.session, stmt, params, joinedload(Comment.author))
        return Page.create(items, total, params)

    async def create_comment(self, user: User, task_id: int, data: CommentCreate) -> Comment:
        await self._ensure_task_access(user, task_id)
        comment = Comment(task_id=task_id, author_id=user.id, text=data.text)
        self.session.add(comment)
        await self.session.commit()
        return await self.session.scalar(
            select(Comment).where(Comment.id == comment.id).options(joinedload(Comment.author))
        )


def get_comment_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CommentService:
    return CommentService(session)
