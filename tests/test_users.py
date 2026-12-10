from httpx import AsyncClient
from sqlalchemy import update

from app.models import User
from tests.conftest import AuthUser, login


async def test_get_me(client: AsyncClient, user: AuthUser) -> None:
    response = await client.get("/api/v1/users/me", headers=user.headers)
    assert response.status_code == 200
    assert response.json()["id"] == user.id
    assert response.json()["email"] == user.email


async def test_me_without_token_is_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_me_with_invalid_token_is_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me", headers={"Authorization": "Bearer garbage"})
    assert response.status_code == 401


async def test_inactive_user_is_401(client: AsyncClient, user: AuthUser, session_factory) -> None:
    async with session_factory() as session:
        await session.execute(update(User).where(User.id == user.id).values(is_active=False))
        await session.commit()
    response = await client.get("/api/v1/users/me", headers=user.headers)
    assert response.status_code == 401


async def test_update_me_changes_profile_and_password(client: AsyncClient, user: AuthUser) -> None:
    response = await client.put(
        "/api/v1/users/me",
        json={"email": user.email, "full_name": "Renamed", "password": "new-password-1"},
        headers=user.headers,
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Renamed"

    old = await client.post(
        "/api/v1/auth/login", data={"username": user.email, "password": "password123"}
    )
    assert old.status_code == 401
    assert await login(client, user.email, "new-password-1")


async def test_update_me_with_taken_email_is_409(
    client: AsyncClient, user: AuthUser, other_user: AuthUser
) -> None:
    response = await client.put(
        "/api/v1/users/me",
        json={"email": other_user.email, "full_name": "X"},
        headers=user.headers,
    )
    assert response.status_code == 409


async def test_update_me_invalid_data_is_422(client: AsyncClient, user: AuthUser) -> None:
    response = await client.put(
        "/api/v1/users/me", json={"email": "bad", "full_name": "X"}, headers=user.headers
    )
    assert response.status_code == 422


async def test_list_users_requires_staff_role(
    client: AsyncClient, user: AuthUser, manager: AuthUser
) -> None:
    assert (await client.get("/api/v1/users", headers=user.headers)).status_code == 403
    response = await client.get("/api/v1/users", headers=manager.headers)
    assert response.status_code == 200
    assert response.json()["total"] == 2


async def test_only_admin_can_change_role(
    client: AsyncClient, user: AuthUser, manager: AuthUser, admin: AuthUser
) -> None:
    url = f"/api/v1/users/{user.id}/role"
    assert (
        await client.patch(url, json={"role": "admin"}, headers=manager.headers)
    ).status_code == 403
    response = await client.patch(url, json={"role": "manager"}, headers=admin.headers)
    assert response.status_code == 200
    assert response.json()["role"] == "manager"


async def test_change_role_of_missing_user_is_404(client: AsyncClient, admin: AuthUser) -> None:
    response = await client.patch(
        "/api/v1/users/9999/role", json={"role": "manager"}, headers=admin.headers
    )
    assert response.status_code == 404


async def test_change_role_to_unknown_value_is_422(
    client: AsyncClient, user: AuthUser, admin: AuthUser
) -> None:
    response = await client.patch(
        f"/api/v1/users/{user.id}/role", json={"role": "superuser"}, headers=admin.headers
    )
    assert response.status_code == 422
