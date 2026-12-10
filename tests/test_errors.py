"""Единый формат ошибок: {"error": {"code", "message", "details"}}."""

import pytest
from fastapi import FastAPI, File, UploadFile
from httpx import ASGITransport, AsyncClient

from app.core.error_handlers import register_error_handlers
from app.core.middleware import BodySizeLimitMiddleware
from tests.conftest import AuthUser


def assert_error(body: dict, code: str) -> dict:
    assert set(body) == {"error"}
    error = body["error"]
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]
    return error


async def test_not_found_format(client: AsyncClient, user: AuthUser) -> None:
    response = await client.get("/api/v1/tasks/9999", headers=user.headers)
    assert response.status_code == 404
    error = assert_error(response.json(), "not_found")
    assert error["message"] == "Task 9999 not found"
    assert error["details"] == {}


async def test_unknown_route_and_method(client: AsyncClient) -> None:
    response = await client.get("/api/v1/nothing-here")
    assert response.status_code == 404
    assert_error(response.json(), "not_found")

    response = await client.patch("/api/v1/auth/login")
    assert response.status_code == 405
    assert_error(response.json(), "method_not_allowed")


async def test_validation_error_lists_fields(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register", json={"email": "bad", "full_name": "", "password": "1"}
    )
    assert response.status_code == 422
    error = assert_error(response.json(), "validation_error")
    assert error["message"] == "Invalid input data"
    fields = {item["field"] for item in error["details"]}
    assert fields == {"email", "full_name", "password"}
    assert all(item["message"] for item in error["details"])


async def test_query_validation_error(client: AsyncClient, user: AuthUser) -> None:
    response = await client.get("/api/v1/tasks?size=1000", headers=user.headers)
    error = assert_error(response.json(), "validation_error")
    assert error["details"][0]["field"] == "size"


async def test_unauthorized_format_keeps_header(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert_error(response.json(), "unauthorized")

    response = await client.get("/api/v1/users/me", headers={"Authorization": "Bearer bad"})
    assert response.headers["www-authenticate"] == "Bearer"
    assert_error(response.json(), "unauthorized")


async def test_forbidden_format(client: AsyncClient, other_user: AuthUser, project: dict) -> None:
    response = await client.get(f"/api/v1/projects/{project['id']}", headers=other_user.headers)
    assert response.status_code == 403
    error = assert_error(response.json(), "forbidden")
    assert error["message"] == "You do not have permission to perform this action"


async def test_conflict_format(client: AsyncClient, user: AuthUser) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": user.email, "full_name": "X", "password": "password123"},
    )
    assert response.status_code == 409
    assert_error(response.json(), "conflict")


async def test_unsupported_media_type_format(
    client: AsyncClient, user: AuthUser, task: dict
) -> None:
    response = await client.post(
        f"/api/v1/tasks/{task['id']}/attachments",
        files={"file": ("x.exe", b"MZ")},
        headers=user.headers,
    )
    assert response.status_code == 415
    assert_error(response.json(), "unsupported_media_type")


async def test_request_id_header(client: AsyncClient) -> None:
    response = await client.get("/api/v1/nothing", headers={"X-Request-ID": "abc-123"})
    assert response.headers["x-request-id"] == "abc-123"
    response = await client.get("/api/v1/nothing")
    assert len(response.headers["x-request-id"]) == 32


# --- отдельное мини-приложение для 413 и 500 ----------------------------------------


@pytest.fixture
async def mini_client():
    mini = FastAPI()
    mini.add_middleware(BodySizeLimitMiddleware, max_body_size=400)
    register_error_handlers(mini)

    @mini.post("/upload")
    async def upload(file: UploadFile = File(...)) -> dict:  # noqa: B008
        return {"size": len(await file.read())}

    @mini.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal details")

    transport = ASGITransport(app=mini, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_body_size_limit_by_content_length(mini_client: AsyncClient) -> None:
    response = await mini_client.post("/upload", files={"file": ("a.txt", b"x" * 1000)})
    assert response.status_code == 413
    assert_error(response.json(), "payload_too_large")


async def test_body_size_limit_for_chunked_body(mini_client: AsyncClient) -> None:
    async def chunks():
        # Тело без Content-Length: начало корректного multipart, затем данные файла.
        yield (
            b'--b\r\nContent-Disposition: form-data; name="file"; filename="a.txt"\r\n'
            b"Content-Type: text/plain\r\n\r\n"
        )
        for _ in range(20):
            yield b"x" * 50

    response = await mini_client.post(
        "/upload", content=chunks(), headers={"Content-Type": "multipart/form-data; boundary=b"}
    )
    assert response.status_code == 413
    assert_error(response.json(), "payload_too_large")


async def test_small_body_passes_limit(mini_client: AsyncClient) -> None:
    response = await mini_client.post("/upload", files={"file": ("a.txt", b"x")})
    assert response.status_code == 200


async def test_unhandled_error_hides_details(mini_client: AsyncClient) -> None:
    response = await mini_client.get("/boom")
    assert response.status_code == 500
    error = assert_error(response.json(), "internal_error")
    assert "secret" not in response.text
    assert error["message"] == "Internal server error"
