"""PostgreSQL-only concurrency invariant for overlapping tutor bookings."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from app.db import models  # noqa: F401 - populate metadata for the RLS assertion
from app.db.base import Base


def test_postgres_exclusion_constraint_rejects_overlap() -> None:
    """Prove the database, not only application code, rejects concurrent-style overlap."""
    url = os.environ.get("POSTGRES_TEST_DATABASE_URL")
    if not url:
        pytest.skip("POSTGRES_TEST_DATABASE_URL is required for the PostgreSQL concurrency gate")
    engine = create_engine(url)
    with engine.connect() as connection, connection.begin() as transaction:
        parent_id = connection.scalar(text("SELECT id FROM users WHERE role='parent' LIMIT 1"))
        tutor_id = connection.scalar(text("SELECT id FROM users WHERE role='tutor' LIMIT 1"))
        subject_id = connection.scalar(text("SELECT id FROM subjects LIMIT 1"))
        assert parent_id and tutor_id and subject_id
        placement_id = uuid4()
        connection.execute(
            text(
                "INSERT INTO placements "
                "(id,parent_id,tutor_id,subject_id,status,agreed_rate_cents,currency,"
                "commission_bps,commission_window_days) "
                "VALUES (:id,:parent,:tutor,:subject,'accepted',5000,'SGD',2500,28)"
            ),
            {"id": placement_id, "parent": parent_id, "tutor": tutor_id, "subject": subject_id},
        )
        lesson = {
            "placement": placement_id,
            "tutor": tutor_id,
            "start": "2026-12-20T10:00:00+00:00",
            "end": "2026-12-20T11:00:00+00:00",
        }
        connection.execute(
            text(
                "INSERT INTO lessons "
                "(id,placement_id,tutor_id,scheduled_at,scheduled_end_at,status,"
                "agreed_amount_cents,payment_state,completion_confirmed_by_parent,"
                "completion_confirmed_by_tutor) VALUES "
                "(:id,:placement,:tutor,:start,:end,'scheduled',5000,'unpaid',false,false)"
            ),
            {**lesson, "id": uuid4()},
        )
        with pytest.raises(IntegrityError), connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO lessons "
                    "(id,placement_id,tutor_id,scheduled_at,scheduled_end_at,status,"
                    "agreed_amount_cents,payment_state,completion_confirmed_by_parent,"
                    "completion_confirmed_by_tutor) VALUES "
                    "(:id,:placement,:tutor,:start,:end,'scheduled',5000,'unpaid',false,false)"
                ),
                {
                    **lesson,
                    "id": uuid4(),
                    "start": "2026-12-20T10:30:00+00:00",
                    "end": "2026-12-20T11:30:00+00:00",
                },
            )
        transaction.rollback()


def test_postgres_application_tables_enable_deny_by_default_rls() -> None:
    """Supabase's exposed public schema must not bypass the FastAPI boundary."""
    url = os.environ.get("POSTGRES_TEST_DATABASE_URL")
    if not url:
        pytest.skip("POSTGRES_TEST_DATABASE_URL is required for the PostgreSQL RLS gate")
    engine = create_engine(url)
    with engine.connect() as connection:
        enabled = set(
            connection.scalars(
                text(
                    "SELECT relname FROM pg_class "
                    "WHERE relnamespace = 'public'::regnamespace AND relrowsecurity"
                )
            )
        )
    assert set(Base.metadata.tables) <= enabled
