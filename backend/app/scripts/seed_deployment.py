"""Safely seed the isolated public demo in a migrated Supabase project."""

import argparse
from urllib.parse import urlparse

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import func, select, text

from app.core.config import get_settings
from app.db.models import CurriculumLevel, Question, Subject, TutorProfile, User
from app.db.session import SessionFactory
from app.scripts.seed_demo import seed_demo


def _project_ref(supabase_url: str) -> str:
    parsed = urlparse(supabase_url)
    hostname = parsed.hostname or ""
    if parsed.scheme != "https" or not hostname.endswith(".supabase.co"):
        raise SystemExit("SUPABASE_URL must be an https://<project-ref>.supabase.co URL")
    return hostname.removesuffix(".supabase.co")


def _migration_head() -> str:
    return ScriptDirectory.from_config(Config("alembic.ini")).get_current_head() or ""


def main() -> None:
    """Verify target identity and schema, then perform only idempotent inserts/uploads."""
    parser = argparse.ArgumentParser(
        description="Seed fictional TutorMatch values into an isolated Supabase demo project."
    )
    parser.add_argument(
        "--project-ref",
        required=True,
        help="Supabase project ref typed explicitly as a wrong-project safeguard.",
    )
    args = parser.parse_args()
    settings = get_settings()
    actual_ref = _project_ref(settings.supabase_url)
    if args.project_ref != actual_ref:
        raise SystemExit(f"Refusing seed: confirmed ref does not match {actual_ref}")
    if settings.app_env != "demo" or not settings.demo_auth_enabled:
        raise SystemExit("Deployment seeding requires APP_ENV=demo and DEMO_AUTH_ENABLED=true")
    if settings.storage_backend != "supabase" or settings.payment_provider != "demo":
        raise SystemExit(
            "Deployment seed requires Supabase storage and the no-charge demo provider"
        )
    if settings.database_url.startswith("sqlite"):
        raise SystemExit("Deployment seed refuses SQLite")

    with SessionFactory() as session:
        current = session.scalar(text("SELECT version_num FROM alembic_version"))
        expected = _migration_head()
        if current != expected:
            raise SystemExit(f"Database migration is {current!r}; expected head {expected!r}")
        seed_demo(session)
        counts = {
            "users": session.scalar(select(func.count()).select_from(User)),
            "levels": session.scalar(select(func.count()).select_from(CurriculumLevel)),
            "subjects": session.scalar(select(func.count()).select_from(Subject)),
            "tutors": session.scalar(select(func.count()).select_from(TutorProfile)),
            "questions": session.scalar(select(func.count()).select_from(Question)),
        }
    print(f"Seeded Supabase demo project {actual_ref}: {counts}")


if __name__ == "__main__":
    main()
