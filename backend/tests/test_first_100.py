"""Auditable arithmetic for the documented first S$100 gross-revenue paths."""

from datetime import UTC, datetime, timedelta

from app.modules.billing.service import SUBSCRIPTION_PRICE_CENTS
from app.modules.matching.service import lesson_commission

TARGET_CENTS = 10_000


def _commission_for_lessons(rate_cents: int, count: int) -> int:
    start = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    window_end = start + timedelta(days=28)
    return sum(
        lesson_commission(rate_cents, start + timedelta(days=index * 3), window_end)
        for index in range(count)
    )


def test_subscription_only_path_reaches_first_100_exactly() -> None:
    assert SUBSCRIPTION_PRICE_CENTS == 500
    assert 20 * SUBSCRIPTION_PRICE_CENTS == TARGET_CENTS


def test_plan_benchmark_and_seeded_hybrid_paths_reach_first_100() -> None:
    # Product-plan benchmark: four S$100 completed, paid lessons.
    assert _commission_for_lessons(10_000, 4) == TARGET_CENTS

    # Exact combinations using the three fictional seeded tutor rates.
    assert _commission_for_lessons(4_000, 4) + 12 * SUBSCRIPTION_PRICE_CENTS == TARGET_CENTS
    assert _commission_for_lessons(4_500, 4) + 11 * SUBSCRIPTION_PRICE_CENTS == TARGET_CENTS
    assert _commission_for_lessons(6_000, 4) + 8 * SUBSCRIPTION_PRICE_CENTS == TARGET_CENTS


def test_seeded_placement_only_paths_clear_the_target() -> None:
    assert _commission_for_lessons(4_000, 10) == TARGET_CENTS
    assert _commission_for_lessons(4_500, 9) == 10_125
    assert _commission_for_lessons(6_000, 7) == 10_500
