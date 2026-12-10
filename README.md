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

## Модель данных (ЛР №4)

```text
User    1 --- M Project   (projects.owner_id)
Project 1 --- M Task      (tasks.project_id, ON DELETE CASCADE)
Task    M --- M Tag       (таблица task_tags)
Task    1 --- M Comment   (comments.task_id)
User    1 --- M Comment   (comments.author_id)
```

## Эндпоинты

| Метод | Путь | Описание |
|---|---|---|
| POST | `/api/v1/users` | создать пользователя (временно, до ЛР №5) |
| GET | `/api/v1/users` | список пользователей |
| GET | `/api/v1/users/{user_id}` | пользователь по id |
| POST | `/api/v1/projects` | создать проект |
| GET | `/api/v1/projects` | список проектов |
| GET | `/api/v1/projects/{project_id}` | проект по id |
| PUT | `/api/v1/projects/{project_id}` | обновить проект |
| DELETE | `/api/v1/projects/{project_id}` | удалить проект вместе с задачами |
| POST | `/api/v1/projects/{project_id}/tasks` | создать задачу в проекте |
| GET | `/api/v1/tasks` | список задач |
| GET | `/api/v1/tasks/{task_id}` | задача по id |
| PUT | `/api/v1/tasks/{task_id}` | обновить задачу |
| DELETE | `/api/v1/tasks/{task_id}` | удалить задачу |
| POST | `/api/v1/tasks/{task_id}/comments` | добавить комментарий |
| GET | `/api/v1/tasks/{task_id}/comments` | комментарии задачи |

### Пагинация, фильтрация, сортировка

```text
GET /api/v1/tasks?page=1&size=10
GET /api/v1/tasks?sort_by=created_at&order=desc
GET /api/v1/tasks?status=in_progress
GET /api/v1/tasks?project_id=1
GET /api/v1/tasks?tag=backend
GET /api/v1/tasks?q=отчёт
```

Ответ списка:

```json
{"items": [], "total": 0, "page": 1, "size": 10, "pages": 0}
```

`size` — от 1 до 100. Теги задач подгружаются через `selectinload`, авторы
комментариев — через `joinedload`, поэтому проблемы N+1 нет.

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
| 0003 | add users, projects, tags, comments (старые задачи переносятся в проект «Legacy») |

Статусы задачи: `todo`, `in_progress`, `done`, `archived`.
