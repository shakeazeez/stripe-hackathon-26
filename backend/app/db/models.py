"""Shared relational schema for TutorMatch's modular monolith."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDTimestampMixin


class User(UUIDTimestampMixin, Base):
    """Application account linked to an external authentication subject."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('parent','tutor','admin')", name="role_valid"),)
    auth_subject: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class StudentProfile(UUIDTimestampMixin, Base):
    """Minimal parent-owned learner profile with no direct child contact data."""

    __tablename__ = "student_profiles"
    parent_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    alias: Mapped[str] = mapped_column(String(80), nullable=False)
    curriculum_level_id: Mapped[UUID] = mapped_column(ForeignKey("curriculum_levels.id"))


class Subject(UUIDTimestampMixin, Base):
    """Stable curriculum subject catalogue entry."""

    __tablename__ = "subjects"
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class CurriculumLevel(UUIDTimestampMixin, Base):
    """Versioned level/subject-band combination valid for a syllabus year."""

    __tablename__ = "curriculum_levels"
    __table_args__ = (
        UniqueConstraint("stage", "year", "subject_band", "syllabus_version"),
        CheckConstraint("stage IN ('primary','secondary')", name="stage_valid"),
    )
    stage: Mapped[str] = mapped_column(String(16), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    subject_band: Mapped[str] = mapped_column(String(16), nullable=False, default="standard")
    syllabus_version: Mapped[str] = mapped_column(String(40), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)


class Topic(UUIDTimestampMixin, Base):
    """Subject topic valid for one curriculum level and syllabus version."""

    __tablename__ = "topics"
    __table_args__ = (UniqueConstraint("curriculum_level_id", "subject_id", "code"),)
    curriculum_level_id: Mapped[UUID] = mapped_column(
        ForeignKey("curriculum_levels.id"), index=True
    )
    subject_id: Mapped[UUID] = mapped_column(ForeignKey("subjects.id"), index=True)
    code: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)


class TutorProfile(UUIDTimestampMixin, Base):
    """Public-safe tutor profile; private identity/contact fields live outside this projection."""

    __tablename__ = "tutor_profiles"
    __table_args__ = (
        CheckConstraint("rate_cents >= 0", name="rate_nonnegative"),
        CheckConstraint(
            "verification_state IN ('self_reported','pending','verified')",
            name="verification_valid",
        ),
    )
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    public_alias: Mapped[str] = mapped_column(String(100), nullable=False)
    bio: Mapped[str] = mapped_column(Text, nullable=False)
    qualifications: Mapped[str] = mapped_column(Text, nullable=False)
    verification_state: Mapped[str] = mapped_column(
        String(20), nullable=False, default="self_reported"
    )
    experience_years: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rate_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="SGD")
    teaching_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    stripe_account_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    broad_area: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)


class TutorSubject(UUIDTimestampMixin, Base):
    """Tutor expertise for one supported level and subject."""

    __tablename__ = "tutor_subjects"
    __table_args__ = (UniqueConstraint("tutor_profile_id", "curriculum_level_id", "subject_id"),)
    tutor_profile_id: Mapped[UUID] = mapped_column(
        ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True
    )
    curriculum_level_id: Mapped[UUID] = mapped_column(
        ForeignKey("curriculum_levels.id"), index=True
    )
    subject_id: Mapped[UUID] = mapped_column(ForeignKey("subjects.id"), index=True)
    expertise_topic_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)


class Availability(UUIDTimestampMixin, Base):
    """Tutor interval; PostgreSQL policy prevents confirmed booking overlaps."""

    __tablename__ = "availability"
    __table_args__ = (CheckConstraint("end_at > start_at", name="end_after_start"),)
    tutor_profile_id: Mapped[UUID] = mapped_column(
        ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Singapore")


class Paper(UUIDTimestampMixin, Base):
    """Rights-tracked source paper metadata with a private object key."""

    __tablename__ = "papers"
    __table_args__ = (
        CheckConstraint(
            "rights_status IN ('original','authorised','restricted')", name="rights_valid"
        ),
    )
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    school_label: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    exam_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    curriculum_level_id: Mapped[UUID] = mapped_column(
        ForeignKey("curriculum_levels.id"), index=True
    )
    subject_id: Mapped[UUID] = mapped_column(ForeignKey("subjects.id"), index=True)
    rights_status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    attribution: Mapped[str] = mapped_column(Text, nullable=False)
    object_key: Mapped[str | None] = mapped_column(String(500))
    checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Question(UUIDTimestampMixin, Base):
    """Immutable reviewed question version used by worksheet snapshots."""

    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("stable_key", "version"),
        CheckConstraint("difficulty BETWEEN 1 AND 5", name="difficulty_valid"),
        CheckConstraint("marks > 0", name="marks_positive"),
        CheckConstraint("review_state IN ('draft','reviewed','retired')", name="review_valid"),
        CheckConstraint(
            "rights_status IN ('original','authorised','restricted')", name="rights_valid"
        ),
    )
    stable_key: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    paper_id: Mapped[UUID | None] = mapped_column(ForeignKey("papers.id"), index=True)
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    marks: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    solution: Mapped[str] = mapped_column(Text, nullable=False)
    diagram_refs: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    rights_status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    review_state: Mapped[str] = mapped_column(String(16), nullable=False, index=True)


class QuestionTopic(Base):
    """Question/topic association with exactly one intended primary topic per question."""

    __tablename__ = "question_topics"
    question_id: Mapped[UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Worksheet(UUIDTimestampMixin, Base):
    """Owner-scoped immutable question-version selection and generated artifact state."""

    __tablename__ = "worksheets"
    __table_args__ = (
        CheckConstraint("status IN ('pending','ready','failed')", name="status_valid"),
    )
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    configuration: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    question_snapshots: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False)
    object_key: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)


class Subscription(UUIDTimestampMixin, Base):
    """Server-authoritative paid resource and tutor-priority entitlement."""

    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('inactive','active','past_due','cancelled')", name="status_valid"
        ),
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_customer_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    provider_subscription_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Assessment(UUIDTimestampMixin, Base):
    """Optional parent-owned diagnostic attempt; never a matching gate."""

    __tablename__ = "assessments"
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    student_profile_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="SET NULL")
    )
    question_snapshots: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False)
    topic_scores: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssessmentAnswer(UUIDTimestampMixin, Base):
    """Deterministically graded answer against an immutable question snapshot."""

    __tablename__ = "assessment_answers"
    __table_args__ = (UniqueConstraint("assessment_id", "question_id", "question_version"),)
    assessment_id: Mapped[UUID] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[UUID] = mapped_column(ForeignKey("questions.id"))
    question_version: Mapped[int] = mapped_column(Integer, nullable=False)
    submitted_answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)


class MatchRequest(UUIDTimestampMixin, Base):
    """Parent-owned tutor requirements; assessment reference is optional."""

    __tablename__ = "match_requests"
    parent_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    curriculum_level_id: Mapped[UUID] = mapped_column(
        ForeignKey("curriculum_levels.id"), index=True
    )
    subject_id: Mapped[UUID] = mapped_column(ForeignKey("subjects.id"), index=True)
    budget_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    requirements: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    assessment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="SET NULL")
    )


class MatchResult(UUIDTimestampMixin, Base):
    """Persisted explainable compatibility and separately disclosed subscription boost."""

    __tablename__ = "match_results"
    __table_args__ = (UniqueConstraint("match_request_id", "tutor_profile_id"),)
    match_request_id: Mapped[UUID] = mapped_column(
        ForeignKey("match_requests.id", ondelete="CASCADE"), index=True
    )
    tutor_profile_id: Mapped[UUID] = mapped_column(ForeignKey("tutor_profiles.id"), index=True)
    compatibility_score: Mapped[int] = mapped_column(Integer, nullable=False)
    priority_boost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ranking_score: Mapped[int] = mapped_column(Integer, nullable=False)
    reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(40), nullable=False)


class Placement(UUIDTimestampMixin, Base):
    """Parent/tutor agreement with a frozen rate and commission policy snapshot."""

    __tablename__ = "placements"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested','accepted','active','ended','cancelled','declined')",
            name="status_valid",
        ),
        CheckConstraint("agreed_rate_cents >= 0", name="rate_nonnegative"),
    )
    parent_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    tutor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    subject_id: Mapped[UUID] = mapped_column(ForeignKey("subjects.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    agreed_rate_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="SGD")
    commission_bps: Mapped[int] = mapped_column(Integer, nullable=False, default=2500)
    commission_window_days: Mapped[int] = mapped_column(Integer, nullable=False, default=28)
    commission_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    commission_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Lesson(UUIDTimestampMixin, Base):
    """Placement service instance with independent lesson and payment states."""

    __tablename__ = "lessons"
    __table_args__ = (
        CheckConstraint("status IN ('scheduled','completed','cancelled')", name="status_valid"),
        CheckConstraint(
            "payment_state IN ('unpaid','pending','paid','refunded','partially_refunded')",
            name="payment_valid",
        ),
        CheckConstraint("agreed_amount_cents >= 0", name="amount_nonnegative"),
    )
    placement_id: Mapped[UUID] = mapped_column(
        ForeignKey("placements.id", ondelete="CASCADE"), index=True
    )
    tutor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    scheduled_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    service_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    agreed_amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_state: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    checkout_session_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    completion_confirmed_by_parent: Mapped[bool] = mapped_column(Boolean, default=False)
    completion_confirmed_by_tutor: Mapped[bool] = mapped_column(Boolean, default=False)


class PaymentLedger(UUIDTimestampMixin, Base):
    """Append-only settlement allocation or refund adjustment."""

    __tablename__ = "payment_ledger"
    __table_args__ = (
        UniqueConstraint("provider", "provider_payment_id", "entry_type", "sequence"),
        CheckConstraint("entry_type IN ('charge','refund')", name="entry_type_valid"),
    )
    lesson_id: Mapped[UUID] = mapped_column(ForeignKey("lessons.id"), index=True)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_payment_id: Mapped[str] = mapped_column(String(255), nullable=False)
    entry_type: Mapped[str] = mapped_column(String(16), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gross_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    commission_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    tutor_share_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="SGD")


class WebhookEvent(UUIDTimestampMixin, Base):
    """Provider event inbox for atomic replay protection."""

    __tablename__ = "webhook_events"
    __table_args__ = (UniqueConstraint("provider", "provider_event_id"),)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    safe_summary: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)


Index("ix_papers_filter", Paper.curriculum_level_id, Paper.subject_id, Paper.rights_status)
Index("ix_questions_selection", Question.difficulty, Question.review_state, Question.rights_status)
Index("ix_placements_participants", Placement.parent_id, Placement.tutor_id, Placement.status)
Index("ix_lessons_placement_service", Lesson.placement_id, Lesson.service_at)
