"""Database engine and unit-of-work dependency."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

settings = get_settings()
connect_args: dict[str, object] = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)
if settings.database_serverless and settings.database_url.startswith("postgresql+psycopg"):
    # Supabase transaction pooling does not support prepared statements.
    connect_args["prepare_threshold"] = None
engine_options: dict[str, object] = {"pool_pre_ping": True, "connect_args": connect_args}
if settings.database_url == "sqlite:///:memory:":
    engine_options["poolclass"] = StaticPool
elif settings.database_serverless:
    # One warm function instance keeps at most one application-side connection.
    engine_options.update({"pool_size": 1, "max_overflow": 0, "pool_timeout": 15})
engine = create_engine(settings.database_url, **engine_options)
SessionFactory = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    """Yield one database transaction scope to a request."""
    with SessionFactory() as session:
        yield session
