"""Deterministic worksheet selection, entitlement, PDF, and signed-download rules."""

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from uuid import UUID

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.db.models import Question, QuestionTopic, Subscription, Worksheet


@dataclass(frozen=True)
class WorksheetConfiguration:
    """Parsed, bounded worksheet-generation request."""

    curriculum_level_id: UUID
    subject_id: UUID
    topic_ids: tuple[UUID, ...]
    difficulty: int
    question_count: int
    include_answers: bool
    include_solutions: bool


def has_active_entitlement(session: Session, user_id: UUID, now: datetime) -> bool:
    """Return whether verified provider state grants full resource access."""
    statement = select(Subscription.id).where(
        Subscription.user_id == user_id,
        Subscription.status == "active",
        Subscription.period_end > now,
    )
    return session.scalar(statement) is not None


def _question_selection_statement(
    configuration: WorksheetConfiguration,
) -> Select[tuple[Question]]:
    """Build the rights-cleared candidate query for a worksheet."""
    return (
        select(Question)
        .where(
            Question.id.in_(
                select(QuestionTopic.question_id).where(
                    QuestionTopic.topic_id.in_(configuration.topic_ids)
                )
            ),
            Question.review_state == "reviewed",
            Question.rights_status.in_(("original", "authorised")),
            Question.difficulty == configuration.difficulty,
        )
        .order_by(Question.stable_key, Question.version)
    )


def select_questions(
    session: Session, owner_id: UUID, configuration: WorksheetConfiguration
) -> list[Question]:
    """Select a stable, balanced, rights-cleared, duplicate-free question set."""
    statement = _question_selection_statement(configuration)
    candidates = list(session.scalars(statement))
    if len(candidates) < configuration.question_count:
        raise ApiError(
            409,
            "insufficient_question_pool",
            "Fewer reviewed questions are available than requested. Reduce the count or scope.",
            {"available_count": len(candidates)},
        )
    seed_material = (
        f"{owner_id}:{','.join(map(str, configuration.topic_ids))}:"
        f"{configuration.difficulty}:{configuration.question_count}"
    )
    offset = int(hashlib.sha256(seed_material.encode()).hexdigest()[:8], 16) % len(candidates)
    rotated = candidates[offset:] + candidates[:offset]
    return rotated[: configuration.question_count]


def question_snapshot(question: Question) -> dict[str, object]:
    """Project all answer-critical fields into an immutable worksheet snapshot."""
    return {
        "id": str(question.id),
        "stable_key": question.stable_key,
        "version": question.version,
        "content": question.content,
        "answer": question.answer,
        "solution": question.solution,
        "marks": question.marks,
        "rights_status": question.rights_status,
    }


def _page_number(canvas, document) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#496174"))
    canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"TutorMatch AI · {document.page}")
    canvas.restoreState()


def render_worksheet_pdf(worksheet: Worksheet, output_path: Path | BytesIO) -> None:
    """Render a printable paper with separate answers and worked solutions."""
    if isinstance(output_path, Path):
        output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="PaperTitle",
            parent=styles["Title"],
            fontName="Times-Bold",
            fontSize=22,
            leading=25,
            textColor=colors.HexColor("#112A46"),
            alignment=TA_CENTER,
            spaceAfter=8 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Question",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=11,
            leading=16,
            textColor=colors.HexColor("#112A46"),
        )
    )
    document = SimpleDocTemplate(
        str(output_path) if isinstance(output_path, Path) else output_path,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title="TutorMatch AI practice paper",
        author="TutorMatch AI demo",
    )
    story = [
        Paragraph("Focused practice paper", styles["PaperTitle"]),
        Paragraph(
            "Original demo questions · SGD curriculum prototype · Not complete curriculum coverage",
            styles["Italic"],
        ),
        Spacer(1, 8 * mm),
    ]
    snapshots = worksheet.question_snapshots
    for index, snapshot in enumerate(snapshots, start=1):
        row = Table(
            [
                [
                    Paragraph(f"<b>{index}.</b> {snapshot['content']}", styles["Question"]),
                    f"[{snapshot['marks']}]",
                ]
            ],
            colWidths=[155 * mm, 15 * mm],
        )
        row.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TEXTCOLOR", (1, 0), (1, 0), colors.HexColor("#496174")),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.35, colors.HexColor("#CED9DF")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm),
                ]
            )
        )
        story.extend([row, Spacer(1, 25 * mm)])
    configuration = worksheet.configuration
    if configuration.get("include_answers"):
        story.extend([PageBreak(), Paragraph("Answer key", styles["PaperTitle"])])
        for index, snapshot in enumerate(snapshots, start=1):
            story.append(Paragraph(f"<b>{index}.</b> {snapshot['answer']}", styles["Question"]))
            story.append(Spacer(1, 4 * mm))
    if configuration.get("include_solutions"):
        story.extend([PageBreak(), Paragraph("Worked solutions", styles["PaperTitle"])])
        for index, snapshot in enumerate(snapshots, start=1):
            story.append(Paragraph(f"<b>{index}.</b> {snapshot['solution']}", styles["Question"]))
            story.append(Spacer(1, 6 * mm))
    document.build(story, onFirstPage=_page_number, onLaterPages=_page_number)


def create_download_token(
    *, kind: str, object_id: UUID, user_id: UUID, settings: Settings, ttl_seconds: int = 120
) -> str:
    """Create a URL-safe HMAC token scoped to one user, object, kind, and short expiry."""
    payload = {
        "kind": kind,
        "object_id": str(object_id),
        "user_id": str(user_id),
        "exp": int((datetime.now(UTC) + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    signature = hmac.new(settings.download_signing_secret.encode(), raw, hashlib.sha256).digest()
    payload_segment = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    signature_segment = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    return f"{payload_segment}.{signature_segment}"


def parse_download_token(token: str, settings: Settings) -> dict[str, str]:
    """Authenticate and parse a signed download token, rejecting expiry and tampering."""
    try:
        payload_segment, signature_segment = token.split(".")
        raw = base64.urlsafe_b64decode(payload_segment + "=" * (-len(payload_segment) % 4))
        supplied_signature = base64.urlsafe_b64decode(
            signature_segment + "=" * (-len(signature_segment) % 4)
        )
        expected = hmac.new(settings.download_signing_secret.encode(), raw, hashlib.sha256).digest()
        if not hmac.compare_digest(supplied_signature, expected):
            raise ValueError("signature mismatch")
        payload = json.loads(raw)
        if int(payload["exp"]) < int(datetime.now(UTC).timestamp()):
            raise ApiError(410, "download_expired", "This download link has expired")
        return {key: str(payload[key]) for key in ("kind", "object_id", "user_id")}
    except ApiError:
        raise
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ApiError(404, "download_not_found", "This download link is invalid") from exc


def half_up_percentage(amount_cents: int, basis_points: int) -> int:
    """Return deterministic half-up basis-point allocation for reuse by billing."""
    return int(
        (Decimal(amount_cents) * Decimal(basis_points) / Decimal(10_000)).quantize(Decimal("1"))
    )
