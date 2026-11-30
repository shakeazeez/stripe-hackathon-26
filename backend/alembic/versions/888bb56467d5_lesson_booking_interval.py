"""lesson booking interval"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "888bb56467d5"
down_revision: str | None = "a6fe306efabe"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("lessons") as batch:
            batch.add_column(sa.Column("tutor_id", sa.Uuid(), nullable=False))
            batch.add_column(
                sa.Column("scheduled_end_at", sa.DateTime(timezone=True), nullable=False)
            )
            batch.create_index("ix_lessons_scheduled_end_at", ["scheduled_end_at"])
            batch.create_index("ix_lessons_tutor_id", ["tutor_id"])
            batch.create_foreign_key(
                "fk_lessons_tutor_id_users", "users", ["tutor_id"], ["id"]
            )
        return
    op.add_column("lessons", sa.Column("tutor_id", sa.Uuid(), nullable=False))
    op.add_column(
        "lessons", sa.Column("scheduled_end_at", sa.DateTime(timezone=True), nullable=False)
    )
    op.create_index(
        op.f("ix_lessons_scheduled_end_at"), "lessons", ["scheduled_end_at"], unique=False
    )
    op.create_index(op.f("ix_lessons_tutor_id"), "lessons", ["tutor_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_lessons_tutor_id_users"), "lessons", "users", ["tutor_id"], ["id"]
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
        op.execute(
            "ALTER TABLE lessons ADD CONSTRAINT lessons_no_tutor_overlap "
            "EXCLUDE USING gist (tutor_id WITH =, "
            "tstzrange(scheduled_at, scheduled_end_at, '[)') WITH &&) "
            "WHERE (status IN ('scheduled', 'completed'))"
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("lessons") as batch:
            batch.drop_constraint("fk_lessons_tutor_id_users", type_="foreignkey")
            batch.drop_index("ix_lessons_tutor_id")
            batch.drop_index("ix_lessons_scheduled_end_at")
            batch.drop_column("scheduled_end_at")
            batch.drop_column("tutor_id")
        return
    if op.get_bind().dialect.name == "postgresql":
        op.drop_constraint("lessons_no_tutor_overlap", "lessons", type_="exclude")
    op.drop_constraint(op.f("fk_lessons_tutor_id_users"), "lessons", type_="foreignkey")
    op.drop_index(op.f("ix_lessons_tutor_id"), table_name="lessons")
    op.drop_index(op.f("ix_lessons_scheduled_end_at"), table_name="lessons")
    op.drop_column("lessons", "scheduled_end_at")
    op.drop_column("lessons", "tutor_id")
