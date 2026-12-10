"""Модульные тесты правил доступа: без БД и HTTP, репозиторий подменён заглушкой.

Это возможно благодаря внедрению зависимостей: AccessPolicy получает репозиторий
в конструкторе, а не создаёт его сам.
"""

import pytest

from app.core.exceptions import ForbiddenError
from app.models import Attachment, Project, Task, User, UserRole
from app.services.access import AccessPolicy


class FakeProjectRepository:
    def __init__(self, members: set[tuple[int, int]]) -> None:
        self.members = members

    async def is_member(self, project_id: int, user_id: int) -> bool:
        return (project_id, user_id) in self.members


OWNER, MEMBER, STRANGER, MANAGER, ADMIN = (
    User(id=1, role=UserRole.USER),
    User(id=2, role=UserRole.USER),
    User(id=3, role=UserRole.USER),
    User(id=4, role=UserRole.MANAGER),
    User(id=5, role=UserRole.ADMIN),
)
PROJECT = Project(id=10, owner_id=OWNER.id)


@pytest.fixture
def policy() -> AccessPolicy:
    return AccessPolicy(FakeProjectRepository({(PROJECT.id, MEMBER.id)}))  # type: ignore[arg-type]


@pytest.mark.parametrize("user", [OWNER, MEMBER, MANAGER, ADMIN])
async def test_can_view_project(policy: AccessPolicy, user: User) -> None:
    await policy.ensure_can_view_project(user, PROJECT)


async def test_stranger_cannot_view_project(policy: AccessPolicy) -> None:
    with pytest.raises(ForbiddenError):
        await policy.ensure_can_view_project(STRANGER, PROJECT)


@pytest.mark.parametrize(("user", "allowed"), [
    (OWNER, True), (ADMIN, True), (MEMBER, False), (MANAGER, False), (STRANGER, False),
])  # fmt: skip
def test_edit_project(policy: AccessPolicy, user: User, allowed: bool) -> None:
    if allowed:
        policy.ensure_can_edit_project(user, PROJECT)
    else:
        with pytest.raises(ForbiddenError):
            policy.ensure_can_edit_project(user, PROJECT)


@pytest.mark.parametrize(("user", "allowed"), [
    (MEMBER, True),   # автор задачи
    (OWNER, True),    # владелец проекта
    (MANAGER, True),
    (ADMIN, True),
    (STRANGER, False),
])  # fmt: skip
def test_delete_task(policy: AccessPolicy, user: User, allowed: bool) -> None:
    task = Task(id=100, project_id=PROJECT.id, creator_id=MEMBER.id)
    if allowed:
        policy.ensure_can_delete_task(user, PROJECT, task)
    else:
        with pytest.raises(ForbiddenError):
            policy.ensure_can_delete_task(user, PROJECT, task)


def test_member_cannot_delete_foreign_attachment(policy: AccessPolicy) -> None:
    attachment = Attachment(id=1, user_id=OWNER.id)
    with pytest.raises(ForbiddenError):
        policy.ensure_can_delete_attachment(MEMBER, PROJECT, attachment)
    policy.ensure_can_delete_attachment(OWNER, PROJECT, attachment)


def test_visibility_scope() -> None:
    assert AccessPolicy.visibility_scope(MEMBER) == MEMBER.id
    assert AccessPolicy.visibility_scope(MANAGER) is None
    assert AccessPolicy.visibility_scope(ADMIN) is None
