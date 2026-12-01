"""Phase D provider contracts, entitlements, ledger, and webhook safety tests."""

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs
from uuid import uuid4, uuid5

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.auth import DEMO_NAMESPACE
from app.core.config import Settings, get_settings
from app.db.models import CurriculumLevel, PaymentLedger, Subject, TutorProfile
from app.db.session import SessionFactory
from app.main import app
from app.modules.billing.service import StripeConnectTestProvider, signed_demo_event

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


def test_stripe_lesson_payments_accept_only_test_mode_credentials() -> None:
    with pytest.raises(ValidationError):
        Settings(
            lesson_payment_provider="stripe",
            stripe_secret_key="sk_" + "live_must-never-run-in-demo",
            stripe_webhook_secret="whsec_test",
        )
    with pytest.raises(ValidationError):
        Settings(
            lesson_payment_provider="stripe",
            stripe_secret_key="sk_test_demo",
            stripe_webhook_secret="not-a-stripe-webhook-secret",
        )


def test_stripe_connect_checkout_uses_server_owned_destination_charge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []
    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            request=request,
            json={
                "id": "cs_test_tutormatch",
                "url": "https://checkout.stripe.com/c/pay/cs_test_tutormatch",
                "payment_status": "unpaid",
            },
        )

    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    lesson_id = uuid4()
    result = StripeConnectTestProvider(
        "sk_test_demo",
        "whsec_demo",
        "https://tutormatch.shakeazeez.dev/?payment=success",
        "https://tutormatch.shakeazeez.dev/?payment=cancelled",
    ).lesson_checkout(
        lesson_id,
        amount_cents=4500,
        commission_cents=1125,
        currency="SGD",
        connected_account_id="acct_test_tutor",
        idempotency_key=f"lesson-{lesson_id}",
    )

    assert result.mode == "stripe_test"
    assert result.checkout_url == "https://checkout.stripe.com/c/pay/cs_test_tutormatch"
    assert len(requests) == 1
    request = requests[0]
    fields = parse_qs(request.content.decode())
    assert request.url == "https://api.stripe.com/v1/checkout/sessions"
    assert request.headers["Idempotency-Key"] == f"lesson-{lesson_id}"
    assert fields["mode"] == ["payment"]
    assert fields["line_items[0][price_data][unit_amount]"] == ["4500"]
    assert fields["line_items[0][price_data][currency]"] == ["sgd"]
    assert fields["payment_intent_data[application_fee_amount]"] == ["1125"]
    assert fields["payment_intent_data[transfer_data][destination]"] == [
        "acct_test_tutor"
    ]
    assert fields["payment_intent_data[metadata][lesson_id]"] == [str(lesson_id)]
    assert fields["metadata[lesson_id]"] == [str(lesson_id)]
    assert fields["success_url"] == [
        "https://tutormatch.shakeazeez.dev/?payment=success"
    ]
    assert fields["cancel_url"] == [
        "https://tutormatch.shakeazeez.dev/?payment=cancelled"
    ]


def test_stripe_checkout_stays_pending_until_verified_webhook(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            request=request,
            json={
                "id": "cs_test_verified_lesson",
                "url": "https://checkout.stripe.com/c/pay/cs_test_verified_lesson",
                "payment_status": "unpaid",
            },
        )

    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    settings = Settings(
        app_env="test",
        demo_auth_enabled=True,
        lesson_payment_provider="stripe",
        stripe_secret_key="sk_test_demo",
        stripe_webhook_secret="whsec_demo",
        stripe_success_url="https://tutormatch.shakeazeez.dev/?payment=success",
        stripe_cancel_url="https://tutormatch.shakeazeez.dev/?payment=cancelled",
    )
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        lesson_id = _completed_lesson(client)
        with SessionFactory() as session:
            tutor = session.query(TutorProfile).filter_by(public_alias="Aisha R.").one()
            tutor.stripe_account_id = "acct_test_tutor"
            session.commit()

        checkout = client.post(
            f"/api/v1/lessons/{lesson_id}/checkout",
            headers={"X-Demo-User": "parent"},
            json={"idempotency_key": "ignored-client-key"},
        )
        assert checkout.status_code == 200
        assert checkout.json()["status"] == "checkout_required"
        assert checkout.json()["mode"] == "stripe_test"

        forged = client.post(
            "/api/v1/billing/webhook",
            content=b"{}",
            headers={"Stripe-Signature": "t=1,v1=forged"},
        )
        assert forged.status_code == 400

        event = {
            "id": "evt_test_verified_lesson",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_verified_lesson",
                    "payment_status": "paid",
                    "metadata": {"lesson_id": lesson_id},
                    "amount_total": 4500,
                    "currency": "sgd",
                    "payment_intent": "pi_test_verified_lesson",
                }
            },
        }
        mismatched_event = {
            **event,
            "id": "evt_test_wrong_amount",
            "data": {"object": {**event["data"]["object"], "amount_total": 1}},
        }
        mismatched_payload = json.dumps(mismatched_event, separators=(",", ":")).encode()
        mismatched_timestamp = int(time.time())
        mismatched_signature = hmac.new(
            b"whsec_demo",
            f"{mismatched_timestamp}.".encode() + mismatched_payload,
            hashlib.sha256,
        ).hexdigest()
        mismatched = client.post(
            "/api/v1/billing/webhook",
            content=mismatched_payload,
            headers={
                "Stripe-Signature": f"t={mismatched_timestamp},v1={mismatched_signature}"
            },
        )
        assert mismatched.status_code == 422

        payload = json.dumps(event, separators=(",", ":")).encode()
        timestamp = int(time.time())
        signature = hmac.new(
            b"whsec_demo",
            f"{timestamp}.".encode() + payload,
            hashlib.sha256,
        ).hexdigest()
        headers = {"Stripe-Signature": f"t={timestamp},v1={signature}"}
        accepted = client.post("/api/v1/billing/webhook", content=payload, headers=headers)
        assert accepted.json() == {"accepted": True, "duplicate": False}
        duplicate = client.post("/api/v1/billing/webhook", content=payload, headers=headers)
        assert duplicate.json() == {"accepted": True, "duplicate": True}

        paid = client.post(
            f"/api/v1/lessons/{lesson_id}/checkout",
            headers={"X-Demo-User": "parent"},
            json={"idempotency_key": "follow-up-check"},
        )
        assert paid.json()["status"] == "already_succeeded"
        assert paid.json()["payment_id"] == "pi_test_verified_lesson"
    finally:
        app.dependency_overrides.pop(get_settings, None)
