# Task Manager API

Учебный проект по дисциплине «Веб-программирование» — сервис управления проектами и задачами на FastAPI.

Каждая лабораторная работа выполняется в отдельной ветке `lab-XX-...`.

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env          # настройки (DATABASE_URL и т.д.)
alembic upgrade head            # создать/обновить схему БД
uvicorn app.main:app --reload
```

Документация: http://127.0.0.1:8000/docs

## Эндпоинты (ЛР №1)

| Метод | Путь | Описание |
|---|---|---|
| GET | `/api/v1/tasks` | список задач |
| GET | `/api/v1/tasks/{task_id}` | задача по id |
| POST | `/api/v1/tasks` | создать задачу (201) |
| PUT | `/api/v1/tasks/{task_id}` | обновить задачу |
| DELETE | `/api/v1/tasks/{task_id}` | удалить задачу (204) |

## База данных (ЛР №2)

Данные хранятся через асинхронный SQLAlchemy (`sqlite+aiosqlite` по умолчанию).
Строка подключения берётся из переменной окружения `DATABASE_URL` (см. `.env.example`).

## Миграции (ЛР №3)

Структура БД меняется только миграциями Alembic (папка `migrations/`).

```bash
alembic upgrade head                      # применить все миграции
alembic downgrade -1                      # откатить последнюю
alembic revision --autogenerate -m "..."  # создать миграцию по изменениям моделей
alembic history                           # список миграций
```

| Ревизия | Описание |
|---|---|
| 0001 | create tasks table |
| 0002 | add status and timestamps to tasks |

Статусы задачи: `todo`, `in_progress`, `done`, `archived`.
