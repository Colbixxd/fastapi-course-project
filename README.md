# Task Manager API

[![CI](https://github.com/Colbixxd/fastapi-course-project/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Colbixxd/fastapi-course-project/actions/workflows/ci.yml)

Учебный проект по дисциплине «Веб-программирование» — сервис управления проектами и задачами на FastAPI.

## Описание

REST API, в котором пользователи создают проекты, приглашают участников, ведут задачи с тегами и статусами,
пишут комментарии и прикладывают файлы. Доступ разграничен ролями `admin`, `manager`, `user` и участием в проекте.

Каждая лабораторная работа выполняется в отдельной ветке `lab-XX-...`.

| ЛР | Ветка | Что сделано |
|---|---|---|
| 1 | `lab-01-basic-api` | CRUD задач в памяти, Pydantic-схемы, коды ответов 201/204/404 |
| 2 | `lab-02-database` | SQLAlchemy (async), модели, сессия БД через `Depends` |
| 3 | `lab-03-alembic` | миграции Alembic: таблица задач, статус и временные метки |
| 4 | `lab-04-relations` | пользователи, проекты, теги, комментарии; пагинация, фильтры, сортировка |
| 5 | `lab-05-auth` | JWT (access + refresh), хэш Argon2, роли и права доступа |
| 6 | `lab-06-files` | вложения к задачам, проверка файлов, фоновые задачи |
| 7 | `lab-07-tests` | интеграционные тесты pytest + httpx, покрытие ~97 % |
| 8 | `lab-08-architecture` | слой репозиториев, DI, единый формат ошибок, логирование, проверка настроек |
| 9 | `lab-09-docker` | Dockerfile, Docker Compose: приложение + PostgreSQL, тома, проверки здоровья |
| 10 | `lab-10-cicd` | GitHub Actions (линтер, тесты, сборка образа), скрипт деплоя, документация |

## Технологии

- Python 3.12, FastAPI, Pydantic
- SQLAlchemy (async), Alembic, PostgreSQL (в Docker) или SQLite (локально)
- JWT (PyJWT), Argon2id
- pytest, httpx, ruff
- Docker, Docker Compose, GitHub Actions

## Требования к окружению

- для запуска в контейнерах: Docker с Compose v2;
- для локальной разработки: Python 3.11 или новее (проверяется на 3.12), Git.

## Установка

```bash
git clone https://github.com/Colbixxd/fastapi-course-project.git
cd fastapi-course-project
python -m venv .venv
.venv\Scripts\activate               # Windows; в Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt  # зависимости приложения + тесты и линтер
copy .env.example .env               # Linux/macOS: cp; впишите свой APP_SECRET_KEY
```

## Локальный запуск

```bash
alembic upgrade head            # создать/обновить схему БД
uvicorn app.main:app --reload
```

## Запуск в Docker (ЛР №9)

Самый короткий путь — `python scripts/deploy.py`: скрипт сам создаст `.env`, соберёт образ и дождётся
готовности контейнеров. Вручную: скопируйте `.env.example` в `.env`, задайте `APP_SECRET_KEY`
(≥ 32 символов) и `POSTGRES_PASSWORD` (латинские буквы и цифры), затем:

```bash
docker compose up --build       # собрать образ и запустить api + db
docker compose ps               # состояние контейнеров (healthy)
docker compose logs -f api      # логи приложения
docker compose down             # остановить; данные остаются в томах
docker compose down -v          # остановить и УДАЛИТЬ данные
```

Документация: http://localhost:8000/docs (порт меняется переменной `API_PORT`).

| Сервис | Образ | Назначение |
|---|---|---|
| `db` | `postgres:17-alpine` | база данных, том `db_data`, проверка `pg_isready` |
| `api` | собирается из `Dockerfile` | приложение, тома `uploads` и `logs`, проверка `GET /health` |

- `api` запускается после того, как `db` стала `healthy`, и сам применяет миграции (`alembic upgrade head`).
- Порт базы наружу не открыт: к ней обращается только `api` по имени `db` внутри сети Compose.
- Администратор: `docker compose exec api python -m app.create_admin admin@example.com`.
- Проверка запущенного проекта: `python scripts/smoke_test.py seed`, затем `python scripts/smoke_test.py verify`.
- `POSTGRES_PASSWORD` применяется только при первом создании тома `db_data`.

## Документация API

После запуска: Swagger UI — http://localhost:8000/docs, ReDoc — http://localhost:8000/redoc,
схема OpenAPI — http://localhost:8000/openapi.json.

## Примеры запросов

```bash
# регистрация и вход
curl -X POST http://localhost:8000/api/v1/auth/register -H "Content-Type: application/json" \
  -d '{"email": "ivan@example.com", "full_name": "Ivan Petrov", "password": "strong-pass-1"}'
curl -X POST http://localhost:8000/api/v1/auth/login -d "username=ivan@example.com&password=strong-pass-1"

# TOKEN — значение access_token из ответа на вход
curl -X POST http://localhost:8000/api/v1/projects -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"name": "Course project"}'
curl -X POST http://localhost:8000/api/v1/projects/1/tasks -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"title": "Write report", "tags": ["docs"]}'
curl "http://localhost:8000/api/v1/tasks?status=todo&sort_by=created_at&order=desc" \
  -H "Authorization: Bearer $TOKEN"
```

## Переменные окружения

Образец — `.env.example`. Значения проверяются при старте (`app/core/config.py`); при ошибке приложение не запускается.

| Переменная | По умолчанию | Описание |
|---|---|---|
| `APP_NAME` | Task Manager API | название в документации |
| `APP_DEBUG` | false | режим отладки (SQL-запросы в лог) |
| `LOG_LEVEL` | INFO | DEBUG / INFO / WARNING / ERROR |
| `DATABASE_URL` | sqlite+aiosqlite:///./app.db | только асинхронные драйверы: `sqlite+aiosqlite`, `postgresql+asyncpg` |
| `APP_SECRET_KEY` | — (обязательна) | ключ подписи JWT, ≥ 32 символов, не заглушка `change_me…` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 30 | срок жизни access-токена (1–1440) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | 7 | срок жизни refresh-токена (1–90) |
| `UPLOAD_DIR` | uploads | папка для вложений |
| `MAX_UPLOAD_SIZE_MB` | 10 | максимальный размер файла (1–100) |
| `EVENTS_LOG_FILE` | logs/events.log | журнал событий фоновых задач |

Только для Docker Compose (строка `DATABASE_URL` для контейнера собирается из них):

| Переменная | По умолчанию | Описание |
|---|---|---|
| `POSTGRES_DB` | taskmanager | имя базы данных |
| `POSTGRES_USER` | taskmanager | пользователь базы данных |
| `POSTGRES_PASSWORD` | — (обязательна) | пароль базы данных, латинские буквы и цифры |
| `API_PORT` | 8000 | порт приложения на компьютере или сервере |

## CI/CD и деплой (ЛР №10)

При каждом push и pull request GitHub Actions (`.github/workflows/ci.yml`) выполняет три задания:

| Задание | Что делает |
|---|---|
| `lint` | `ruff check .` |
| `test` | `pytest` с покрытием, порог — 90 % |
| `build` | после успешных `lint` и `test`: сборка образа, пробный деплой в Docker Compose, запросы к API, проверка сохранности данных после пересоздания контейнеров |

Деплой на сервер (нужны Git, Docker и Python 3):

```bash
git clone https://github.com/Colbixxd/fastapi-course-project.git
cd fastapi-course-project
python3 scripts/deploy.py
```

Скрипт создаёт `.env` со случайными секретами (если файла ещё нет), собирает образ, запускает контейнеры
и ждёт, пока они станут `healthy`. Миграции применяются автоматически при старте `api`.

- Обновление: `git pull`, затем снова `python3 scripts/deploy.py`; `.env` и данные сохраняются.
- Откат кода: `git checkout <коммит>` и повторный запуск скрипта. Миграции при этом назад не откатываются.
- Резервная копия: `docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup.sql`.
- Для открытого доступа из интернета перед приложением нужен обратный прокси с HTTPS (nginx, Caddy).

## Архитектура (ЛР №8)

```text
HTTP-запрос
  │
  ├─ middleware: RequestLoggingMiddleware (лог + X-Request-ID), BodySizeLimitMiddleware (413 до разбора тела)
  ▼
app/api/v1/*.py        маршруты: принимают запрос, вызывают сервис, возвращают схему ответа
  │  Depends(...)      app/api/deps.py собирает сервисы из репозиториев (внедрение зависимостей)
  ▼
app/services/*.py      бизнес-логика и правила доступа (AccessPolicy), бросают AppError
  ▼
app/repositories/*.py  запросы к БД через SQLAlchemy (фильтры, пагинация, жадная загрузка)
  ▼
app/models/*.py        ORM-модели  ←→  БД (схема — миграции Alembic)

app/schemas/*.py       Pydantic-схемы входа и выхода
app/core/              config (pydantic-settings), security (JWT, Argon2), exceptions,
                       error_handlers, logging, middleware
```

- Маршруты не содержат логики и не работают с БД — только вызов сервиса.
- Сервисы не зависят от FastAPI: они бросают `NotFoundError`, `ForbiddenError`, `ConflictError` и т.д.
  из `app/core/exceptions.py`, а `app/core/error_handlers.py` превращает их в HTTP-ответ.
- Репозитории получают сессию в конструкторе; одна сессия на запрос общая для всех репозиториев.
- Благодаря DI сервис можно протестировать с заглушкой вместо репозитория (`tests/test_access_policy.py`).

### Единый формат ошибок

```json
{"error": {"code": "not_found", "message": "Task 42 not found", "details": {}}}
```

```json
{
  "error": {
    "code": "validation_error",
    "message": "Invalid input data",
    "details": [{"field": "email", "message": "value is not a valid email address: ..."}]
  }
}
```

| Код | `error.code` |
|---|---|
| 401 | `unauthorized` (+ заголовок `WWW-Authenticate: Bearer`) |
| 403 | `forbidden` |
| 404 | `not_found` |
| 405 | `method_not_allowed` |
| 409 | `conflict` |
| 413 | `payload_too_large` |
| 415 | `unsupported_media_type` |
| 422 | `validation_error` |
| 500 | `internal_error` (подробности только в логе сервера) |

### Логирование

Каждый запрос пишется в лог: `2026-12-10 23:59:01 INFO app.requests [<request-id>] GET /api/v1/tasks -> 200 (4.2 ms)`.
Идентификатор запроса берётся из заголовка `X-Request-ID` или генерируется и возвращается в ответе.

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
| POST | `/api/v1/auth/register` | регистрация (201) |
| POST | `/api/v1/auth/login` | вход, form-data `username`=email и `password` → пара токенов |
| POST | `/api/v1/auth/refresh` | новая пара токенов по refresh-токену |
| GET | `/api/v1/users/me` | текущий пользователь |
| PUT | `/api/v1/users/me` | изменить свой профиль (и пароль) |
| GET | `/api/v1/users` | список пользователей (admin, manager) |
| GET | `/api/v1/users/{user_id}` | пользователь по id (admin, manager) |
| PATCH | `/api/v1/users/{user_id}/role` | сменить роль (admin) |
| POST | `/api/v1/projects` | создать проект |
| GET | `/api/v1/projects` | список проектов |
| GET | `/api/v1/projects/{project_id}` | проект по id |
| PUT | `/api/v1/projects/{project_id}` | обновить проект |
| DELETE | `/api/v1/projects/{project_id}` | удалить проект вместе с задачами |
| GET | `/api/v1/projects/{project_id}/members` | участники проекта |
| POST | `/api/v1/projects/{project_id}/members` | добавить участника (владелец, admin) |
| DELETE | `/api/v1/projects/{project_id}/members/{user_id}` | удалить участника |
| POST | `/api/v1/projects/{project_id}/tasks` | создать задачу в проекте |
| GET | `/api/v1/tasks` | список задач |
| GET | `/api/v1/tasks/{task_id}` | задача по id |
| PUT | `/api/v1/tasks/{task_id}` | обновить задачу |
| DELETE | `/api/v1/tasks/{task_id}` | удалить задачу |
| POST | `/api/v1/tasks/{task_id}/comments` | добавить комментарий |
| GET | `/api/v1/tasks/{task_id}/comments` | комментарии задачи |
| POST | `/api/v1/tasks/{task_id}/attachments` | загрузить вложение (multipart, поле `file`) |
| GET | `/api/v1/tasks/{task_id}/attachments` | метаданные вложений задачи |
| GET | `/api/v1/attachments/{attachment_id}` | скачать файл |
| DELETE | `/api/v1/attachments/{attachment_id}` | удалить вложение (автор, владелец проекта, manager, admin) |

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

## Аутентификация и авторизация (ЛР №5)

1. `POST /auth/register` — пароль сохраняется только в виде хэша Argon2id.
2. `POST /auth/login` — сервер возвращает `access_token` (30 мин) и `refresh_token` (7 дней), это JWT с подписью HS256.
3. Клиент передаёт `Authorization: Bearer <access_token>`; зависимость `get_current_user` проверяет токен.
4. Когда access-токен истёк — `POST /auth/refresh`.

В Swagger UI: кнопка **Authorize** → email в поле `username`, пароль.

Роли: `admin`, `manager`, `user` (по умолчанию при регистрации — `user`).

| Действие | Разрешено |
|---|---|
| Регистрация, вход | всем |
| Свой профиль | аутентифицированным |
| Создание проекта | аутентифицированным (становится владельцем) |
| Просмотр проекта, его задач и комментариев | владелец, участник, manager, admin |
| Изменение / удаление проекта, управление участниками | владелец, admin |
| Создание и изменение задачи, комментарии | участник проекта (владелец или член), manager, admin |
| Удаление задачи | автор задачи, владелец проекта, manager, admin |
| Список пользователей | manager, admin |
| Смена роли | admin |

Коды ошибок: `401` — нет или неверный токен, `403` — недостаточно прав, `422` — ошибка валидации.

Первого администратора создаёт консольная команда (пароль запрашивается интерактивно):

```bash
python -m app.create_admin admin@example.com --name "Администратор"
```

## Файлы и фоновые задачи (ЛР №6)

- Файлы сохраняются в `UPLOAD_DIR` (по умолчанию `uploads/`) под случайным именем `<uuid>.<ext>`;
  в БД (`attachments`) хранятся только метаданные: `filename`, `file_path`, `content_type`, `size`, `task_id`, `user_id`, `created_at`.
- Проверки: размер до `MAX_UPLOAD_SIZE_MB` (иначе `413`), расширение из белого списка (иначе `415`),
  опасные расширения (`.exe`, `.bat`, `.sh`, `.ps1`, `.html`, …) запрещены даже внутри двойного расширения,
  из имени удаляются пути (`../`) и управляющие символы, пустой файл — `422`.
- `Content-Type` определяется по расширению, а не по заголовку клиента; файл отдаётся как `attachment` с `X-Content-Type-Options: nosniff`.
- После загрузки запускается фоновая задача (`BackgroundTasks`): событие записывается в `EVENTS_LOG_FILE`
  и «отправляется» уведомление владельцу проекта.
- При удалении вложения, задачи или проекта файлы удаляются с диска.

## Тесты (ЛР №7)

```bash
pytest                               # все тесты
pytest --cov --cov-report=term       # с отчётом о покрытии
pytest tests/test_tasks.py -k delete # выборочно
ruff check .                         # линтер
```

- Интеграционные тесты на `pytest` + `httpx.AsyncClient` (`ASGITransport`), асинхронные через `pytest-asyncio`.
- Каждый тест получает **свою БД SQLite в памяти** (фикстура `engine`), основная БД не используется.
- Зависимости FastAPI переопределяются через `app.dependency_overrides`: `get_session` → тестовая БД,
  `get_file_storage` → временная папка `tmp_path`.
- Фикстуры `user`, `other_user`, `manager`, `admin`, `project`, `task`, `make_user` готовят данные.

| Файл | Что проверяется |
|---|---|
| `test_auth.py` | регистрация (201), хэш пароля, вход (200 + токены), 401 при неверных данных, refresh, просроченный и поддельный токен, 409, 422 |
| `test_users.py` | `/users/me`, 401 без токена, смена профиля и пароля, роли, 403 |
| `test_projects.py` | создание, список (только доступные), пагинация, сортировка, поиск, 403 на чужой проект, 404, участники |
| `test_tasks.py` | CRUD задач, теги, фильтры `status`/`tag`/`project_id`/`q`, сортировка, 422 на неверные параметры, правила удаления |
| `test_comments.py` | комментарии, подмена автора невозможна, 401/403/404/422 |
| `test_attachments.py` | загрузка, фоновая задача, 413/415/422, скачивание, удаление файлов с диска |
| `test_migrations.py` | `upgrade head` → `downgrade base` → `upgrade head`, модели совпадают с миграциями |
| `test_errors.py` | единый формат ошибок 401/403/404/405/409/413/415/422/500, `X-Request-ID` |
| `test_config.py` | проверка настроек: слабый ключ, синхронный драйвер БД, неверные лимиты |
| `test_access_policy.py` | модульные тесты правил доступа с заглушкой репозитория |

Покрытие кода тестами — около 97 %.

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
| 0004 | add auth fields, roles, project members, task creator |
| 0005 | add attachments |

Статусы задачи: `todo`, `in_progress`, `done`, `archived`.
