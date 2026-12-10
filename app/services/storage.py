import mimetypes
import re
import uuid
from pathlib import Path
from typing import Protocol

from app.core.exceptions import (
    DomainValidationError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)

# Расширения, которые запрещены всегда, даже если их добавят в ALLOWED_EXTENSIONS.
BLOCKED_EXTENSIONS = {
    ".exe", ".bat", ".cmd", ".com", ".msi", ".sh", ".ps1", ".vbs", ".js", ".jar",
    ".scr", ".dll", ".py", ".php", ".html", ".htm", ".svg",
}  # fmt: skip

CHUNK_SIZE = 1024 * 1024  # 1 МБ


class AsyncReadable(Protocol):
    """Любой объект с асинхронным read() — например, fastapi.UploadFile."""

    async def read(self, size: int = -1) -> bytes: ...


def sanitize_filename(raw: str | None) -> str:
    """Оставляет только имя файла без путей и управляющих символов."""
    name = (raw or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().strip(".")
    return name[:255] or "file"


def validate_extension(filename: str, allowed: set[str]) -> str:
    suffixes = [s.lower() for s in Path(filename).suffixes]
    if any(s in BLOCKED_EXTENSIONS for s in suffixes):
        raise UnsupportedMediaTypeError("This file type is forbidden")
    ext = suffixes[-1] if suffixes else ""
    if ext not in allowed:
        raise UnsupportedMediaTypeError(
            f"File extension '{ext or '(none)'}' is not allowed",
            details={"allowed": sorted(allowed)},
        )
    return ext


class FileStorage:
    """Хранение файлов в локальной директории под случайными именами."""

    def __init__(self, base_dir: str | Path, max_size: int) -> None:
        self.base_dir = Path(base_dir)
        self.max_size = max_size

    def path(self, stored_name: str) -> Path:
        path = (self.base_dir / stored_name).resolve()
        # Защита от выхода за пределы директории загрузок (path traversal).
        if self.base_dir.resolve() not in path.parents:
            raise NotFoundError("File not found")
        return path

    async def save(self, upload: AsyncReadable, ext: str) -> tuple[str, int]:
        """Сохраняет файл по частям, прерывая загрузку при превышении лимита."""
        self.base_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}{ext}"
        target = self.path(stored_name)
        size = 0
        try:
            with target.open("wb") as out:
                while chunk := await upload.read(CHUNK_SIZE):
                    size += len(chunk)
                    if size > self.max_size:
                        raise PayloadTooLargeError(
                            f"File is larger than {self.max_size // (1024 * 1024)} MB"
                        )
                    out.write(chunk)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        if size == 0:
            target.unlink(missing_ok=True)
            raise DomainValidationError(
                "File is empty", details=[{"field": "file", "message": "File is empty"}]
            )
        return stored_name, size

    def delete(self, stored_name: str) -> None:
        self.path(stored_name).unlink(missing_ok=True)

    @staticmethod
    def guess_content_type(filename: str) -> str:
        # Тип определяется по расширению, а не по заголовку от клиента.
        return mimetypes.guess_type(filename)[0] or "application/octet-stream"
