from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import SortOrder


class ProjectBase(BaseModel):
    name: str = Field(min_length=1, max_length=200, examples=["Курсовой проект"])
    description: str | None = Field(default=None, max_length=2000)


class ProjectCreate(ProjectBase):
    """Владельцем становится текущий пользователь."""


class ProjectUpdate(ProjectBase):
    pass


class ProjectRead(ProjectBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    created_at: datetime
    updated_at: datetime


class ProjectFilter(BaseModel):
    owner_id: int | None = None
    q: str | None = Field(None, max_length=100, description="Поиск по названию")
    sort_by: Literal["id", "name", "created_at", "updated_at"] = "created_at"
    order: SortOrder = "desc"


class MemberAdd(BaseModel):
    user_id: int
