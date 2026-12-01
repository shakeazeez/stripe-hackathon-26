"""HTTP adapter for curriculum, papers, worksheets, and private downloads."""

from datetime import UTC, datetime
from io import BytesIO
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import Principal, require_principal
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.core.storage import artifact_storage
from app.db.models import CurriculumLevel, Paper, QuestionTopic, Subject, Topic, Worksheet
from app.db.session import get_session
from app.modules.resources.service import (
    WorksheetConfiguration,
    create_download_token,
    has_active_entitlement,
    parse_download_token,
    question_snapshot,
    render_worksheet_pdf,
    select_questions,
)

router = APIRouter(prefix="/api/v1", tags=["resources"])
SessionDependency = Annotated[Session, Depends(get_session)]
PrincipalDependency = Annotated[Principal, Depends(require_principal)]
SettingsDependency = Annotated[Settings, Depends(get_settings)]


class WorksheetRequest(BaseModel):
    """Bounded worksheet-generation HTTP request."""

    curriculum_level_id: UUID
    subject_id: UUID
    topic_ids: list[UUID] = Field(min_length=1, max_length=5)
    difficulty: int = Field(ge=1, le=5)
    question_count: int = Field(ge=1, le=20)
    include_answers: bool = True
    include_solutions: bool = True


def _curriculum_exists(session: Session, level_id: UUID, subject_id: UUID) -> bool:
    return (
        session.scalar(
            select(Topic.id).where(
                Topic.curriculum_level_id == level_id,
                Topic.subject_id == subject_id,
            )
        )
        is not None
    )


@router.get("/curriculum")
def curriculum(session: SessionDependency) -> dict[str, object]:
    """Return all target levels and subjects plus honest reviewed coverage counts."""
    levels = session.scalars(
        select(CurriculumLevel).order_by(
            CurriculumLevel.stage, CurriculumLevel.year, CurriculumLevel.subject_band
        )
    ).all()
    subjects = session.scalars(
        select(Subject).where(Subject.is_active.is_(True)).order_by(Subject.name)
    ).all()
    coverage = session.execute(
        select(Topic.curriculum_level_id, Topic.subject_id, func.count(QuestionTopic.question_id))
        .outerjoin(QuestionTopic, QuestionTopic.topic_id == Topic.id)
        .group_by(Topic.curriculum_level_id, Topic.subject_id)
    ).all()
    return {
        "levels": [
            {
                "id": level.id,
                "stage": level.stage,
                "year": level.year,
                "band": level.subject_band,
                "label": level.label,
                "syllabus_version": level.syllabus_version,
            }
            for level in levels
        ],
        "subjects": [
            {"id": subject.id, "code": subject.code, "name": subject.name} for subject in subjects
        ],
        "coverage": [
            {"curriculum_level_id": row[0], "subject_id": row[1], "question_count": row[2]}
            for row in coverage
        ],
        "coverage_note": (
            "Representative original demo content only; combinations with zero are not yet covered."
        ),
    }


@router.get("/topics")
def topics(
    session: SessionDependency,
    curriculum_level_id: Annotated[UUID, Query()],
    subject_id: Annotated[UUID, Query()],
) -> dict[str, object]:
    """Return valid topics for a level/subject combination."""
    rows = session.execute(
        select(Topic, func.count(QuestionTopic.question_id))
        .outerjoin(QuestionTopic, QuestionTopic.topic_id == Topic.id)
        .where(
            Topic.curriculum_level_id == curriculum_level_id,
            Topic.subject_id == subject_id,
        )
        .group_by(Topic.id)
        .order_by(Topic.name)
    ).all()
    if not rows:
        raise ApiError(
            422, "unsupported_curriculum", "No topics are available for that level and subject"
        )
    return {
        "items": [
            {"id": item.id, "code": item.code, "name": item.name, "question_count": count}
            for item, count in rows
        ]
    }


@router.get("/papers")
def papers(
    session: SessionDependency,
    curriculum_level_id: UUID | None = None,
    subject_id: UUID | None = None,
    year: int | None = Query(default=None, ge=2000, le=2100),
    exam_type: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
) -> dict[str, object]:
    """Filter public paper metadata while excluding every restricted record."""
    filters = [Paper.rights_status.in_(("original", "authorised"))]
    if curriculum_level_id:
        filters.append(Paper.curriculum_level_id == curriculum_level_id)
    if subject_id:
        filters.append(Paper.subject_id == subject_id)
    if year:
        filters.append(Paper.year == year)
    if exam_type:
        filters.append(Paper.exam_type == exam_type)
    total = session.scalar(select(func.count()).select_from(Paper).where(*filters)) or 0
    items = session.scalars(
        select(Paper)
        .where(*filters)
        .order_by(Paper.year.desc(), Paper.school_label)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": item.id,
                "source": item.source,
                "year": item.year,
                "school_label": item.school_label,
                "exam_type": item.exam_type,
                "rights_status": item.rights_status,
                "attribution": item.attribution,
                "is_sample": item.is_sample,
            }
            for item in items
        ],
        "pagination": {"page": page, "page_size": page_size, "total": total},
    }


@router.get("/papers/{paper_id}")
def paper_detail(paper_id: UUID, session: SessionDependency) -> dict[str, object]:
    """Return a rights-safe paper projection without its private object key."""
    paper = session.get(Paper, paper_id)
    if paper is None or paper.rights_status == "restricted":
        raise ApiError(404, "paper_not_found", "Paper not found")
    return {
        "id": paper.id,
        "source": paper.source,
        "year": paper.year,
        "school_label": paper.school_label,
        "exam_type": paper.exam_type,
        "attribution": paper.attribution,
        "is_sample": paper.is_sample,
    }


@router.post("/papers/{paper_id}/download")
def paper_download(
    paper_id: UUID,
    session: SessionDependency,
    principal: PrincipalDependency,
    settings: SettingsDependency,
) -> dict[str, str]:
    """Issue a short-lived link only for samples or entitled accounts."""
    paper = session.get(Paper, paper_id)
    if paper is None or paper.rights_status == "restricted" or not paper.object_key:
        raise ApiError(404, "paper_not_found", "Paper not found")
    if not paper.is_sample and not has_active_entitlement(
        session, principal.user_id, datetime.now(UTC)
    ):
        raise ApiError(
            403, "subscription_required", "TutorMatch Plus is required for this download"
        )
    token = create_download_token(
        kind="paper", object_id=paper.id, user_id=principal.user_id, settings=settings
    )
    return {"download_url": f"/api/v1/downloads/{token}", "expires_in_seconds": "120"}


@router.post("/worksheets", status_code=201)
def create_worksheet(
    request: WorksheetRequest,
    session: SessionDependency,
    principal: PrincipalDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    """Create and synchronously render a deterministic owner-scoped worksheet."""
    if not has_active_entitlement(session, principal.user_id, datetime.now(UTC)):
        raise ApiError(
            403, "subscription_required", "TutorMatch Plus is required to build worksheets"
        )
    if not _curriculum_exists(session, request.curriculum_level_id, request.subject_id):
        raise ApiError(
            422, "unsupported_curriculum", "That level and subject combination is unavailable"
        )
    valid_topic_count = session.scalar(
        select(func.count())
        .select_from(Topic)
        .where(
            Topic.id.in_(request.topic_ids),
            Topic.curriculum_level_id == request.curriculum_level_id,
            Topic.subject_id == request.subject_id,
        )
    )
    if valid_topic_count != len(set(request.topic_ids)):
        raise ApiError(
            422, "invalid_topics", "Every topic must belong to the selected level and subject"
        )
    configuration = WorksheetConfiguration(
        curriculum_level_id=request.curriculum_level_id,
        subject_id=request.subject_id,
        topic_ids=tuple(sorted(set(request.topic_ids), key=str)),
        difficulty=request.difficulty,
        question_count=request.question_count,
        include_answers=request.include_answers,
        include_solutions=request.include_solutions,
    )
    selected = select_questions(session, principal.user_id, configuration)
    worksheet = Worksheet(
        owner_id=principal.user_id,
        configuration=request.model_dump(mode="json"),
        question_snapshots=[question_snapshot(question) for question in selected],
        status="pending",
    )
    session.add(worksheet)
    session.flush()
    object_key = f"worksheets/{worksheet.id}.pdf"
    output = BytesIO()
    render_worksheet_pdf(worksheet, output)
    artifact_storage(settings).put(object_key, output.getvalue())
    worksheet.object_key = object_key
    worksheet.status = "ready"
    session.commit()
    token = create_download_token(
        kind="worksheet", object_id=worksheet.id, user_id=principal.user_id, settings=settings
    )
    return {
        "id": worksheet.id,
        "status": worksheet.status,
        "question_count": len(selected),
        "download_url": f"/api/v1/downloads/{token}",
        "expires_in_seconds": "120",
    }


@router.get("/worksheets/{worksheet_id}")
def worksheet_detail(
    worksheet_id: UUID, session: SessionDependency, principal: PrincipalDependency
) -> dict[str, object]:
    """Return only the current owner's worksheet metadata and question prompts."""
    worksheet = session.get(Worksheet, worksheet_id)
    if worksheet is None or worksheet.owner_id != principal.user_id:
        raise ApiError(404, "worksheet_not_found", "Worksheet not found")
    prompts = [
        {"content": item["content"], "marks": item["marks"]}
        for item in worksheet.question_snapshots
    ]
    return {
        "id": worksheet.id,
        "status": worksheet.status,
        "configuration": worksheet.configuration,
        "questions": prompts,
    }


@router.post("/worksheets/{worksheet_id}/download")
def worksheet_download(
    worksheet_id: UUID,
    session: SessionDependency,
    principal: PrincipalDependency,
    settings: SettingsDependency,
) -> dict[str, str]:
    """Issue a short-lived owner-scoped worksheet link after rechecking entitlement."""
    worksheet = session.get(Worksheet, worksheet_id)
    if worksheet is None or worksheet.owner_id != principal.user_id:
        raise ApiError(404, "worksheet_not_found", "Worksheet not found")
    if not has_active_entitlement(session, principal.user_id, datetime.now(UTC)):
        raise ApiError(
            403, "subscription_required", "TutorMatch Plus is required for this download"
        )
    token = create_download_token(
        kind="worksheet", object_id=worksheet.id, user_id=principal.user_id, settings=settings
    )
    return {"download_url": f"/api/v1/downloads/{token}", "expires_in_seconds": "120"}


@router.get("/downloads/{token}", include_in_schema=False)
def signed_download(
    token: str, session: SessionDependency, settings: SettingsDependency
) -> Response:
    """Resolve an authenticated short-lived token without revealing permanent object paths."""
    payload = parse_download_token(token, settings)
    if payload["kind"] == "worksheet":
        worksheet = session.get(Worksheet, UUID(payload["object_id"]))
        if (
            worksheet is None
            or str(worksheet.owner_id) != payload["user_id"]
            or not worksheet.object_key
        ):
            raise ApiError(404, "download_not_found", "Download not found")
        return Response(
            artifact_storage(settings).get(worksheet.object_key),
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="TutorMatch-practice-paper.pdf"',
                "Cache-Control": "private, no-store",
            },
        )
    if payload["kind"] == "paper":
        paper = session.get(Paper, UUID(payload["object_id"]))
        if paper is None or paper.rights_status == "restricted" or not paper.object_key:
            raise ApiError(404, "download_not_found", "Download not found")
        return Response(
            artifact_storage(settings).get(paper.object_key),
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="TutorMatch-sample-paper.pdf"',
                "Cache-Control": "private, no-store",
            },
        )
    raise ApiError(404, "download_not_found", "Download not found")
