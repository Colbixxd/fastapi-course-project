from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_ALLOWED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".pdf", ".txt", ".md", ".csv", ".json",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".zip",
}  # fmt: skip


class Settings(BaseSettings):
    """Настройки из переменных окружения / файла .env, проверяются при старте приложения."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Task Manager API"
    app_debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = "sqlite+aiosqlite:///./app.db"

    # JWT. Ключ обязателен: без него приложение не запустится.
    app_secret_key: str = Field(min_length=32)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(30, gt=0, le=24 * 60)
    refresh_token_expire_days: int = Field(7, gt=0, le=90)

    # Файлы
    upload_dir: str = "uploads"
    max_upload_size_mb: int = Field(10, gt=0, le=100)
    allowed_extensions: set[str] = DEFAULT_ALLOWED_EXTENSIONS
    events_log_file: str = "logs/events.log"

    @field_validator("app_secret_key")
    @classmethod
    def secret_is_not_placeholder(cls, value: str) -> str:
        if value.lower().startswith("change_me"):
            raise ValueError(
                "APP_SECRET_KEY is a placeholder; generate one with "
                "`python -c \"import secrets; print(secrets.token_urlsafe(32))\"`"
            )
        return value

    @field_validator("database_url")
    @classmethod
    def database_driver_is_async(cls, value: str) -> str:
        if not value.startswith(("sqlite+aiosqlite://", "postgresql+asyncpg://")):
            raise ValueError(
                "DATABASE_URL must use an async driver: sqlite+aiosqlite or postgresql+asyncpg"
            )
        return value

    @field_validator("allowed_extensions")
    @classmethod
    def normalize_extensions(cls, value: set[str]) -> set[str]:
        return {ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in value}

    @property
    def max_upload_size(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
