from httpx import AsyncClient

from tests.conftest import AuthUser, MakeUser, add_member


async def test_create_project(client: AsyncClient, user: AuthUser) -> None:
    response = await client.post(
        "/api/v1/projects",
        json={"name": "Diploma", "description": "Final work"},
        headers=user.headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Diploma"
    assert body["owner_id"] == user.id


async def test_create_project_without_token_is_401(client: AsyncClient) -> None:
    response = await client.post("/api/v1/projects", json={"name": "X"})
    assert response.status_code == 401


async def test_create_project_owner_cannot_be_spoofed(
    client: AsyncClient, user: AuthUser, other_user: AuthUser
) -> None:
    response = await client.post(
        "/api/v1/projects", json={"name": "X", "owner_id": other_user.id}, headers=user.headers
    )
    assert response.json()["owner_id"] == user.id


async def test_create_project_invalid_data_is_422(client: AsyncClient, user: AuthUser) -> None:
    response = await client.post("/api/v1/projects", json={"name": ""}, headers=user.headers)
    assert response.status_code == 422


async def test_list_projects_shows_only_accessible(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, admin: AuthUser
) -> None:
    for name in ("A", "B"):
        await client.post("/api/v1/projects", json={"name": name}, headers=user.headers)
    await client.post("/api/v1/projects", json={"name": "Foreign"}, headers=other_user.headers)

    own = (await client.get("/api/v1/projects", headers=user.headers)).json()
    assert own["total"] == 2
    assert {p["name"] for p in own["items"]} == {"A", "B"}

    everything = (await client.get("/api/v1/projects", headers=admin.headers)).json()
    assert everything["total"] == 3


async def test_list_projects_pagination_sort_and_search(
    client: AsyncClient, user: AuthUser
) -> None:
    for name in ("Gamma", "Alpha", "Beta", "Delta", "Alpine"):
        await client.post("/api/v1/projects", json={"name": name}, headers=user.headers)

    page = (
        await client.get(
            "/api/v1/projects?page=2&size=2&sort_by=name&order=asc", headers=user.headers
        )
    ).json()
    assert [p["name"] for p in page["items"]] == ["Beta", "Delta"]
    assert (page["total"], page["page"], page["size"], page["pages"]) == (5, 2, 2, 3)

    found = (await client.get("/api/v1/projects?q=alp", headers=user.headers)).json()
    assert {p["name"] for p in found["items"]} == {"Alpha", "Alpine"}


async def test_get_project(client: AsyncClient, user: AuthUser, project: dict) -> None:
    response = await client.get(f"/api/v1/projects/{project['id']}", headers=user.headers)
    assert response.status_code == 200
    assert response.json() == project


async def test_get_foreign_project_is_403(
    client: AsyncClient, other_user: AuthUser, project: dict
) -> None:
    response = await client.get(f"/api/v1/projects/{project['id']}", headers=other_user.headers)
    assert response.status_code == 403


async def test_get_missing_project_is_404(client: AsyncClient, user: AuthUser) -> None:
    response = await client.get("/api/v1/projects/9999", headers=user.headers)
    assert response.status_code == 404


async def test_update_project_by_owner_and_admin(
    client: AsyncClient, user: AuthUser, admin: AuthUser, project: dict
) -> None:
    url = f"/api/v1/projects/{project['id']}"
    response = await client.put(url, json={"name": "Renamed"}, headers=user.headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"

    response = await client.put(url, json={"name": "By admin"}, headers=admin.headers)
    assert response.status_code == 200


async def test_update_project_by_member_or_manager_is_403(
    client: AsyncClient, user: AuthUser, make_user: MakeUser, manager: AuthUser, project: dict
) -> None:
    member = await make_user()
    await add_member(client, user, project["id"], member.id)
    url = f"/api/v1/projects/{project['id']}"
    for actor in (member, manager):
        response = await client.put(url, json={"name": "Hack"}, headers=actor.headers)
        assert response.status_code == 403


async def test_delete_project(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, project: dict, task: dict
) -> None:
    url = f"/api/v1/projects/{project['id']}"
    assert (await client.delete(url, headers=other_user.headers)).status_code == 403
    assert (await client.delete(url, headers=user.headers)).status_code == 204
    assert (await client.get(url, headers=user.headers)).status_code == 404
    # задачи удаляются каскадно
    task_url = f"/api/v1/tasks/{task['id']}"
    assert (await client.get(task_url, headers=user.headers)).status_code == 404


async def test_members_management(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, make_user: MakeUser, project: dict
) -> None:
    members_url = f"/api/v1/projects/{project['id']}/members"
    await add_member(client, user, project["id"], other_user.id)

    members = (await client.get(members_url, headers=other_user.headers)).json()
    assert [m["id"] for m in members] == [other_user.id]
    assert (
        await client.get(f"/api/v1/projects/{project['id']}", headers=other_user.headers)
    ).status_code == 200

    stranger = await make_user()
    response = await client.post(
        members_url, json={"user_id": stranger.id}, headers=other_user.headers
    )
    assert response.status_code == 403

    response = await client.delete(f"{members_url}/{other_user.id}", headers=user.headers)
    assert response.status_code == 204
    assert (
        await client.get(f"/api/v1/projects/{project['id']}", headers=other_user.headers)
    ).status_code == 403


async def test_add_missing_member_is_404(
    client: AsyncClient, user: AuthUser, project: dict
) -> None:
    response = await client.post(
        f"/api/v1/projects/{project['id']}/members", json={"user_id": 9999}, headers=user.headers
    )
    assert response.status_code == 404
