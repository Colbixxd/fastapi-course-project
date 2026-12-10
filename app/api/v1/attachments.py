from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser
from app.models.attachment import Attachment
from app.schemas.attachment import AttachmentRead
from app.schemas.common import Page, PageParams
from app.services.attachment_service import AttachmentService, get_attachment_service

router = APIRouter(tags=["attachments"])

ServiceDep = Annotated[AttachmentService, Depends(get_attachment_service)]


@router.post(
    "/tasks/{task_id}/attachments",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    task_id: int,
    file: Annotated[UploadFile, File(description="Файл до MAX_UPLOAD_SIZE_MB")],
    user: CurrentUser,
    service: ServiceDep,
    background_tasks: BackgroundTasks,
) -> Attachment:
    return await service.upload(user, task_id, file, background_tasks)


@router.get("/tasks/{task_id}/attachments", response_model=Page[AttachmentRead])
async def list_attachments(
    task_id: int, user: CurrentUser, service: ServiceDep, page: Annotated[PageParams, Query()]
) -> Page[AttachmentRead]:
    return await service.list_attachments(user, task_id, page)


@router.get(
    "/attachments/{attachment_id}",
    response_class=FileResponse,
    responses={200: {"description": "Содержимое файла"}},
)
async def download_attachment(
    attachment_id: int, user: CurrentUser, service: ServiceDep
) -> FileResponse:
    attachment, path = await service.get_for_download(user, attachment_id)
    return FileResponse(
        path,
        media_type=attachment.content_type,
        filename=attachment.filename,  # Content-Disposition: attachment
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.delete("/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_attachment(attachment_id: int, user: CurrentUser, service: ServiceDep) -> Response:
    await service.delete(user, attachment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
