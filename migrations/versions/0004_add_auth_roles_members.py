"""add auth fields, roles, project members, task creator

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-10 23:20:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

user_role = sa.Enum(
    "admin",
    "manager",
    "user",
    name="user_role",
    native_enum=False,
    create_constraint=True,
    length=20,
)


def upgrade() -> None:
    # Пересоздание таблицы нужно только SQLite, PostgreSQL выполняет ALTER TABLE.
    recreate = "always" if op.get_context().dialect.name == "sqlite" else "never"

    # Пользователи, созданные до ЛР №5, получают пустой хэш: войти под ними нельзя,
    # пока администратор не задаст пароль.
    with op.batch_alter_table("users", recreate=recreate) as batch_op:
        batch_op.add_column(
            sa.Column("hashed_password", sa.String(length=255), server_default="", nullable=False)
        )
        batch_op.add_column(sa.Column("role", user_role, server_default="user", nullable=False))
        batch_op.add_column(
            sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False)
        )
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "hashed_password", existing_type=sa.String(length=255), server_default=None
        )

    op.create_table(
        "project_members",
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_project_members_project_id_projects",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_project_members_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("project_id", "user_id", name="pk_project_members"),
    )

    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(sa.Column("creator_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_tasks_creator_id", ["creator_id"])
        batch_op.create_foreign_key(
            "fk_tasks_creator_id_users", "users", ["creator_id"], ["id"], ondelete="SET NULL"
        )


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_constraint("fk_tasks_creator_id_users", type_="foreignkey")
        batch_op.drop_index("ix_tasks_creator_id")
        batch_op.drop_column("creator_id")

    op.drop_table("project_members")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("user_role", type_="check")
        batch_op.drop_column("is_active")
        batch_op.drop_column("role")
        batch_op.drop_column("hashed_password")
