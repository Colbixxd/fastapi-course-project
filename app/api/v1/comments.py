from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models.comment import Comment
from app.schemas.comment import CommentCreate, CommentRead
from app.schemas.common import Page, PageParams
from app.services.comment_service import CommentService, get_comment_service

router = APIRouter(prefix="/tasks/{task_id}/comments", tags=["comments"])

ServiceDep = Annotated[CommentService, Depends(get_comment_service)]


@router.post("", response_model=CommentRead, status_code=status.HTTP_201_CREATED)
async def create_comment(task_id: int, data: CommentCreate, service: ServiceDep) -> Comment:
    return await service.create_comment(task_id, data)


@router.get("", response_model=Page[CommentRead])
async def list_comments(
    task_id: int, service: ServiceDep, page: Annotated[PageParams, Query()]
) -> Page[CommentRead]:
    return await service.list_comments(task_id, page)
