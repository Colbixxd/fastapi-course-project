"""Проверка настроек через pydantic-settings: приложение не стартует с опасной конфигурацией."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

GOOD_SECRET = "x" * 32


def make(**overrides) -> Settings:
    values = {"app_secret_key": GOOD_SECRET, **overrides}
    return Settings(_env_file=None, **values)


def test_valid_settings() -> None:
    settings = make(max_upload_size_mb=5, allowed_extensions={"PDF", ".TXT"})
    assert settings.max_upload_size == 5 * 1024 * 1024
    assert settings.allowed_extensions == {".pdf", ".txt"}


@pytest.mark.parametrize(
    "overrides",
    [
        {"app_secret_key": "short"},
        {"app_secret_key": "change_me_to_a_random_string_of_at_least_32_chars"},
        {"database_url": "sqlite:///./app.db"},  # синхронный драйвер
        {"database_url": "mysql://localhost/db"},
        {"access_token_expire_minutes": 0},
        {"max_upload_size_mb": 0},
        {"max_upload_size_mb": 1000},
        {"jwt_algorithm": "none"},
        {"log_level": "VERBOSE"},
    ],
)
def test_invalid_settings_are_rejected(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        make(**overrides)


def test_secret_key_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
