"""Owner-scoped HTTP API for the disabled-by-default assessment feature."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.auth import Principal, require_role
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.db.models import Assessment, AssessmentAnswer, Question, QuestionTopic, Topic
from app.db.session import get_session
from app.modules.assessments.service import explanation_with_fallback, grade_answer

router = APIRouter(prefix="/api/v1/assessments", tags=["assessments"])
SessionDependency = Annotated[Session, Depends(get_session)]
ParentDependency = Annotated[Principal, Depends(require_role("parent"))]
SettingsDependency = Annotated[Settings, Depends(get_settings)]


class AssessmentCreateBody(BaseModel):
    """Small objective diagnostic configuration."""

    curriculum_level_id: UUID
    subject_id: UUID
    question_count: int = Field(default=5, ge=1, le=10)


class SubmittedAnswer(BaseModel):
    question_id: UUID
    answer: str = Field(min_length=1, max_length=500)


class AssessmentSubmitBody(BaseModel):
    answers: list[SubmittedAnswer] = Field(min_length=1, max_length=10)


def _enabled(settings: Settings) -> None:
    if not settings.assessment_enabled:
        raise ApiError(404, "feature_disabled", "Optional assessments are not enabled")


def _owned(session: Session, assessment_id: UUID, owner_id: UUID) -> Assessment:
    assessment = session.scalar(
        select(Assessment).where(Assessment.id == assessment_id, Assessment.owner_id == owner_id)
    )
    if assessment is None:
        raise ApiError(404, "assessment_not_found", "Assessment not found")
    return assessment


def _public(assessment: Assessment) -> dict[str, object]:
    """Never expose stored correct answers before submission."""
    return {
        "id": assessment.id,
        "questions": assessment.question_snapshots,
        "topic_scores": assessment.topic_scores if assessment.submitted_at else {},
        "submitted_at": assessment.submitted_at,
        "optional": True,
    }


@router.post("", status_code=201)
def create_assessment(
    body: AssessmentCreateBody,
    session: SessionDependency,
    parent: ParentDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    """Create an optional attempt from reviewed, rights-cleared objective questions."""
    _enabled(settings)
    rows = session.execute(
        select(Question, QuestionTopic, Topic)
        .join(QuestionTopic, QuestionTopic.question_id == Question.id)
        .join(Topic, Topic.id == QuestionTopic.topic_id)
        .where(
            Topic.curriculum_level_id == body.curriculum_level_id,
            Topic.subject_id == body.subject_id,
            Question.review_state == "reviewed",
            Question.rights_status.in_(("original", "authorised")),
        )
        .order_by(Question.stable_key, Question.version.desc())
        .limit(body.question_count)
    ).all()
    if len(rows) < body.question_count:
        raise ApiError(409, "insufficient_question_pool", "Not enough reviewed questions")
    snapshots = [
        {
            "question_id": str(question.id),
            "version": question.version,
            "content": question.content,
            "topic_id": str(topic.id),
            "topic_name": topic.name,
        }
        for question, _association, topic in rows
    ]
    assessment = Assessment(
        owner_id=parent.user_id,
        student_profile_id=None,
        question_snapshots=snapshots,
        topic_scores={},
        submitted_at=None,
    )
    session.add(assessment)
    session.commit()
    return _public(assessment)


@router.get("")
def assessment_history(
    session: SessionDependency, parent: ParentDependency, settings: SettingsDependency
) -> dict[str, object]:
    """List only the current parent's optional diagnostic history."""
    _enabled(settings)
    rows = session.scalars(
        select(Assessment)
        .where(Assessment.owner_id == parent.user_id)
        .order_by(Assessment.created_at.desc())
    ).all()
    return {"items": [_public(row) for row in rows]}


@router.get("/{assessment_id}")
def assessment_detail(
    assessment_id: UUID,
    session: SessionDependency,
    parent: ParentDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    _enabled(settings)
    return _public(_owned(session, assessment_id, parent.user_id))


@router.post("/{assessment_id}/submit")
def submit_assessment(
    assessment_id: UUID,
    body: AssessmentSubmitBody,
    session: SessionDependency,
    parent: ParentDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    """Grade once against immutable question versions and report sample sizes."""
    _enabled(settings)
    assessment = _owned(session, assessment_id, parent.user_id)
    if assessment.submitted_at:
        raise ApiError(409, "assessment_already_submitted", "Assessment was already submitted")
    expected_ids = {UUID(str(item["question_id"])) for item in assessment.question_snapshots}
    submitted = {item.question_id: item.answer for item in body.answers}
    if set(submitted) != expected_ids or len(submitted) != len(body.answers):
        raise ApiError(422, "invalid_answers", "Submit exactly one answer for each question")
    results: list[dict[str, object]] = []
    topic_totals: dict[str, dict[str, int]] = {}
    for snapshot in assessment.question_snapshots:
        question_id = UUID(str(snapshot["question_id"]))
        question = session.scalar(
            select(Question).where(
                Question.id == question_id, Question.version == int(snapshot["version"])
            )
        )
        if question is None:
            raise ApiError(409, "question_version_missing", "A question version is unavailable")
        correct = grade_answer(submitted[question_id], question.answer)
        session.add(
            AssessmentAnswer(
                assessment_id=assessment.id,
                question_id=question.id,
                question_version=question.version,
                submitted_answer=submitted[question_id],
                is_correct=correct,
            )
        )
        topic_name = str(snapshot["topic_name"])
        score = topic_totals.setdefault(topic_name, {"correct": 0, "sample_size": 0})
        score["sample_size"] += 1
        score["correct"] += int(correct)
        results.append(
            {
                "question_id": question.id,
                "correct": correct,
                "correct_answer": question.answer,
                "explanation": explanation_with_fallback(None, question.solution),
            }
        )
    assessment.topic_scores = topic_totals
    assessment.submitted_at = datetime.now(UTC)
    session.commit()
    return {"id": assessment.id, "results": results, "topic_scores": topic_totals}


@router.delete("/{assessment_id}", status_code=204)
def delete_assessment(
    assessment_id: UUID,
    session: SessionDependency,
    parent: ParentDependency,
    settings: SettingsDependency,
) -> None:
    """Let a parent permanently remove optional learning history."""
    _enabled(settings)
    assessment = _owned(session, assessment_id, parent.user_id)
    session.execute(delete(Assessment).where(Assessment.id == assessment.id))
    session.commit()
