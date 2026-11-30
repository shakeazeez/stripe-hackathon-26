"""Phase C matching, placement, booking, and commission tests."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.db.models import CurriculumLevel, Subject, Subscription
from app.db.session import SessionFactory
from app.modules.matching.service import lesson_commission


def _match_input() -> dict[str, object]:
    with SessionFactory() as session:
        level = session.query(CurriculumLevel).filter_by(label="Primary 5").one()
        subject = session.query(Subject).filter_by(code="MATH").one()
        return {
            "curriculum_level_id": str(level.id),
            "subject_id": str(subject.id),
            "budget_cents": 5000,
            "area": "Bishan",
            "teaching_mode": "in_person",
            "slot_start": "2026-12-05T10:30:00Z",
            "slot_end": "2026-12-05T11:30:00Z",
        }


def test_matching_needs_no_assessment_and_respects_mandatory_constraints(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/matches", headers={"X-Demo-User": "parent"}, json=_match_input()
    )
    assert response.status_code == 201
    results = response.json()["results"]
    assert results
    assert all(item["rate_cents"] <= 5000 for item in results)
    assert all(
        "assessment" not in reason.casefold() for item in results for reason in item["reasons"]
    )
    assert all(item["public_alias"] != "Nadia P." for item in results)
    assert [item["ranking_score"] for item in results] == sorted(
        [item["ranking_score"] for item in results], reverse=True
    )


def test_plus_boost_is_disclosed_and_cannot_make_ineligible_tutor_visible(
    client: TestClient,
) -> None:
    request = _match_input()
    request["teaching_mode"] = "online"
    request["area"] = None
    response = client.post("/api/v1/matches", headers={"X-Demo-User": "parent"}, json=request)
    results = response.json()["results"]
    jun = next(item for item in results if item["public_alias"] == "Jun Liang")
    assert jun["priority_boost"] == 5
    assert jun["priority_disclosed"] is True
    assert jun["ranking_score"] == jun["compatibility_score"] + 5
    request["budget_cents"] = 3500
    excluded = client.post("/api/v1/matches", headers={"X-Demo-User": "parent"}, json=request)
    assert excluded.json()["results"] == []


def test_expired_plus_subscription_removes_only_the_priority_boost(client: TestClient) -> None:
    with SessionFactory() as session:
        plus = (
            session.query(Subscription)
            .filter_by(provider_subscription_id="demo_subscription_tutor_jun")
            .one()
        )
        plus.period_end = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    request = _match_input()
    request["teaching_mode"] = "online"
    request["area"] = None
    response = client.post("/api/v1/matches", headers={"X-Demo-User": "parent"}, json=request)
    jun = next(item for item in response.json()["results"] if item["public_alias"] == "Jun Liang")
    assert jun["priority_boost"] == 0
    assert jun["priority_disclosed"] is False
    assert jun["ranking_score"] == jun["compatibility_score"]


def test_match_is_owner_scoped_and_stable(client: TestClient) -> None:
    first = client.post(
        "/api/v1/matches", headers={"X-Demo-User": "parent"}, json=_match_input()
    ).json()
    second = client.post(
        "/api/v1/matches", headers={"X-Demo-User": "parent"}, json=_match_input()
    ).json()
    assert [item["tutor_id"] for item in first["results"]] == [
        item["tutor_id"] for item in second["results"]
    ]
    denied = client.get(f"/api/v1/matches/{first['id']}", headers={"X-Demo-User": "parent-b"})
    assert denied.status_code == 404


def test_parent_tutor_placement_lesson_flow_and_double_booking(client: TestClient) -> None:
    match = client.post(
        "/api/v1/matches", headers={"X-Demo-User": "parent"}, json=_match_input()
    ).json()
    aisha = next(item for item in match["results"] if item["public_alias"] == "Aisha R.")
    subject_id = _match_input()["subject_id"]
    placement = client.post(
        "/api/v1/placements",
        headers={"X-Demo-User": "parent"},
        json={"tutor_profile_id": aisha["tutor_id"], "subject_id": subject_id},
    )
    assert placement.status_code == 201
    placement_id = placement.json()["id"]
    wrong_actor = client.post(
        f"/api/v1/placements/{placement_id}/accept", headers={"X-Demo-User": "parent"}
    )
    assert wrong_actor.status_code == 403
    accepted = client.post(
        f"/api/v1/placements/{placement_id}/accept", headers={"X-Demo-User": "tutor"}
    )
    assert accepted.json()["status"] == "accepted"
    lesson_body = {
        "scheduled_at": "2026-12-05T10:30:00Z",
        "scheduled_end_at": "2026-12-05T11:30:00Z",
    }
    lesson = client.post(
        f"/api/v1/placements/{placement_id}/lessons",
        headers={"X-Demo-User": "parent"},
        json=lesson_body,
    )
    assert lesson.status_code == 201
    lesson_id = lesson.json()["id"]
    parent_confirmation = client.post(
        f"/api/v1/lessons/{lesson_id}/complete", headers={"X-Demo-User": "parent"}
    )
    assert parent_confirmation.json()["status"] == "scheduled"
    tutor_confirmation = client.post(
        f"/api/v1/lessons/{lesson_id}/complete", headers={"X-Demo-User": "tutor"}
    )
    assert tutor_confirmation.json()["status"] == "completed"

    second_placement = client.post(
        "/api/v1/placements",
        headers={"X-Demo-User": "parent-b"},
        json={"tutor_profile_id": aisha["tutor_id"], "subject_id": subject_id},
    ).json()
    client.post(
        f"/api/v1/placements/{second_placement['id']}/accept",
        headers={"X-Demo-User": "tutor"},
    )
    overlap = client.post(
        f"/api/v1/placements/{second_placement['id']}/lessons",
        headers={"X-Demo-User": "parent-b"},
        json=lesson_body,
    )
    assert overlap.status_code == 409
    assert overlap.json()["code"] == "slot_unavailable"


def test_commission_exact_boundary_and_week_examples() -> None:
    start = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    end = start + timedelta(days=28)
    assert lesson_commission(10_000, start, end) == 2500
    assert lesson_commission(10_000, end - timedelta(seconds=1), end) == 2500
    assert lesson_commission(10_000, end, end) == 0
    assert lesson_commission(10_000, end + timedelta(days=7), end) == 0
    assert (
        sum(lesson_commission(10_000, start + timedelta(days=7 * week), end) for week in range(5))
        == 10_000
    )
