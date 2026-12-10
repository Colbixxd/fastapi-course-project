import json
from pathlib import Path

import pytest
from httpx import AsyncClient

from app.core.config import settings
from tests.conftest import TEST_MAX_UPLOAD, AuthUser, add_member


async def upload(client: AsyncClient, actor: AuthUser, task_id: int, name: str, content: bytes):
    return await client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        files={"file": (name, content, "application/octet-stream")},
        headers=actor.headers,
    )


async def test_upload_saves_file_and_metadata(
    client: AsyncClient, user: AuthUser, task: dict, upload_dir: Path
) -> None:
    response = await upload(client, user, task["id"], "report.pdf", b"%PDF-1.4 test")
    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "report.pdf"
    assert body["content_type"] == "application/pdf"
    assert body["size"] == 13
    assert body["task_id"] == task["id"]
    assert body["user_id"] == user.id

    stored = list(upload_dir.iterdir())
    assert len(stored) == 1
    assert stored[0].suffix == ".pdf" and stored[0].name != "report.pdf"
    assert stored[0].read_bytes() == b"%PDF-1.4 test"


async def test_upload_runs_background_task(client: AsyncClient, user: AuthUser, task: dict):
    await upload(client, user, task["id"], "notes.txt", b"hello")
    events = Path(settings.events_log_file).read_text(encoding="utf-8").splitlines()
    event = json.loads(events[-1])
    assert event["event"] == "attachment_uploaded"
    assert event["filename"] == "notes.txt"
    assert event["notify"] == user.email


async def test_upload_strips_path_from_filename(
    client: AsyncClient, user: AuthUser, task: dict
) -> None:
    response = await upload(client, user, task["id"], "../../etc/passwd.txt", b"x")
    assert response.status_code == 201
    assert response.json()["filename"] == "passwd.txt"


@pytest.mark.parametrize("name", ["virus.exe", "script.bat", "run.sh", "evil.sh.txt", "noext"])
async def test_upload_forbidden_extension_is_415(
    client: AsyncClient, user: AuthUser, task: dict, upload_dir: Path, name: str
) -> None:
    response = await upload(client, user, task["id"], name, b"data")
    assert response.status_code == 415
    assert not upload_dir.exists() or not any(upload_dir.iterdir())


async def test_upload_too_large_is_413(
    client: AsyncClient, user: AuthUser, task: dict, upload_dir: Path
) -> None:
    response = await upload(client, user, task["id"], "big.txt", b"x" * (TEST_MAX_UPLOAD + 1))
    assert response.status_code == 413
    assert not any(upload_dir.iterdir())  # частично записанный файл удалён


async def test_upload_empty_file_is_422(client: AsyncClient, user: AuthUser, task: dict) -> None:
    response = await upload(client, user, task["id"], "empty.txt", b"")
    assert response.status_code == 422


async def test_upload_without_file_is_422(client: AsyncClient, user: AuthUser, task: dict):
    response = await client.post(f"/api/v1/tasks/{task['id']}/attachments", headers=user.headers)
    assert response.status_code == 422


async def test_upload_without_token_is_401(client: AsyncClient, task: dict) -> None:
    response = await client.post(
        f"/api/v1/tasks/{task['id']}/attachments", files={"file": ("a.txt", b"x")}
    )
    assert response.status_code == 401


async def test_upload_to_foreign_task_is_403(
    client: AsyncClient, other_user: AuthUser, task: dict
) -> None:
    response = await upload(client, other_user, task["id"], "a.txt", b"x")
    assert response.status_code == 403


async def test_upload_to_missing_task_is_404(client: AsyncClient, user: AuthUser) -> None:
    response = await upload(client, user, 9999, "a.txt", b"x")
    assert response.status_code == 404


async def test_list_and_download(client: AsyncClient, user: AuthUser, task: dict) -> None:
    attachment = (await upload(client, user, task["id"], "data.csv", b"a,b\n1,2\n")).json()

    listing = (
        await client.get(f"/api/v1/tasks/{task['id']}/attachments", headers=user.headers)
    ).json()
    assert [a["id"] for a in listing["items"]] == [attachment["id"]]

    response = await client.get(f"/api/v1/attachments/{attachment['id']}", headers=user.headers)
    assert response.status_code == 200
    assert response.content == b"a,b\n1,2\n"
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"].startswith("attachment")
    assert response.headers["x-content-type-options"] == "nosniff"


async def test_download_foreign_is_403_and_missing_is_404(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, task: dict
) -> None:
    attachment = (await upload(client, user, task["id"], "a.txt", b"x")).json()
    url = f"/api/v1/attachments/{attachment['id']}"
    assert (await client.get(url, headers=other_user.headers)).status_code == 403
    assert (await client.get("/api/v1/attachments/9999", headers=user.headers)).status_code == 404


async def test_delete_attachment_removes_file(
    client: AsyncClient, user: AuthUser, other_user: AuthUser, project: dict, task: dict,
    upload_dir: Path,
) -> None:
    attachment = (await upload(client, user, task["id"], "a.txt", b"x")).json()
    url = f"/api/v1/attachments/{attachment['id']}"

    await add_member(client, user, project["id"], other_user.id)
    assert (await client.delete(url, headers=other_user.headers)).status_code == 403

    assert (await client.delete(url, headers=user.headers)).status_code == 204
    assert not any(upload_dir.iterdir())
    assert (await client.get(url, headers=user.headers)).status_code == 404


async def test_deleting_task_removes_its_files(
    client: AsyncClient, user: AuthUser, task: dict, upload_dir: Path
) -> None:
    await upload(client, user, task["id"], "a.txt", b"x")
    await upload(client, user, task["id"], "b.txt", b"y")
    assert len(list(upload_dir.iterdir())) == 2

    await client.delete(f"/api/v1/tasks/{task['id']}", headers=user.headers)
    assert not any(upload_dir.iterdir())
