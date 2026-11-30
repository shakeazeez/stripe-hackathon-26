"""Phase E optional assessment privacy, grading, and feature-flag tests."""

from uuid import UUID

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.models import CurriculumLevel, Question, Subject
from app.db.session import SessionFactory
from app.main import app
from app.modules.assessments.service import explanation_with_fallback, grade_answer


def _configuration() -> dict[str, object]:
    with SessionFactory() as session:
        level = session.query(CurriculumLevel).filter_by(label="Primary 5").one()
        subject = session.query(Subject).filter_by(code="MATH").one()
        return {
            "curriculum_level_id": str(level.id),
            "subject_id": str(subject.id),
            "question_count": 3,
        }


def _enable() -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="test", demo_auth_enabled=True, assessment_enabled=True
    )


def test_assessment_disabled_does_not_block_core_matching(client: TestClient) -> None:
    assert (
        client.post(
            "/api/v1/assessments", headers={"X-Demo-User": "parent"}, json=_configuration()
        ).status_code
        == 404
    )
    curriculum = client.get("/api/v1/curriculum")
    assert curriculum.status_code == 200


def test_optional_assessment_hides_answers_grades_and_is_owner_scoped(
    client: TestClient,
) -> None:
    _enable()
    try:
        created = client.post(
            "/api/v1/assessments",
            headers={"X-Demo-User": "parent"},
            json=_configuration(),
        )
        assert created.status_code == 201
        body = created.json()
        assert "answer" not in str(body).casefold()
        assessment_id = body["id"]
        denied = client.get(
            f"/api/v1/assessments/{assessment_id}", headers={"X-Demo-User": "parent-b"}
        )
        assert denied.status_code == 404
        answers = []
        with SessionFactory() as session:
            for item in body["questions"]:
                answer = session.get(Question, UUID(item["question_id"])).answer
                answers.append({"question_id": item["question_id"], "answer": answer})
        answers[-1]["answer"] = "definitely incorrect"
        result = client.post(
            f"/api/v1/assessments/{assessment_id}/submit",
            headers={"X-Demo-User": "parent"},
            json={"answers": answers},
        )
        assert result.status_code == 200
        assert [item["correct"] for item in result.json()["results"]] == [True, True, False]
        assert sum(topic["sample_size"] for topic in result.json()["topic_scores"].values()) == 3
        history = client.get("/api/v1/assessments", headers={"X-Demo-User": "parent"}).json()
        assert [item["id"] for item in history["items"]] == [assessment_id]
        removed = client.delete(
            f"/api/v1/assessments/{assessment_id}", headers={"X-Demo-User": "parent"}
        )
        assert removed.status_code == 204
    finally:
        app.dependency_overrides.pop(get_settings, None)


def test_deterministic_grading_and_explanation_timeout_fallback() -> None:
    assert grade_answer("  Twenty   One ", "twenty one") is True

    def timeout() -> str:
        raise TimeoutError

    assert explanation_with_fallback(timeout, "Reviewed explanation") == "Reviewed explanation"
