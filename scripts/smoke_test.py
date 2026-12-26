"""Проверка запущенного приложения через HTTP (нужен только Python, без зависимостей).

    python scripts/smoke_test.py seed     # создать пользователя, проект, задачу и вложение
    python scripts/smoke_test.py verify   # убедиться, что эти данные на месте

Между командами контейнеры можно пересоздать: так проверяется, что данные хранятся в томах.
"""

import argparse
import json
import urllib.parse
import urllib.request

EMAIL = "smoke@example.com"
PASSWORD = "smoke-password-1"
PROJECT = "Smoke test"
FILE_TEXT = "Файл для проверки тома uploads"


class Api:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None

    def call(self, method: str, path: str, body: bytes | None = None, content_type: str = ""):
        request = urllib.request.Request(self.base_url + path, data=body, method=method)
        if content_type:
            request.add_header("Content-Type", content_type)
        if self.token:
            request.add_header("Authorization", f"Bearer {self.token}")
        # Ответ 4xx/5xx — исключение HTTPError, скрипт завершится с ненулевым кодом.
        with urllib.request.urlopen(request, timeout=10) as response:
            print(f"{method} {path} -> {response.status}")
            return response.read().decode("utf-8")

    def get(self, path: str):
        return json.loads(self.call("GET", path))

    def post(self, path: str, data: dict):
        return json.loads(self.call("POST", path, json.dumps(data).encode(), "application/json"))

    def login(self) -> None:
        form = urllib.parse.urlencode({"username": EMAIL, "password": PASSWORD}).encode()
        answer = self.call(
            "POST", "/api/v1/auth/login", form, "application/x-www-form-urlencoded"
        )
        self.token = json.loads(answer)["access_token"]


def seed(api: Api) -> None:
    api.post(
        "/api/v1/auth/register", {"email": EMAIL, "full_name": "Smoke Test", "password": PASSWORD}
    )
    api.login()
    project = api.post("/api/v1/projects", {"name": PROJECT})
    task = api.post(
        f"/api/v1/projects/{project['id']}/tasks", {"title": "Проверить Docker", "tags": ["docker"]}
    )
    multipart = (
        "--smoke\r\n"
        'Content-Disposition: form-data; name="file"; filename="note.txt"\r\n'
        "Content-Type: text/plain\r\n\r\n"
        f"{FILE_TEXT}\r\n--smoke--\r\n"
    ).encode()
    api.call(
        "POST",
        f"/api/v1/tasks/{task['id']}/attachments",
        multipart,
        "multipart/form-data; boundary=smoke",
    )
    print("Данные созданы")


def verify(api: Api) -> None:
    api.login()
    tasks = api.get("/api/v1/tasks?tag=docker")
    assert tasks["total"] == 1, f"ожидалась одна задача, получено: {tasks['total']}"
    task = tasks["items"][0]
    files = api.get(f"/api/v1/tasks/{task['id']}/attachments")
    assert files["total"] == 1, f"ожидалось одно вложение, получено: {files['total']}"
    content = api.call("GET", f"/api/v1/attachments/{files['items'][0]['id']}")
    assert content == FILE_TEXT, "содержимое файла изменилось"
    print(f"Данные на месте: задача «{task['title']}», файл {files['items'][0]['filename']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seed", "verify"])
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    api = Api(args.url)
    print("Состояние:", api.get("/health"))
    {"seed": seed, "verify": verify}[args.action](api)


if __name__ == "__main__":
    main()
