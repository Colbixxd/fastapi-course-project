from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.task import TaskStatus


class TaskBase(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Написать отчёт"])
    description: str | None = Field(default=None, max_length=2000)
    status: TaskStatus = TaskStatus.TODO


class TaskCreate(TaskBase):
    """Данные для создания задачи."""


class TaskUpdate(TaskBase):
    """Данные для полного обновления задачи (PUT)."""


class TaskRead(TaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
