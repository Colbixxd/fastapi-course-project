from pydantic import BaseModel, ConfigDict, Field


class TaskBase(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Написать отчёт"])
    description: str | None = Field(default=None, max_length=2000)


class TaskCreate(TaskBase):
    """Данные для создания задачи."""


class TaskUpdate(TaskBase):
    """Данные для полного обновления задачи (PUT)."""


class TaskRead(TaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
