"""Создание администратора или повышение существующего пользователя до admin.

    python -m app.create_admin admin@example.com --name "Администратор"

Пароль запрашивается интерактивно (не попадает в историю команд).
"""

import argparse
import asyncio
import getpass

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models.user import User, UserRole


async def create_admin(email: str, full_name: str, password: str | None) -> None:
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            if not password:
                raise SystemExit("Password is required for a new user")
            user = User(email=email.lower(), full_name=full_name)
            session.add(user)
        if password:
            user.hashed_password = hash_password(password)
        user.role = UserRole.ADMIN
        await session.commit()
        print(f"User {user.email} is admin now (id={user.id})")
    await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("--name", default="Administrator")
    parser.add_argument(
        "--keep-password", action="store_true", help="не менять пароль существующего пользователя"
    )
    args = parser.parse_args()

    password = None
    if not args.keep_password:
        password = getpass.getpass("Password (min 8 chars): ")
        if len(password) < 8:
            raise SystemExit("Password must be at least 8 characters long")
    asyncio.run(create_admin(args.email, args.name, password))


if __name__ == "__main__":
    main()
