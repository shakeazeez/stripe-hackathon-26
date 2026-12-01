"""Phase B resource integration and security tests."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings
from app.db.models import CurriculumLevel, Subject, Subscription, Topic
from app.db.session import SessionFactory
from app.modules.resources.service import (
    WorksheetConfiguration,
    _question_selection_statement,
    create_download_token,
    parse_download_token,
)


def test_postgres_question_selection_does_not_compare_json_rows() -> None:
    """PostgreSQL cannot apply DISTINCT equality to the Question JSON column."""
    configuration = WorksheetConfiguration(
        curriculum_level_id=uuid4(),
        subject_id=uuid4(),
        topic_ids=(uuid4(), uuid4()),
        difficulty=2,
        question_count=1,
        include_answers=True,
        include_solutions=True,
    )
    sql = str(
        _question_selection_statement(configuration).compile(dialect=postgresql.dialect())
    )
    assert "SELECT DISTINCT" not in sql


def _catalogue_ids() -> tuple[str, str, str]:
    with SessionFactory() as session:
        level = session.query(CurriculumLevel).filter_by(label="Primary 5").one()
        subject = session.query(Subject).filter_by(code="MATH").one()
        topic = session.query(Topic).filter_by(code="FRACTIONS").one()
        return str(level.id), str(subject.id), str(topic.id)


def test_restricted_papers_are_excluded_and_filters_work(client: TestClient) -> None:
    level_id, subject_id, _ = _catalogue_ids()
    response = client.get(
        "/api/v1/papers",
        params={"curriculum_level_id": level_id, "subject_id": subject_id, "year": 2026},
    )
    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 1
    assert all(item["rights_status"] != "restricted" for item in response.json()["items"])


def test_invalid_level_subject_and_topics_are_rejected(client: TestClient) -> None:
    _, subject_id, topic_id = _catalogue_ids()
    invalid_level = "00000000-0000-0000-0000-000000000001"
    topics = client.get(
        "/api/v1/topics",
        params={"curriculum_level_id": invalid_level, "subject_id": subject_id},
    )
    assert topics.status_code == 422
    request = {
        "curriculum_level_id": invalid_level,
        "subject_id": subject_id,
        "topic_ids": [topic_id],
        "difficulty": 2,
        "question_count": 3,
    }
    worksheet = client.post("/api/v1/worksheets", headers={"X-Demo-User": "parent-b"}, json=request)
    assert worksheet.status_code == 422


def test_free_user_cannot_create_worksheet_or_bypass_full_download(client: TestClient) -> None:
    level_id, subject_id, topic_id = _catalogue_ids()
    response = client.post(
        "/api/v1/worksheets",
        headers={"X-Demo-User": "parent"},
        json={
            "curriculum_level_id": level_id,
            "subject_id": subject_id,
            "topic_ids": [topic_id],
            "difficulty": 2,
            "question_count": 3,
        },
    )
    assert response.status_code == 403
    assert response.json()["code"] == "subscription_required"


def test_generate_download_pdf_and_enforce_owner_scope(client: TestClient) -> None:
    level_id, subject_id, topic_id = _catalogue_ids()
    created = client.post(
        "/api/v1/worksheets",
        headers={"X-Demo-User": "parent-b"},
        json={
            "curriculum_level_id": level_id,
            "subject_id": subject_id,
            "topic_ids": [topic_id],
            "difficulty": 2,
            "question_count": 5,
            "include_answers": True,
            "include_solutions": True,
        },
    )
    assert created.status_code == 201
    assert created.json()["download_url"].startswith("/api/v1/downloads/")
    worksheet_id = created.json()["id"]
    detail = client.get(f"/api/v1/worksheets/{worksheet_id}", headers={"X-Demo-User": "parent-b"})
    assert detail.status_code == 200
    prompts = [question["content"] for question in detail.json()["questions"]]
    assert len(prompts) == len(set(prompts)) == 5
    denied = client.get(f"/api/v1/worksheets/{worksheet_id}", headers={"X-Demo-User": "parent"})
    assert denied.status_code == 404
    link = client.post(
        f"/api/v1/worksheets/{worksheet_id}/download",
        headers={"X-Demo-User": "parent-b"},
    )
    download = client.get(link.json()["download_url"])
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    output = Path("tmp/pdfs/test-worksheet.pdf")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(download.content)
    reader = PdfReader(output)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Answer key" in text
    assert "Worked solutions" in text
    assert len(reader.pages) >= 3


def test_insufficient_pool_and_expired_signed_url(client: TestClient) -> None:
    level_id, subject_id, topic_id = _catalogue_ids()
    response = client.post(
        "/api/v1/worksheets",
        headers={"X-Demo-User": "parent-b"},
        json={
            "curriculum_level_id": level_id,
            "subject_id": subject_id,
            "topic_ids": [topic_id],
            "difficulty": 2,
            "question_count": 11,
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["available_count"] == 10
    token = create_download_token(
        kind="worksheet",
        object_id=UUID("00000000-0000-0000-0000-000000000001"),
        user_id=UUID("00000000-0000-0000-0000-000000000002"),
        settings=get_settings(),
        ttl_seconds=-5,
    )
    expired = client.get(f"/api/v1/downloads/{token}")
    assert expired.status_code == 410
    assert expired.json()["code"] == "download_expired"


def test_signed_download_segments_never_depend_on_binary_delimiters() -> None:
    """Regression: arbitrary HMAC bytes must not be parsed as token separators."""
    settings = get_settings()
    owner = uuid4()
    for _ in range(200):
        object_id = uuid4()
        token = create_download_token(
            kind="worksheet", object_id=object_id, user_id=owner, settings=settings
        )
        assert token.count(".") == 1
        payload = parse_download_token(token, settings)
        assert payload["object_id"] == str(object_id)


def test_expired_subscription_revokes_worksheet_access(client: TestClient) -> None:
    level_id, subject_id, topic_id = _catalogue_ids()
    with SessionFactory() as session:
        subscription = (
            session.query(Subscription)
            .filter_by(provider_subscription_id="demo_subscription_parent_b")
            .one()
        )
        subscription.period_end = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    denied = client.post(
        "/api/v1/worksheets",
        headers={"X-Demo-User": "parent-b"},
        json={
            "curriculum_level_id": level_id,
            "subject_id": subject_id,
            "topic_ids": [topic_id],
            "difficulty": 2,
            "question_count": 1,
        },
    )
    assert denied.status_code == 403
    assert denied.json()["code"] == "subscription_required"
