from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.task import TaskStatus
from app.schemas.common import SortOrder


class TagRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class TaskBase(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Написать отчёт"])
    description: str | None = Field(default=None, max_length=2000)
    status: TaskStatus = TaskStatus.TODO


class TaskWrite(TaskBase):
    tags: list[str] = Field(default_factory=list, max_length=20, examples=[["backend"]])

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        result: list[str] = []
        for raw in tags:
            name = raw.strip().lower()
            if not name or len(name) > 50:
                raise ValueError("tag must be 1-50 characters long")
            if name not in result:
                result.append(name)
        return result


class TaskCreate(TaskWrite):
    """Данные для создания задачи внутри проекта."""


class TaskUpdate(TaskWrite):
    """Данные для полного обновления задачи (PUT)."""


class TaskRead(TaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    creator_id: int | None
    tags: list[TagRead]
    created_at: datetime
    updated_at: datetime


class TaskFilter(BaseModel):
    status: TaskStatus | None = None
    project_id: int | None = None
    tag: str | None = Field(None, max_length=50)
    q: str | None = Field(None, max_length=100, description="Поиск по названию")
    sort_by: Literal["id", "title", "status", "created_at", "updated_at"] = "created_at"
    order: SortOrder = "desc"
