from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserShort


class CommentCreate(BaseModel):
    """Автором становится текущий пользователь."""

    text: str = Field(min_length=1, max_length=5000)


class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    task_id: int
    author: UserShort
    created_at: datetime
