import pytest
from httpx import AsyncClient

from tests.conftest import AuthUser, MakeUser, add_member


async def create_task(client: AsyncClient, actor: AuthUser, project_id: int, **data):
    payload = {"title": "Task", **data}
    return await client.post(
        f"/api/v1/projects/{project_id}/tasks", json=payload, headers=actor.headers
    )


async def test_create_task(client: AsyncClient, user: AuthUser, project: dict) -> None:
    response = await create_task(
        client,
        user,
        project["id"],
        title="Write report",
        status="in_progress",
        tags=[" Backend ", "backend", "API"],
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Write report"
    assert body["status"] == "in_progress"
    assert body["project_id"] == project["id"]
    assert body["creator_id"] == user.id
    assert [t["name"] for t in body["tags"]] == ["backend", "api"]  # нормализованы и без дублей


async def test_create_task_default_status(client: AsyncClient, user: AuthUser, project: dict):
    response = await create_task(client, user, project["id"])
    assert response.json()["status"] == "todo"


@pytest.mark.parametrize(
    "payload",
    [{"title": ""}, {"title": "x" * 201}, {"title": "T", "status": "unknown"}, {}],
)
async def test_create_task_invalid_data_is_422(
    client: AsyncClient, user: AuthUser, project: dict, payload: dict
) -> None:
    response = await client.post(
        f"/api/v1/projects/{project['id']}/tasks", json=payload, headers=user.headers
    )
    assert response.status_code == 422


async def test_create_task_in_missing_project_is_404(client: AsyncClient, user: AuthUser) -> None:
    response = await create_task(client, user, 9999)
    assert response.status_code == 404


async def test_create_task_by_non_member_is_403(
    client: AsyncClient, other_user: AuthUser, project: dict
) -> None:
    response = await create_task(client, other_user, project["id"])
    assert response.status_code == 403


async def test_create_task_by_member(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, project: dict
) -> None:
    await add_member(client, user, project["id"], other_user.id)
    response = await create_task(client, other_user, project["id"])
    assert response.status_code == 201


async def test_create_task_without_token_is_401(client: AsyncClient, project: dict) -> None:
    response = await client.post(f"/api/v1/projects/{project['id']}/tasks", json={"title": "T"})
    assert response.status_code == 401


async def test_get_task(client: AsyncClient, user: AuthUser, task: dict) -> None:
    response = await client.get(f"/api/v1/tasks/{task['id']}", headers=user.headers)
    assert response.status_code == 200
    assert response.json() == task


async def test_get_missing_task_is_404(client: AsyncClient, user: AuthUser) -> None:
    response = await client.get("/api/v1/tasks/9999", headers=user.headers)
    assert response.status_code == 404


async def test_get_foreign_task_is_403(
    client: AsyncClient, other_user: AuthUser, task: dict
) -> None:
    response = await client.get(f"/api/v1/tasks/{task['id']}", headers=other_user.headers)
    assert response.status_code == 403


async def test_manager_can_read_any_task(
    client: AsyncClient, manager: AuthUser, task: dict
) -> None:
    response = await client.get(f"/api/v1/tasks/{task['id']}", headers=manager.headers)
    assert response.status_code == 200


async def test_update_task(client: AsyncClient, user: AuthUser, task: dict) -> None:
    response = await client.put(
        f"/api/v1/tasks/{task['id']}",
        json={"title": "Updated", "description": "New", "status": "done", "tags": ["qa"]},
        headers=user.headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert (body["title"], body["description"], body["status"]) == ("Updated", "New", "done")
    assert [t["name"] for t in body["tags"]] == ["qa"]


async def test_update_task_invalid_is_422(client: AsyncClient, user: AuthUser, task: dict) -> None:
    response = await client.put(
        f"/api/v1/tasks/{task['id']}", json={"title": "T", "status": "bad"}, headers=user.headers
    )
    assert response.status_code == 422


async def test_update_missing_task_is_404(client: AsyncClient, user: AuthUser) -> None:
    response = await client.put("/api/v1/tasks/9999", json={"title": "T"}, headers=user.headers)
    assert response.status_code == 404


async def test_update_foreign_task_is_403(
    client: AsyncClient, other_user: AuthUser, task: dict
) -> None:
    response = await client.put(
        f"/api/v1/tasks/{task['id']}", json={"title": "Hack"}, headers=other_user.headers
    )
    assert response.status_code == 403


async def test_delete_task(client: AsyncClient, user: AuthUser, task: dict) -> None:
    url = f"/api/v1/tasks/{task['id']}"
    assert (await client.delete(url, headers=user.headers)).status_code == 204
    assert (await client.get(url, headers=user.headers)).status_code == 404
    assert (await client.delete(url, headers=user.headers)).status_code == 404


async def test_delete_task_rules(
    client: AsyncClient, user: AuthUser, make_user: MakeUser, manager: AuthUser, project: dict
) -> None:
    member = await make_user()
    await add_member(client, user, project["id"], member.id)
    owners_task = (await create_task(client, user, project["id"])).json()
    members_task = (await create_task(client, member, project["id"])).json()

    # участник не может удалить чужую задачу, но может удалить свою
    async def delete(task: dict, actor: AuthUser) -> int:
        response = await client.delete(f"/api/v1/tasks/{task['id']}", headers=actor.headers)
        return response.status_code

    assert await delete(owners_task, member) == 403
    assert await delete(members_task, member) == 204
    # менеджер может удалить любую задачу
    assert await delete(owners_task, manager) == 204


async def test_owner_deletes_members_task(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, project: dict
) -> None:
    await add_member(client, user, project["id"], other_user.id)
    members_task = (await create_task(client, other_user, project["id"])).json()
    response = await client.delete(f"/api/v1/tasks/{members_task['id']}", headers=user.headers)
    assert response.status_code == 204


# --- список: пагинация, фильтрация, сортировка ----------------------------------


@pytest.fixture
async def many_tasks(client: AsyncClient, user: AuthUser, project: dict) -> None:
    for i in range(12):
        await create_task(
            client,
            user,
            project["id"],
            title=f"Task {i:02d}",
            status="in_progress" if i % 2 else "todo",
            tags=["backend"] if i % 3 == 0 else ["frontend"],
        )


@pytest.mark.usefixtures("many_tasks")
async def test_list_tasks_pagination(client: AsyncClient, user: AuthUser) -> None:
    first = (await client.get("/api/v1/tasks?page=1&size=5", headers=user.headers)).json()
    assert (first["total"], first["pages"], len(first["items"])) == (12, 3, 5)
    last = (await client.get("/api/v1/tasks?page=3&size=5", headers=user.headers)).json()
    assert len(last["items"]) == 2
    beyond = (await client.get("/api/v1/tasks?page=10&size=5", headers=user.headers)).json()
    assert beyond["items"] == []


@pytest.mark.usefixtures("many_tasks")
async def test_list_tasks_filters(client: AsyncClient, user: AuthUser, project: dict) -> None:
    async def total(query: str) -> int:
        response = await client.get(f"/api/v1/tasks?{query}", headers=user.headers)
        assert response.status_code == 200
        return response.json()["total"]

    assert await total("status=in_progress") == 6
    assert await total("tag=backend") == 4
    assert await total("tag=BACKEND") == 4
    assert await total(f"project_id={project['id']}") == 12
    assert await total("project_id=9999") == 0
    assert await total("q=task 1") == 2  # Task 10, Task 11
    assert await total("status=todo&tag=backend") == 2  # 0, 6


@pytest.mark.usefixtures("many_tasks")
async def test_list_tasks_sorting(client: AsyncClient, user: AuthUser) -> None:
    asc = (
        await client.get("/api/v1/tasks?sort_by=title&order=asc&size=3", headers=user.headers)
    ).json()
    assert [t["title"] for t in asc["items"]] == ["Task 00", "Task 01", "Task 02"]
    desc = (
        await client.get("/api/v1/tasks?sort_by=title&order=desc&size=3", headers=user.headers)
    ).json()
    assert [t["title"] for t in desc["items"]] == ["Task 11", "Task 10", "Task 09"]


@pytest.mark.parametrize(
    "query", ["page=0", "size=0", "size=101", "sort_by=password", "order=up", "status=bad"]
)
async def test_list_tasks_invalid_params_is_422(
    client: AsyncClient, user: AuthUser, query: str
) -> None:
    response = await client.get(f"/api/v1/tasks?{query}", headers=user.headers)
    assert response.status_code == 422


@pytest.mark.usefixtures("many_tasks")
async def test_list_tasks_hides_foreign(client: AsyncClient, other_user: AuthUser) -> None:
    response = await client.get("/api/v1/tasks", headers=other_user.headers)
    assert response.json()["total"] == 0
