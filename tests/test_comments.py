from httpx import AsyncClient

from tests.conftest import AuthUser, add_member


async def test_create_and_list_comments(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, project: dict, task: dict
) -> None:
    await add_member(client, user, project["id"], other_user.id)
    url = f"/api/v1/tasks/{task['id']}/comments"

    response = await client.post(url, json={"text": "First"}, headers=user.headers)
    assert response.status_code == 201
    assert response.json()["author"]["id"] == user.id

    response = await client.post(url, json={"text": "Second"}, headers=other_user.headers)
    assert response.json()["author"]["id"] == other_user.id

    page = (await client.get(f"{url}?size=1&page=2", headers=user.headers)).json()
    assert page["total"] == 2
    assert [c["text"] for c in page["items"]] == ["Second"]


async def test_comment_author_cannot_be_spoofed(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, task: dict
) -> None:
    response = await client.post(
        f"/api/v1/tasks/{task['id']}/comments",
        json={"text": "Hi", "author_id": other_user.id},
        headers=user.headers,
    )
    assert response.json()["author"]["id"] == user.id


async def test_comment_by_non_member_is_403(
    client: AsyncClient, other_user: AuthUser, task: dict
) -> None:
    url = f"/api/v1/tasks/{task['id']}/comments"
    response = await client.post(url, json={"text": "x"}, headers=other_user.headers)
    assert response.status_code == 403
    assert (await client.get(url, headers=other_user.headers)).status_code == 403


async def test_comment_on_missing_task_is_404(client: AsyncClient, user: AuthUser) -> None:
    response = await client.post(
        "/api/v1/tasks/9999/comments", json={"text": "x"}, headers=user.headers
    )
    assert response.status_code == 404


async def test_empty_comment_is_422(client: AsyncClient, user: AuthUser, task: dict) -> None:
    response = await client.post(
        f"/api/v1/tasks/{task['id']}/comments", json={"text": ""}, headers=user.headers
    )
    assert response.status_code == 422


async def test_comments_without_token_is_401(client: AsyncClient, task: dict) -> None:
    response = await client.get(f"/api/v1/tasks/{task['id']}/comments")
    assert response.status_code == 401
