"""add status and timestamps to tasks

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-10 22:52:10.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

task_status = sa.Enum(
    "todo",
    "in_progress",
    "done",
    "archived",
    name="task_status",
    native_enum=False,
    create_constraint=True,
    length=20,
)


def upgrade() -> None:
    # SQLite не позволяет ADD COLUMN с DEFAULT CURRENT_TIMESTAMP, поэтому таблица
    # пересоздаётся с копированием строк. PostgreSQL выполняет обычный ALTER TABLE.
    recreate = "always" if op.get_context().dialect.name == "sqlite" else "never"
    with op.batch_alter_table("tasks", recreate=recreate) as batch_op:
        batch_op.add_column(
            sa.Column("status", task_status, server_default="todo", nullable=False)
        )
        batch_op.add_column(
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            )
        )
        batch_op.create_index("ix_tasks_status", ["status"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_index("ix_tasks_status")
        batch_op.drop_constraint("task_status", type_="check")
        batch_op.drop_column("updated_at")
        batch_op.drop_column("created_at")
        batch_op.drop_column("status")
