FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Зависимости ставятся отдельным слоем: при изменении кода он берётся из кэша.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Приложение работает от обычного пользователя, а не от root.
RUN useradd --create-home appuser \
    && mkdir -p uploads logs \
    && chown appuser:appuser uploads logs

COPY alembic.ini .
COPY migrations ./migrations
COPY app ./app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

# Миграции применяются при каждом старте; exec передаёт uvicorn сигналы остановки.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
