from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CommentServiceDep, CurrentUser
from app.models.comment import Comment
from app.schemas.comment import CommentCreate, CommentRead
from app.schemas.common import Page, PageParams

router = APIRouter(prefix="/tasks/{task_id}/comments", tags=["comments"])


@router.post("", response_model=CommentRead, status_code=status.HTTP_201_CREATED)
async def create_comment(
    task_id: int, data: CommentCreate, user: CurrentUser, service: CommentServiceDep
) -> Comment:
    return await service.create_comment(user, task_id, data)


@router.get("", response_model=Page[CommentRead])
async def list_comments(
    task_id: int,
    user: CurrentUser,
    service: CommentServiceDep,
    page: Annotated[PageParams, Query()],
) -> Page[CommentRead]:
    return await service.list_comments(user, task_id, page)
