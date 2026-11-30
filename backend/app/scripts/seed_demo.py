"""Idempotently seed fictional curriculum, users, papers, tutors, and questions."""

import argparse
from datetime import UTC, datetime, timedelta
from io import BytesIO
from uuid import UUID, uuid5

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import DEMO_NAMESPACE
from app.core.config import get_settings
from app.core.storage import artifact_storage
from app.db.base import Base
from app.db.models import (
    Availability,
    CurriculumLevel,
    Paper,
    Question,
    QuestionTopic,
    Subject,
    Subscription,
    Topic,
    TutorProfile,
    TutorSubject,
    User,
)
from app.db.session import SessionFactory, engine

DATA_NAMESPACE = UUID("d8124599-edde-48af-aa42-f2169856b489")


def stable_id(name: str) -> UUID:
    """Return a deterministic identifier for repeatable seeds and browser fixtures."""
    return uuid5(DATA_NAMESPACE, name)


def sample_pdf_bytes() -> bytes:
    """Return the original demo sample as an in-memory PDF for any storage backend."""
    output = BytesIO()
    canvas = Canvas(output, pagesize=A4)
    canvas.setTitle("TutorMatch original demo sample")
    canvas.setFont("Helvetica-Bold", 18)
    canvas.drawString(72, 770, "Primary 5 Mathematics - original demo sample")
    canvas.setFont("Helvetica", 11)
    canvas.drawString(72, 730, "1. Calculate 3/4 of 28. [2]")
    canvas.drawString(72, 680, "Answer: 21")
    canvas.drawString(
        72, 630, "Fictional original content for TutorMatch AI. No school affiliation."
    )
    canvas.save()
    return output.getvalue()


def seed_artifacts() -> None:
    """Idempotently provision the private bucket/directory and original sample PDF."""
    storage = artifact_storage(get_settings())
    storage.ensure_bucket()
    storage.put("papers/p5-math-demo.pdf", sample_pdf_bytes())


def seed_demo(session: Session) -> None:
    """Insert representative content without claiming complete curriculum coverage."""
    if session.scalar(select(User.id).where(User.auth_subject == "demo:parent")):
        seed_artifacts()
        return
    users = [
        User(
            id=uuid5(DEMO_NAMESPACE, "parent"),
            auth_subject="demo:parent",
            role="parent",
            display_name="Mei's family",
        ),
        User(
            id=uuid5(DEMO_NAMESPACE, "parent-b"),
            auth_subject="demo:parent-b",
            role="parent",
            display_name="Daniel's family",
        ),
        User(
            id=uuid5(DEMO_NAMESPACE, "tutor"),
            auth_subject="demo:tutor",
            role="tutor",
            display_name="Aisha Rahman",
        ),
        User(
            id=uuid5(DEMO_NAMESPACE, "tutor-jun"),
            auth_subject="demo:tutor-jun",
            role="tutor",
            display_name="Jun Liang",
        ),
        User(
            id=uuid5(DEMO_NAMESPACE, "tutor-nadia"),
            auth_subject="demo:tutor-nadia",
            role="tutor",
            display_name="Nadia Pillai",
        ),
        User(
            id=uuid5(DEMO_NAMESPACE, "admin"),
            auth_subject="demo:admin",
            role="admin",
            display_name="Demo administrator",
        ),
    ]
    session.add_all(users)
    levels: list[CurriculumLevel] = []
    for year in range(1, 7):
        levels.append(
            CurriculumLevel(
                id=stable_id(f"primary-{year}-standard"),
                stage="primary",
                year=year,
                subject_band="standard",
                syllabus_version="2026-demo",
                label=f"Primary {year}",
            )
        )
    for year in range(1, 6):
        for band in ("G1", "G2", "G3"):
            levels.append(
                CurriculumLevel(
                    id=stable_id(f"secondary-{year}-{band}"),
                    stage="secondary",
                    year=year,
                    subject_band=band,
                    syllabus_version="2026-demo",
                    label=f"Secondary {year} {band}",
                )
            )
    session.add_all(levels)
    subjects = [
        Subject(id=stable_id("subject-math"), code="MATH", name="Mathematics"),
        Subject(id=stable_id("subject-english"), code="ENGLISH", name="English Language"),
        Subject(id=stable_id("subject-science"), code="SCIENCE", name="Science"),
        Subject(id=stable_id("subject-mtl"), code="MTL", name="Mother Tongue Languages"),
    ]
    session.add_all(subjects)
    # Explicitly establish parent rows before FK-heavy seed records. SQLAlchemy has no ORM
    # relationships here to infer a unit-of-work dependency order from explicit UUID values.
    session.flush()
    p5 = stable_id("primary-5-standard")
    math = stable_id("subject-math")
    fractions = Topic(
        id=stable_id("p5-math-fractions"),
        curriculum_level_id=p5,
        subject_id=math,
        code="FRACTIONS",
        name="Fractions",
    )
    area = Topic(
        id=stable_id("p5-math-area"),
        curriculum_level_id=p5,
        subject_id=math,
        code="AREA",
        name="Area and perimeter",
    )
    session.add_all([fractions, area])
    session.flush()
    tutor_rows = [
        (
            "tutor",
            "Aisha R.",
            "Patient mathematics tutor who uses worked examples and retrieval practice.",
            "BSc Mathematics (self-reported); identity and qualification reviewed for demo.",
            "verified",
            4,
            4500,
            "both",
            "Bishan",
        ),
        (
            "tutor-jun",
            "Jun Liang",
            "Structured online lessons with short checks for understanding.",
            "Undergraduate engineering student (self-reported).",
            "self_reported",
            3,
            4000,
            "online",
            "Central",
        ),
        (
            "tutor-nadia",
            "Nadia P.",
            "Exam-focused coaching with clear weekly practice plans.",
            "Former teaching assistant (self-reported).",
            "self_reported",
            5,
            6000,
            "in_person",
            "Toa Payoh",
        ),
    ]
    slot_start = datetime(2026, 12, 5, 10, 0, tzinfo=UTC)
    for (
        persona,
        alias,
        bio,
        qualifications,
        verification,
        experience,
        rate,
        mode,
        area_name,
    ) in tutor_rows:
        profile_id = stable_id(f"profile-{persona}")
        session.add(
            TutorProfile(
                id=profile_id,
                owner_id=uuid5(DEMO_NAMESPACE, persona),
                public_alias=alias,
                bio=bio,
                qualifications=qualifications,
                verification_state=verification,
                experience_years=experience,
                rate_cents=rate,
                teaching_mode=mode,
                broad_area=area_name,
                is_active=True,
            )
        )
        session.flush()
        session.add(
            TutorSubject(
                tutor_profile_id=profile_id,
                curriculum_level_id=p5,
                subject_id=math,
                expertise_topic_ids=[str(fractions.id)],
            )
        )
        session.add(
            Availability(
                tutor_profile_id=profile_id,
                start_at=slot_start,
                end_at=slot_start + timedelta(hours=4),
                timezone="Asia/Singapore",
            )
        )
    paper = Paper(
        id=stable_id("paper-p5-math-demo"),
        source="TutorMatch AI original demo",
        year=2026,
        school_label="Original practice set",
        exam_type="Practice",
        curriculum_level_id=p5,
        subject_id=math,
        rights_status="original",
        attribution="Original fictional questions created for the TutorMatch AI hackathon demo.",
        object_key="papers/p5-math-demo.pdf",
        checksum_sha256="pending-demo-checksum",
        is_sample=True,
    )
    restricted = Paper(
        id=stable_id("paper-restricted-reference"),
        source="Restricted internal reference",
        year=2025,
        school_label="Not licensed for distribution",
        exam_type="Reference",
        curriculum_level_id=p5,
        subject_id=math,
        rights_status="restricted",
        attribution="Excluded from all public access.",
        is_sample=False,
    )
    session.add_all([paper, restricted])
    session.flush()
    fraction_prompts = [
        ("Calculate 3/4 of 28.", "21", "Divide 28 by 4 to get 7, then multiply by 3: 7 × 3 = 21."),
        (
            "Write 18/24 in its simplest form.",
            "3/4",
            "The greatest common divisor is 6. Divide numerator and denominator by 6.",
        ),
        ("Add 2/5 and 1/10.", "1/2", "Convert 2/5 to 4/10. Then 4/10 + 1/10 = 5/10 = 1/2."),
        ("Subtract 3/8 from 7/8.", "1/2", "The denominators match: 7/8 - 3/8 = 4/8 = 1/2."),
        (
            "A jug is 2/3 full. One quarter of the water is used. "
            "What fraction of the jug remains full?",
            "1/2",
            "Three quarters remains, so 3/4 × 2/3 = 6/12 = 1/2.",
        ),
        (
            "Convert 1 3/5 to an improper fraction.",
            "8/5",
            "Multiply 1 by 5 and add 3: (5 + 3)/5 = 8/5.",
        ),
        (
            "Which is greater: 5/6 or 7/9?",
            "5/6",
            "Use denominator 18: 5/6 = 15/18 and 7/9 = 14/18.",
        ),
        (
            "A ribbon is 3 1/2 m long. 1 3/4 m is used. How much remains?",
            "1 3/4 m",
            "3 2/4 - 1 3/4 = 2 6/4 - 1 3/4 = 1 3/4 m.",
        ),
        ("Find 2/7 of 63.", "18", "63 ÷ 7 = 9, and 9 × 2 = 18."),
        (
            "Express 0.45 as a fraction in simplest form.",
            "9/20",
            "0.45 = 45/100. Divide both by 5 to get 9/20.",
        ),
    ]
    for index, (content, answer, solution) in enumerate(fraction_prompts, start=1):
        question = Question(
            id=stable_id(f"p5-fraction-question-{index}"),
            stable_key=f"P5-FRACTION-{index:02}",
            version=1,
            paper_id=paper.id,
            difficulty=2,
            marks=2,
            content=content,
            answer=answer,
            solution=solution,
            diagram_refs=[],
            rights_status="original",
            review_state="reviewed",
        )
        session.add(question)
        session.add(QuestionTopic(question_id=question.id, topic_id=fractions.id, is_primary=True))
    session.add(
        Subscription(
            id=stable_id("subscription-parent-b"),
            user_id=uuid5(DEMO_NAMESPACE, "parent-b"),
            provider="demo",
            provider_customer_id="demo_customer_parent_b",
            provider_subscription_id="demo_subscription_parent_b",
            status="active",
            period_end=datetime.now(UTC) + timedelta(days=30),
            cancel_at_period_end=False,
        )
    )
    session.add(
        Subscription(
            id=stable_id("subscription-tutor-jun"),
            user_id=uuid5(DEMO_NAMESPACE, "tutor-jun"),
            provider="demo",
            provider_customer_id="demo_customer_tutor_jun",
            provider_subscription_id="demo_subscription_tutor_jun",
            status="active",
            period_end=datetime.now(UTC) + timedelta(days=30),
            cancel_at_period_end=False,
        )
    )
    session.commit()
    seed_artifacts()


def main() -> None:
    """Create the schema and seed the configured database."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    if args.reset:
        if settings.app_env not in {"demo", "test"}:
            raise SystemExit("Reset is restricted to isolated demo/test environments")
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionFactory() as session:
        seed_demo(session)
    print("Seeded fictional TutorMatch demo data.")


if __name__ == "__main__":
    main()
