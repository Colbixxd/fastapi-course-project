"""Миграции применяются на пустую БД, откатываются и совпадают с моделями."""

import asyncio
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def alembic_config(tmp_path: Path) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.attributes["database_url"] = f"sqlite+aiosqlite:///{tmp_path / 'migrations.db'}"
    return config


def _run(func, *args) -> None:
    # env.py вызывает asyncio.run(), поэтому команды выполняются в отдельном потоке,
    # вне event loop pytest-asyncio.
    asyncio.run(asyncio.to_thread(func, *args))


def test_upgrade_downgrade_upgrade(alembic_config: Config) -> None:
    _run(command.upgrade, alembic_config, "head")
    _run(command.downgrade, alembic_config, "base")
    _run(command.upgrade, alembic_config, "head")


def test_models_match_migrations(alembic_config: Config) -> None:
    _run(command.upgrade, alembic_config, "head")
    # Бросает исключение, если модели изменены, а миграция не создана.
    _run(command.check, alembic_config)
