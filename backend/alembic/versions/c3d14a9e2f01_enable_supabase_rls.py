"""enable deny-by-default RLS for Supabase Data API exposure"""

from collections.abc import Sequence

from alembic import op

revision: str = "c3d14a9e2f01"
down_revision: str | None = "888bb56467d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "users",
    "student_profiles",
    "curriculum_levels",
    "subjects",
    "topics",
    "tutor_profiles",
    "tutor_subjects",
    "availability",
    "papers",
    "questions",
    "question_topics",
    "worksheets",
    "subscriptions",
    "assessments",
    "assessment_answers",
    "match_requests",
    "match_results",
    "placements",
    "lessons",
    "payment_ledger",
    "webhook_events",
)


def upgrade() -> None:
    """Deny direct anon/authenticated Data API access; FastAPI remains the boundary."""
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
