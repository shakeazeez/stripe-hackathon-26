"""Pure tutor compatibility, ranking, placement transition, and commission rules."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal
from uuid import UUID

from app.core.errors import ApiError

ALGORITHM_VERSION = "matching-v1"


@dataclass(frozen=True)
class MatchCriteria:
    """Mandatory and optional parent criteria already parsed at the boundary."""

    curriculum_level_id: UUID
    subject_id: UUID
    budget_cents: int
    area: str | None
    teaching_mode: str | None
    slot_start: datetime | None
    slot_end: datetime | None


@dataclass(frozen=True)
class TutorCandidate:
    """Public-safe tutor data needed by the deterministic scorer."""

    profile_id: UUID
    owner_id: UUID
    alias: str
    rate_cents: int
    experience_years: int
    verification_state: str
    teaching_mode: str
    broad_area: str
    supports_subject: bool
    slot_available: bool
    plus_active: bool


@dataclass(frozen=True)
class RankedTutor:
    """Eligible tutor with educational compatibility kept separate from priority."""

    candidate: TutorCandidate
    compatibility_score: int
    priority_boost: int
    ranking_score: int
    reasons: tuple[str, ...]


def _half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def score_candidate(criteria: MatchCriteria, candidate: TutorCandidate) -> RankedTutor | None:
    """Filter mandatory constraints, renormalise optional weights, and score in [0,100]."""
    if not candidate.supports_subject or candidate.rate_cents > criteria.budget_cents:
        return None
    if criteria.slot_start and criteria.slot_end and not candidate.slot_available:
        return None
    if criteria.teaching_mode:
        mode_matches = candidate.teaching_mode in {criteria.teaching_mode, "both"}
        if not mode_matches:
            return None

    components: list[tuple[str, Decimal, int, str]] = [
        ("expertise", Decimal("1"), 30, "Teaches this exact curriculum level and subject"),
        (
            "experience",
            min(Decimal(candidate.experience_years) / Decimal(5), Decimal(1)) * Decimal("0.7")
            + (Decimal("0.3") if candidate.verification_state == "verified" else Decimal(0)),
            20,
            f"{candidate.experience_years} years of stated teaching experience",
        ),
        (
            "budget",
            Decimal("0.8")
            + Decimal(criteria.budget_cents - candidate.rate_cents)
            / Decimal(criteria.budget_cents)
            * Decimal("0.2"),
            20,
            f"S${candidate.rate_cents / 100:.0f}/hour is within budget",
        ),
    ]
    if criteria.slot_start and criteria.slot_end:
        components.append(("availability", Decimal(1), 15, "Available for the requested time"))
    preference_weight = 15
    preference_scores: list[Decimal] = []
    preference_reasons: list[str] = []
    if criteria.teaching_mode:
        preference_scores.append(Decimal(1))
        preference_reasons.append(f"Offers {criteria.teaching_mode.replace('_', ' ')} lessons")
    if criteria.area:
        area_match = candidate.broad_area.casefold() == criteria.area.casefold()
        preference_scores.append(Decimal(1) if area_match else Decimal("0.4"))
        if area_match:
            preference_reasons.append(f"Based in {candidate.broad_area}")
    if preference_scores:
        components.append(
            (
                "preferences",
                sum(preference_scores) / Decimal(len(preference_scores)),
                preference_weight,
                "; ".join(preference_reasons) or "Meets the requested lesson preferences",
            )
        )
    applicable_weight = sum(weight for _, _, weight, _ in components)
    weighted = sum(score * Decimal(weight) for _, score, weight, _ in components)
    compatibility = _half_up(weighted / Decimal(applicable_weight) * Decimal(100))
    boost = 5 if candidate.plus_active and compatibility >= 70 else 0
    reasons = tuple(reason for _, score, _, reason in components if score >= Decimal("0.7"))
    return RankedTutor(candidate, compatibility, boost, compatibility + boost, reasons)


def rank_candidates(criteria: MatchCriteria, candidates: list[TutorCandidate]) -> list[RankedTutor]:
    """Return eligible candidates in deterministic score/UUID order."""
    ranked = [
        result for candidate in candidates if (result := score_candidate(criteria, candidate))
    ]
    return sorted(ranked, key=lambda item: (-item.ranking_score, str(item.candidate.profile_id)))


PlacementState = Literal["requested", "accepted", "active", "ended", "cancelled", "declined"]


def transition_placement(current: PlacementState, action: str) -> PlacementState:
    """Return the legal next placement state or an expected transition error."""
    transitions: dict[tuple[PlacementState, str], PlacementState] = {
        ("requested", "accept"): "accepted",
        ("requested", "decline"): "declined",
        ("accepted", "activate"): "active",
        ("accepted", "end"): "ended",
        ("active", "end"): "ended",
        ("requested", "cancel"): "cancelled",
        ("accepted", "cancel"): "cancelled",
    }
    result = transitions.get((current, action))
    if result is None:
        raise ApiError(409, "invalid_transition", f"Cannot {action} a {current} placement")
    return result


def commission_window(first_completed_service_at: datetime) -> tuple[datetime, datetime]:
    """Freeze the proposed half-open 28-day commission interval."""
    return first_completed_service_at, first_completed_service_at + timedelta(days=28)


def lesson_commission(amount_cents: int, service_at: datetime, window_end: datetime) -> int:
    """Allocate 25% half-up within the frozen window and zero at/after the boundary."""
    if amount_cents < 0:
        raise ValueError("Lesson amount cannot be negative")
    if service_at >= window_end:
        return 0
    return _half_up(Decimal(amount_cents) * Decimal("0.25"))
