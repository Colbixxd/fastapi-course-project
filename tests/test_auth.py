import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.core.security import create_access_token
from app.models import User
from tests.conftest import PASSWORD, AuthUser


async def test_register_returns_201_and_hides_password(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "New@Example.com", "full_name": "New User", "password": PASSWORD},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new@example.com"
    assert body["role"] == "user"
    assert "password" not in body and "hashed_password" not in body


async def test_password_is_stored_as_hash(client: AsyncClient, session_factory) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "hash@example.com", "full_name": "H", "password": PASSWORD},
    )
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "hash@example.com"))
    assert user.hashed_password != PASSWORD
    assert user.hashed_password.startswith("$argon2id$")


async def test_register_duplicate_email_is_409(client: AsyncClient, user: AuthUser) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": user.email.upper(), "full_name": "Dup", "password": PASSWORD},
    )
    assert response.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "full_name": "X", "password": PASSWORD},
        {"email": "short@example.com", "full_name": "X", "password": "123"},
        {"email": "noname@example.com", "full_name": "", "password": PASSWORD},
        {"email": "missing@example.com"},
    ],
)
async def test_register_invalid_data_is_422(client: AsyncClient, payload: dict) -> None:
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 422


async def test_login_returns_tokens(client: AsyncClient, user: AuthUser) -> None:
    response = await client.post(
        "/api/v1/auth/login", data={"username": user.email, "password": PASSWORD}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"] and body["refresh_token"]
    assert body["token_type"] == "bearer"


@pytest.mark.parametrize(
    ("email", "password"),
    [("user-that-does-not-exist@example.com", PASSWORD), (None, "wrong-password")],
)
async def test_login_with_wrong_credentials_is_401(
    client: AsyncClient, user: AuthUser, email: str | None, password: str
) -> None:
    response = await client.post(
        "/api/v1/auth/login", data={"username": email or user.email, "password": password}
    )
    assert response.status_code == 401


async def test_refresh_returns_new_pair(client: AsyncClient, user: AuthUser) -> None:
    tokens = (
        await client.post("/api/v1/auth/login", data={"username": user.email, "password": PASSWORD})
    ).json()
    response = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 200
    new_access = response.json()["access_token"]
    me = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 200


async def test_tokens_cannot_be_swapped(client: AsyncClient, user: AuthUser) -> None:
    tokens = (
        await client.post("/api/v1/auth/login", data={"username": user.email, "password": PASSWORD})
    ).json()
    # access-токен нельзя использовать как refresh, и наоборот
    refresh = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]}
    )
    assert refresh.status_code == 401
    me = await client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )
    assert me.status_code == 401


async def test_expired_token_is_401(
    client: AsyncClient, user: AuthUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "access_token_expire_minutes", -1)
    token = create_access_token(user.id)
    response = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_token_signed_with_other_key_is_401(client: AsyncClient, user: AuthUser) -> None:
    import jwt

    payload = {"sub": str(user.id), "type": "access", "exp": 9999999999}
    forged = jwt.encode(payload, "another-secret-key-that-is-not-ours-123456")
    response = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401
