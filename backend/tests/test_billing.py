"""Phase D provider contracts, entitlements, ledger, and webhook safety tests."""

from datetime import UTC, datetime, timedelta
from uuid import uuid5

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.auth import DEMO_NAMESPACE
from app.core.config import Settings
from app.db.models import CurriculumLevel, PaymentLedger, Subject
from app.db.session import SessionFactory
from app.modules.billing.service import signed_demo_event

SECRET = "demo-webhook-secret-change-me"


def _subscribe(client: TestClient, persona: str, **untrusted: object):
    return client.post(
        "/api/v1/billing/subscription/checkout",
        headers={"X-Demo-User": persona},
        json={"idempotency_key": f"subscribe-{persona}", **untrusted},
    )


def _webhook(client: TestClient, event: dict[str, object], signature: str | None = None):
    payload, valid = signed_demo_event(event, SECRET)
    return client.post(
        "/api/v1/billing/webhook",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "X-Demo-Signature": signature or valid,
        },
    )


def _completed_lesson(client: TestClient) -> str:
    with SessionFactory() as session:
        level = session.query(CurriculumLevel).filter_by(label="Primary 5").one()
        subject = session.query(Subject).filter_by(code="MATH").one()
        level_id, subject_id = str(level.id), str(subject.id)
    match = client.post(
        "/api/v1/matches",
        headers={"X-Demo-User": "parent"},
        json={
            "curriculum_level_id": level_id,
            "subject_id": subject_id,
            "budget_cents": 5000,
            "area": "Bishan",
            "teaching_mode": "in_person",
        },
    ).json()
    tutor = next(item for item in match["results"] if item["public_alias"] == "Aisha R.")
    placement = client.post(
        "/api/v1/placements",
        headers={"X-Demo-User": "parent"},
        json={"tutor_profile_id": tutor["tutor_id"], "subject_id": subject_id},
    ).json()
    client.post(f"/api/v1/placements/{placement['id']}/accept", headers={"X-Demo-User": "tutor"})
    lesson = client.post(
        f"/api/v1/placements/{placement['id']}/lessons",
        headers={"X-Demo-User": "parent"},
        json={
            "scheduled_at": "2026-12-20T10:00:00Z",
            "scheduled_end_at": "2026-12-20T11:00:00Z",
        },
    ).json()
    client.post(f"/api/v1/lessons/{lesson['id']}/complete", headers={"X-Demo-User": "parent"})
    client.post(f"/api/v1/lessons/{lesson['id']}/complete", headers={"X-Demo-User": "tutor"})
    return lesson["id"]


def test_subscription_price_is_server_owned_and_both_roles_receive_entitlement(
    client: TestClient,
) -> None:
    parent = _subscribe(client, "parent", amount_cents=1, role="admin")
    tutor = _subscribe(client, "tutor", amount_cents=999_999)
    assert parent.status_code == 200
    assert parent.json()["amount_cents"] == 500
    assert tutor.json()["amount_cents"] == 500
    assert parent.json()["message"] == "DEMO only — no card charged"
    for persona in ("parent", "tutor"):
        status = client.get("/api/v1/billing/status", headers={"X-Demo-User": persona}).json()
        assert status["active"] is True
        assert status["role"] == persona


def test_forged_duplicate_and_out_of_order_subscription_events_are_safe(
    client: TestClient,
) -> None:
    _subscribe(client, "parent")
    user_id = str(uuid5(DEMO_NAMESPACE, "parent"))
    event = {
        "id": "evt-new-cancel",
        "type": "subscription.deleted",
        "occurred_at": 200,
        "data": {"user_id": user_id, "period_end": 1},
    }
    assert _webhook(client, event, "forged").status_code == 400
    accepted = _webhook(client, event)
    assert accepted.json() == {"accepted": True, "duplicate": False}
    assert _webhook(client, event).json() == {"accepted": True, "duplicate": True}
    older = {
        "id": "evt-old-active",
        "type": "subscription.updated",
        "occurred_at": 100,
        "data": {
            "user_id": user_id,
            "status": "active",
            "period_end": int((datetime.now(UTC) + timedelta(days=60)).timestamp()),
        },
    }
    assert _webhook(client, older).status_code == 200
    status = client.get("/api/v1/billing/status", headers={"X-Demo-User": "parent"}).json()
    assert status["active"] is False


def test_failed_event_does_not_grant_access(client: TestClient) -> None:
    event = {
        "id": "evt-failed",
        "type": "invoice.payment_failed",
        "occurred_at": 1,
        "data": {},
    }
    assert _webhook(client, event).status_code == 422
    assert (
        client.get("/api/v1/billing/status", headers={"X-Demo-User": "parent"}).json()["active"]
        is False
    )


def test_lesson_checkout_is_idempotent_and_refunds_reverse_allocations(
    client: TestClient,
) -> None:
    lesson_id = _completed_lesson(client)
    checkout = client.post(
        f"/api/v1/lessons/{lesson_id}/checkout",
        headers={"X-Demo-User": "parent"},
        json={"idempotency_key": "lesson-payment-001", "amount_cents": 1},
    )
    assert checkout.status_code == 200
    paid = checkout.json()
    assert paid["amount_cents"] == 4500
    assert paid["commission_cents"] == 1125
    again = client.post(
        f"/api/v1/lessons/{lesson_id}/checkout",
        headers={"X-Demo-User": "parent"},
        json={"idempotency_key": "different-key"},
    )
    assert again.json()["status"] == "already_succeeded"
    partial = {
        "id": "evt-refund-partial",
        "type": "payment.refunded",
        "occurred_at": 1,
        "data": {"payment_id": paid["payment_id"], "amount_cents": 1500},
    }
    full = {
        "id": "evt-refund-rest",
        "type": "payment.refunded",
        "occurred_at": 2,
        "data": {"payment_id": paid["payment_id"], "amount_cents": 3000},
    }
    assert _webhook(client, partial).status_code == 200
    assert _webhook(client, full).status_code == 200
    with SessionFactory() as session:
        entries = (
            session.query(PaymentLedger).filter_by(provider_payment_id=paid["payment_id"]).all()
        )
        assert sum(item.gross_cents for item in entries) == 0
        assert sum(item.commission_cents for item in entries) == 0
        assert sum(item.tutor_share_cents for item in entries) == 0


def test_production_rejects_demo_payment_mode() -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            payment_provider="demo",
            demo_auth_enabled=False,
            supabase_jwt_issuer="https://example.test/auth/v1",
            supabase_jwks_url="https://example.test/.well-known/jwks.json",
            download_signing_secret="production-secret",
        )
