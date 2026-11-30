"""HTTP adapter for tutor discovery, matching, placements, and lesson confirmation."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.core.auth import Principal, require_principal, require_role
from app.core.errors import ApiError
from app.db.models import (
    Availability,
    Lesson,
    MatchRequest,
    MatchResult,
    Placement,
    Subscription,
    TutorProfile,
    TutorSubject,
)
from app.db.session import get_session
from app.modules.matching.service import (
    ALGORITHM_VERSION,
    MatchCriteria,
    TutorCandidate,
    commission_window,
    rank_candidates,
    transition_placement,
)

router = APIRouter(prefix="/api/v1", tags=["matching"])
SessionDependency = Annotated[Session, Depends(get_session)]
PrincipalDependency = Annotated[Principal, Depends(require_principal)]
ParentDependency = Annotated[Principal, Depends(require_role("parent"))]
TutorDependency = Annotated[Principal, Depends(require_role("tutor"))]


class MatchRequestBody(BaseModel):
    """Parent matching criteria; assessment is optional and omitted by default."""

    curriculum_level_id: UUID
    subject_id: UUID
    budget_cents: int = Field(ge=1000, le=50_000)
    area: str | None = Field(default=None, max_length=80)
    teaching_mode: str | None = Field(default=None, pattern="^(online|in_person)$")
    slot_start: datetime | None = None
    slot_end: datetime | None = None
    assessment_id: UUID | None = None

    @model_validator(mode="after")
    def slot_is_complete(self) -> "MatchRequestBody":
        """Require a valid pair when schedule is supplied."""
        if (self.slot_start is None) != (self.slot_end is None):
            raise ValueError("slot_start and slot_end must be supplied together")
        if self.slot_start and self.slot_end and self.slot_end <= self.slot_start:
            raise ValueError("slot_end must be after slot_start")
        return self


class PlacementRequestBody(BaseModel):
    """Parent request for a tutor and proposed slot; rate is server-owned."""

    tutor_profile_id: UUID
    subject_id: UUID


class LessonRequestBody(BaseModel):
    """Bounded lesson slot requested by a placement parent."""

    scheduled_at: datetime
    scheduled_end_at: datetime

    @model_validator(mode="after")
    def valid_slot(self) -> "LessonRequestBody":
        """Reject empty or unreasonably long lesson intervals."""
        if self.scheduled_end_at <= self.scheduled_at:
            raise ValueError("scheduled_end_at must be after scheduled_at")
        if (self.scheduled_end_at - self.scheduled_at).total_seconds() > 4 * 3600:
            raise ValueError("Lesson duration cannot exceed four hours")
        return self


class TutorProfileUpdateBody(BaseModel):
    """Editable public fields; ownership, verification, and activity remain server-owned."""

    public_alias: str = Field(min_length=2, max_length=100)
    bio: str = Field(min_length=20, max_length=2000)
    qualifications: str = Field(min_length=2, max_length=1000)
    experience_years: int = Field(ge=0, le=80)
    rate_cents: int = Field(ge=0, le=1_000_000)
    teaching_mode: str = Field(pattern="^(online|in_person|hybrid)$")
    broad_area: str = Field(min_length=2, max_length=80)


class AvailabilityItemBody(BaseModel):
    """One future availability interval."""

    start_at: datetime
    end_at: datetime
    timezone: str = Field(default="Asia/Singapore", min_length=1, max_length=64)

    @model_validator(mode="after")
    def valid_interval(self) -> "AvailabilityItemBody":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        if self.start_at.tzinfo is None or self.end_at.tzinfo is None:
            raise ValueError("availability timestamps must include a timezone")
        return self


class AvailabilityUpdateBody(BaseModel):
    """Complete replacement of the current tutor's advertised intervals."""

    items: list[AvailabilityItemBody] = Field(max_length=100)


def _public_tutor(profile: TutorProfile) -> dict[str, object]:
    return {
        "id": profile.id,
        "public_alias": profile.public_alias,
        "bio": profile.bio,
        "qualifications": profile.qualifications,
        "verification_state": profile.verification_state,
        "experience_years": profile.experience_years,
        "rate_cents": profile.rate_cents,
        "currency": profile.currency,
        "teaching_mode": profile.teaching_mode,
        "broad_area": profile.broad_area,
    }


@router.get("/tutors")
def tutors(
    session: SessionDependency,
    curriculum_level_id: UUID | None = None,
    subject_id: UUID | None = None,
    max_rate_cents: int | None = Query(default=None, ge=0),
) -> dict[str, object]:
    """List active public tutor projections with optional indexed eligibility filters."""
    statement = select(TutorProfile).where(TutorProfile.is_active.is_(True))
    if curriculum_level_id or subject_id:
        statement = statement.join(TutorSubject)
        if curriculum_level_id:
            statement = statement.where(TutorSubject.curriculum_level_id == curriculum_level_id)
        if subject_id:
            statement = statement.where(TutorSubject.subject_id == subject_id)
    if max_rate_cents is not None:
        statement = statement.where(TutorProfile.rate_cents <= max_rate_cents)
    items = session.scalars(statement.distinct().order_by(TutorProfile.public_alias)).all()
    return {"items": [_public_tutor(item) for item in items]}


@router.get("/tutors/{tutor_id:uuid}")
def tutor_detail(tutor_id: UUID, session: SessionDependency) -> dict[str, object]:
    """Return one active public tutor without private identity/contact fields."""
    profile = session.get(TutorProfile, tutor_id)
    if profile is None or not profile.is_active:
        raise ApiError(404, "tutor_not_found", "Tutor not found")
    return _public_tutor(profile)


@router.patch("/tutors/me")
def update_tutor_profile(
    body: TutorProfileUpdateBody, session: SessionDependency, tutor: TutorDependency
) -> dict[str, object]:
    """Update only the authenticated tutor's public, user-editable profile fields."""
    profile = session.scalar(select(TutorProfile).where(TutorProfile.owner_id == tutor.user_id))
    if profile is None:
        raise ApiError(404, "tutor_profile_not_found", "Tutor profile not found")
    for field, value in body.model_dump().items():
        setattr(profile, field, value)
    session.commit()
    session.refresh(profile)
    return _public_tutor(profile)


@router.put("/tutors/me/availability")
def replace_availability(
    body: AvailabilityUpdateBody, session: SessionDependency, tutor: TutorDependency
) -> dict[str, object]:
    """Atomically replace the authenticated tutor's advertised availability."""
    profile = session.scalar(select(TutorProfile).where(TutorProfile.owner_id == tutor.user_id))
    if profile is None:
        raise ApiError(404, "tutor_profile_not_found", "Tutor profile not found")
    ordered = sorted(body.items, key=lambda item: item.start_at)
    for previous, current in zip(ordered, ordered[1:], strict=False):
        if previous.end_at > current.start_at:
            raise ApiError(422, "overlapping_availability", "Availability intervals overlap")
    session.execute(delete(Availability).where(Availability.tutor_profile_id == profile.id))
    rows = [Availability(tutor_profile_id=profile.id, **item.model_dump()) for item in ordered]
    session.add_all(rows)
    session.commit()
    return {
        "items": [
            {"id": row.id, **item.model_dump()} for row, item in zip(rows, ordered, strict=True)
        ]
    }


@router.post("/matches", status_code=201)
def create_match(
    body: MatchRequestBody, session: SessionDependency, parent: ParentDependency
) -> dict[str, object]:
    """Persist one explainable ranking after strict eligibility filtering."""
    subject_rows = session.execute(
        select(TutorProfile, TutorSubject)
        .join(TutorSubject, TutorSubject.tutor_profile_id == TutorProfile.id)
        .where(
            TutorProfile.is_active.is_(True),
            TutorSubject.curriculum_level_id == body.curriculum_level_id,
            TutorSubject.subject_id == body.subject_id,
        )
    ).all()
    now = datetime.now(UTC)
    candidates: list[TutorCandidate] = []
    for profile, _ in subject_rows:
        available = True
        if body.slot_start and body.slot_end:
            available = (
                session.scalar(
                    select(Availability.id).where(
                        Availability.tutor_profile_id == profile.id,
                        Availability.start_at <= body.slot_start,
                        Availability.end_at >= body.slot_end,
                    )
                )
                is not None
            )
        plus = (
            session.scalar(
                select(Subscription.id).where(
                    Subscription.user_id == profile.owner_id,
                    Subscription.status == "active",
                    Subscription.period_end > now,
                )
            )
            is not None
        )
        candidates.append(
            TutorCandidate(
                profile_id=profile.id,
                owner_id=profile.owner_id,
                alias=profile.public_alias,
                rate_cents=profile.rate_cents,
                experience_years=profile.experience_years,
                verification_state=profile.verification_state,
                teaching_mode=profile.teaching_mode,
                broad_area=profile.broad_area,
                supports_subject=True,
                slot_available=available,
                plus_active=plus,
            )
        )
    criteria = MatchCriteria(
        curriculum_level_id=body.curriculum_level_id,
        subject_id=body.subject_id,
        budget_cents=body.budget_cents,
        area=body.area,
        teaching_mode=body.teaching_mode,
        slot_start=body.slot_start,
        slot_end=body.slot_end,
    )
    ranked = rank_candidates(criteria, candidates)
    request = MatchRequest(
        parent_id=parent.user_id,
        curriculum_level_id=body.curriculum_level_id,
        subject_id=body.subject_id,
        budget_cents=body.budget_cents,
        requirements=body.model_dump(mode="json"),
        assessment_id=body.assessment_id,
    )
    session.add(request)
    session.flush()
    for item in ranked:
        session.add(
            MatchResult(
                match_request_id=request.id,
                tutor_profile_id=item.candidate.profile_id,
                compatibility_score=item.compatibility_score,
                priority_boost=item.priority_boost,
                ranking_score=item.ranking_score,
                reasons=list(item.reasons),
                algorithm_version=ALGORITHM_VERSION,
            )
        )
    session.commit()
    return {"id": request.id, "results": [_match_projection(item) for item in ranked]}


def _match_projection(item) -> dict[str, object]:
    return {
        "tutor_id": item.candidate.profile_id,
        "public_alias": item.candidate.alias,
        "rate_cents": item.candidate.rate_cents,
        "compatibility_score": item.compatibility_score,
        "priority_boost": item.priority_boost,
        "ranking_score": item.ranking_score,
        "priority_disclosed": item.priority_boost > 0,
        "reasons": list(item.reasons),
    }


@router.get("/matches/{request_id}")
def match_detail(
    request_id: UUID, session: SessionDependency, parent: ParentDependency
) -> dict[str, object]:
    """Return persisted match results only to the parent who created them."""
    request = session.get(MatchRequest, request_id)
    if request is None or request.parent_id != parent.user_id:
        raise ApiError(404, "match_not_found", "Match request not found")
    rows = session.execute(
        select(MatchResult, TutorProfile)
        .join(TutorProfile, TutorProfile.id == MatchResult.tutor_profile_id)
        .where(MatchResult.match_request_id == request.id)
        .order_by(MatchResult.ranking_score.desc(), MatchResult.tutor_profile_id)
    ).all()
    return {
        "id": request.id,
        "results": [
            {
                "tutor_id": result.tutor_profile_id,
                "public_alias": profile.public_alias,
                "compatibility_score": result.compatibility_score,
                "priority_boost": result.priority_boost,
                "ranking_score": result.ranking_score,
                "priority_disclosed": result.priority_boost > 0,
                "reasons": result.reasons,
            }
            for result, profile in rows
        ],
    }


@router.post("/placements", status_code=201)
def create_placement(
    body: PlacementRequestBody, session: SessionDependency, parent: ParentDependency
) -> dict[str, object]:
    """Create a parent-owned request using server-owned tutor rate and frozen policy."""
    profile = session.get(TutorProfile, body.tutor_profile_id)
    support = session.scalar(
        select(TutorSubject.id).where(
            TutorSubject.tutor_profile_id == body.tutor_profile_id,
            TutorSubject.subject_id == body.subject_id,
        )
    )
    if profile is None or not profile.is_active or support is None:
        raise ApiError(422, "ineligible_tutor", "Tutor does not support this subject")
    placement = Placement(
        parent_id=parent.user_id,
        tutor_id=profile.owner_id,
        subject_id=body.subject_id,
        status="requested",
        agreed_rate_cents=profile.rate_cents,
        commission_bps=2500,
        commission_window_days=28,
    )
    session.add(placement)
    session.commit()
    return {
        "id": placement.id,
        "status": placement.status,
        "agreed_rate_cents": placement.agreed_rate_cents,
    }


def _placement_for_tutor(session: Session, placement_id: UUID, tutor: Principal) -> Placement:
    placement = session.get(Placement, placement_id)
    if placement is None or placement.tutor_id != tutor.user_id:
        raise ApiError(404, "placement_not_found", "Placement not found")
    return placement


@router.post("/placements/{placement_id}/accept")
def accept_placement(
    placement_id: UUID, session: SessionDependency, tutor: TutorDependency
) -> dict[str, object]:
    """Allow only the requested tutor to accept a pending placement."""
    placement = _placement_for_tutor(session, placement_id, tutor)
    placement.status = transition_placement(placement.status, "accept")
    session.commit()
    return {"id": placement.id, "status": placement.status}


@router.post("/placements/{placement_id}/decline")
def decline_placement(
    placement_id: UUID, session: SessionDependency, tutor: TutorDependency
) -> dict[str, object]:
    """Allow only the requested tutor to decline a pending placement."""
    placement = _placement_for_tutor(session, placement_id, tutor)
    placement.status = transition_placement(placement.status, "decline")
    session.commit()
    return {"id": placement.id, "status": placement.status}


@router.post("/placements/{placement_id}/end")
def end_placement(
    placement_id: UUID, session: SessionDependency, principal: PrincipalDependency
) -> dict[str, object]:
    """Allow either participant to end an accepted or active placement."""
    placement = session.scalar(
        select(Placement).where(Placement.id == placement_id).with_for_update()
    )
    if placement is None or principal.user_id not in {placement.parent_id, placement.tutor_id}:
        raise ApiError(404, "placement_not_found", "Placement not found")
    placement.status = transition_placement(placement.status, "end")
    session.commit()
    return {"id": placement.id, "status": placement.status}


@router.get("/placements/me")
def my_placements(session: SessionDependency, principal: PrincipalDependency) -> dict[str, object]:
    """Return placements where the current account is the parent or tutor."""
    items = session.scalars(
        select(Placement)
        .where(
            or_(Placement.parent_id == principal.user_id, Placement.tutor_id == principal.user_id)
        )
        .order_by(Placement.created_at.desc())
    ).all()
    return {
        "items": [
            {
                "id": item.id,
                "status": item.status,
                "agreed_rate_cents": item.agreed_rate_cents,
                "commission_start_at": item.commission_start_at,
                "commission_end_at": item.commission_end_at,
            }
            for item in items
        ]
    }


@router.post("/placements/{placement_id}/lessons", status_code=201)
def create_lesson(
    placement_id: UUID,
    body: LessonRequestBody,
    session: SessionDependency,
    parent: ParentDependency,
) -> dict[str, object]:
    """Schedule one lesson with a transactionally checked tutor interval."""
    placement = session.scalar(
        select(Placement).where(Placement.id == placement_id).with_for_update()
    )
    if placement is None or placement.parent_id != parent.user_id:
        raise ApiError(404, "placement_not_found", "Placement not found")
    if placement.status not in {"accepted", "active"}:
        raise ApiError(409, "invalid_transition", "Placement must be accepted before scheduling")
    overlap = session.scalar(
        select(Lesson.id)
        .where(
            Lesson.tutor_id == placement.tutor_id,
            Lesson.status.in_(("scheduled", "completed")),
            Lesson.scheduled_at < body.scheduled_end_at,
            Lesson.scheduled_end_at > body.scheduled_at,
        )
        .with_for_update()
    )
    if overlap:
        raise ApiError(409, "slot_unavailable", "That tutor already has a lesson in this interval")
    lesson = Lesson(
        placement_id=placement.id,
        tutor_id=placement.tutor_id,
        scheduled_at=body.scheduled_at,
        scheduled_end_at=body.scheduled_end_at,
        status="scheduled",
        agreed_amount_cents=placement.agreed_rate_cents,
        payment_state="unpaid",
        completion_confirmed_by_parent=False,
        completion_confirmed_by_tutor=False,
    )
    session.add(lesson)
    session.commit()
    return {"id": lesson.id, "status": lesson.status}


@router.post("/lessons/{lesson_id}/complete")
def confirm_lesson_complete(
    lesson_id: UUID, session: SessionDependency, principal: PrincipalDependency
) -> dict[str, object]:
    """Record participant confirmation and complete only after both parties agree."""
    lesson = session.scalar(select(Lesson).where(Lesson.id == lesson_id).with_for_update())
    if lesson is None:
        raise ApiError(404, "lesson_not_found", "Lesson not found")
    placement = session.get(Placement, lesson.placement_id)
    if placement is None or principal.user_id not in {placement.parent_id, placement.tutor_id}:
        raise ApiError(404, "lesson_not_found", "Lesson not found")
    if lesson.status != "scheduled":
        raise ApiError(409, "invalid_transition", "Only a scheduled lesson can be confirmed")
    if principal.user_id == placement.parent_id:
        lesson.completion_confirmed_by_parent = True
    if principal.user_id == placement.tutor_id:
        lesson.completion_confirmed_by_tutor = True
    if lesson.completion_confirmed_by_parent and lesson.completion_confirmed_by_tutor:
        lesson.status = "completed"
        lesson.service_at = lesson.scheduled_at
        if placement.commission_start_at is None:
            start, end = commission_window(lesson.service_at)
            placement.commission_start_at = start
            placement.commission_end_at = end
        if placement.status == "accepted":
            placement.status = transition_placement(placement.status, "activate")
    session.commit()
    return {
        "id": lesson.id,
        "status": lesson.status,
        "parent_confirmed": lesson.completion_confirmed_by_parent,
        "tutor_confirmed": lesson.completion_confirmed_by_tutor,
    }
