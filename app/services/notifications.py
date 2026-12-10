"""Фоновые задачи: выполняются после отправки ответа клиенту (FastAPI BackgroundTasks)."""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger("app.events")


def notify_attachment_uploaded(
    *,
    attachment_id: int,
    filename: str,
    size: int,
    task_id: int,
    project_owner_email: str,
    uploaded_by: str,
) -> None:
    """Записывает событие в журнал и «отправляет» уведомление владельцу проекта.

    Реальная отправка письма заменена записью в журнал событий: в учебном проекте
    нет SMTP-сервера, но механизм фоновой задачи тот же.
    """
    event = {
        "event": "attachment_uploaded",
        "at": datetime.now(UTC).isoformat(),
        "attachment_id": attachment_id,
        "filename": filename,
        "size": size,
        "task_id": task_id,
        "uploaded_by": uploaded_by,
        "notify": project_owner_email,
    }
    log_path = Path(settings.events_log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    logger.info("Notification for %s: %s uploaded %s", project_owner_email, uploaded_by, filename)
