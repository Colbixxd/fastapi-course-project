from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Task Manager API"
    app_debug: bool = False
    database_url: str = "sqlite+aiosqlite:///./app.db"

    # JWT
    app_secret_key: str = "change_me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Файлы
    upload_dir: str = "uploads"
    max_upload_size_mb: int = 10
    allowed_extensions: set[str] = {
        ".png", ".jpg", ".jpeg", ".gif", ".webp",
        ".pdf", ".txt", ".md", ".csv", ".json",
        ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".zip",
    }  # fmt: skip
    events_log_file: str = "logs/events.log"

    @property
    def max_upload_size(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
