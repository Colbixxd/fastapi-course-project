"""Деплой проекта через Docker Compose (нужны Docker и Python, без зависимостей).

    python scripts/deploy.py

При первом запуске создаёт .env из .env.example со случайными секретами, затем собирает образ
и запускает контейнеры. Повторный запуск обновляет приложение: .env и данные не меняются.
"""

import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECRETS = ("APP_SECRET_KEY", "POSTGRES_PASSWORD")


def create_env(env_file: Path, example: Path) -> None:
    lines = []
    for line in example.read_text("utf-8").splitlines():
        name = line.split("=", 1)[0]
        lines.append(f"{name}={secrets.token_hex(32)}" if name in SECRETS else line)
    env_file.write_text("\n".join(lines) + "\n", "utf-8")
    env_file.chmod(0o600)
    print("Создан файл .env со случайными секретами", flush=True)


def compose(*args: str) -> None:
    command = ["docker", "compose", *args]
    print("$", *command, flush=True)
    try:
        subprocess.run(command, cwd=ROOT, check=True)
    except FileNotFoundError:
        sys.exit("Docker не найден: установите Docker Engine или Docker Desktop")
    except subprocess.CalledProcessError as error:
        sys.exit(f"Команда завершилась с кодом {error.returncode}")


def main() -> None:
    env_file = ROOT / ".env"
    if env_file.exists():
        print("Используется существующий файл .env", flush=True)
    else:
        create_env(env_file, ROOT / ".env.example")

    compose("build")
    # --wait: команда завершится успешно, только когда все проверки здоровья пройдены.
    compose("up", "-d", "--wait")
    compose("ps")
    print("Готово. Документация: http://localhost:8000/docs (порт — API_PORT в .env)")


if __name__ == "__main__":
    main()
