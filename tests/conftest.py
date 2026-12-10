import os

# Настройки для тестов задаются до импорта приложения.
os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["APP_SECRET_KEY"] = "test-secret-key-0123456789-abcdefghijklmnop"
os.environ["APP_DEBUG"] = "false"

import itertools  # noqa: E402
from collections.abc import AsyncIterator, Awaitable, Callable  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import event, update  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api.deps import get_file_storage  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User, UserRole  # noqa: E402
from app.services.storage import FileStorage  # noqa: E402

TEST_MAX_UPLOAD = 1024 * 1024  # 1 МБ — чтобы тест на превышение размера был быстрым
PASSWORD = "password123"
_counter = itertools.count(1)


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    """Отдельная БД в памяти на каждый тест: чистое окружение, не зависящее от основной БД."""
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)

    @event.listens_for(engine.sync_engine, "connect")
    def _fk_on(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(settings, "events_log_file", str(tmp_path / "events.log"))
    return tmp_path / "uploads"


@pytest.fixture
async def client(
    session_factory: async_sessionmaker[AsyncSession], upload_dir: Path
) -> AsyncIterator[AsyncClient]:
    async def override_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    # Переопределяем зависимости FastAPI: тестовая БД и тестовая папка для файлов.
    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_file_storage] = lambda: FileStorage(upload_dir, TEST_MAX_UPLOAD)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


# --- пользователи ----------------------------------------------------------------


@dataclass
class AuthUser:
    id: int
    email: str
    headers: dict[str, str]


MakeUser = Callable[..., Awaitable[AuthUser]]


async def login(client: AsyncClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login", data={"username": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def make_user(
    client: AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> MakeUser:
    async def _make(role: UserRole = UserRole.USER, email: str | None = None) -> AuthUser:
        email = email or f"user{next(_counter)}@example.com"
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Test User", "password": PASSWORD},
        )
        assert response.status_code == 201, response.text
        user_id = response.json()["id"]
        if role != UserRole.USER:
            async with session_factory() as session:
                await session.execute(update(User).where(User.id == user_id).values(role=role))
                await session.commit()
        return AuthUser(id=user_id, email=email, headers=await login(client, email))

    return _make


@pytest.fixture
async def user(make_user: MakeUser) -> AuthUser:
    return await make_user()


@pytest.fixture
async def other_user(make_user: MakeUser) -> AuthUser:
    return await make_user()


@pytest.fixture
async def admin(make_user: MakeUser) -> AuthUser:
    return await make_user(UserRole.ADMIN)


@pytest.fixture
async def manager(make_user: MakeUser) -> AuthUser:
    return await make_user(UserRole.MANAGER)


# --- данные ----------------------------------------------------------------------


@pytest.fixture
async def project(client: AsyncClient, user: AuthUser) -> dict:
    response = await client.post(
        "/api/v1/projects", json={"name": "Test project"}, headers=user.headers
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
async def task(client: AsyncClient, user: AuthUser, project: dict) -> dict:
    response = await client.post(
        f"/api/v1/projects/{project['id']}/tasks",
        json={"title": "Test task", "tags": ["backend"]},
        headers=user.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


async def add_member(client: AsyncClient, owner: AuthUser, project_id: int, member_id: int) -> None:
    response = await client.post(
        f"/api/v1/projects/{project_id}/members",
        json={"user_id": member_id},
        headers=owner.headers,
    )
    assert response.status_code == 200, response.text
