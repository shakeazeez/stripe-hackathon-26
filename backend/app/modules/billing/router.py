"""Billing HTTP boundary with server-owned amounts and replay-safe demo events."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import Principal, require_principal
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.core.rate_limit import FixedWindowRateLimiter
from app.db.models import Lesson, PaymentLedger, Placement, Subscription, TutorProfile, WebhookEvent
from app.db.session import get_session
from app.modules.billing.service import (
    SUBSCRIPTION_CURRENCY,
    SUBSCRIPTION_PRICE_CENTS,
    DemoPaymentProvider,
    StripeConnectTestProvider,
    subscription_period,
)
from app.modules.matching.service import lesson_commission

router = APIRouter(prefix="/api/v1", tags=["billing"])
demo_action_limiter = FixedWindowRateLimiter(limit=30, window_seconds=60)
SessionDependency = Annotated[Session, Depends(get_session)]
PrincipalDependency = Annotated[Principal, Depends(require_principal)]
SettingsDependency = Annotated[Settings, Depends(get_settings)]


class CheckoutBody(BaseModel):
    """Client supplies only an idempotency key; price and role are server-owned."""

    idempotency_key: str = Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9._:-]+$")


def _provider(settings: Settings) -> DemoPaymentProvider:
    if settings.payment_provider != "demo":
        raise ApiError(503, "provider_unavailable", "Configured payment provider is unavailable")
    return DemoPaymentProvider(settings.demo_webhook_secret)


def _lesson_provider(settings: Settings) -> DemoPaymentProvider | StripeConnectTestProvider:
    if settings.lesson_payment_provider == "demo":
        return DemoPaymentProvider(settings.demo_webhook_secret)
    return StripeConnectTestProvider(
        settings.stripe_secret_key,
        settings.stripe_webhook_secret,
        settings.stripe_success_url,
        settings.stripe_cancel_url,
    )


def _active_subscription(session: Session, user_id: UUID) -> Subscription | None:
    return session.scalar(
        select(Subscription)
        .where(Subscription.user_id == user_id)
        .order_by(Subscription.period_end.desc())
    )


def _as_utc(value: datetime) -> datetime:
    """Normalise SQLite's timezone-naive round trip while PostgreSQL stays aware."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


@router.get("/billing/status")
def billing_status(session: SessionDependency, principal: PrincipalDependency) -> dict[str, object]:
    """Return server-authoritative entitlement state for the current user."""
    subscription = _active_subscription(session, principal.user_id)
    now = datetime.now(UTC)
    active = bool(
        subscription and subscription.status == "active" and _as_utc(subscription.period_end) > now
    )
    return {
        "active": active,
        "role": principal.role,
        "price_cents": SUBSCRIPTION_PRICE_CENTS,
        "currency": SUBSCRIPTION_CURRENCY,
        "period_end": subscription.period_end if active and subscription else None,
        "cancel_at_period_end": bool(subscription and subscription.cancel_at_period_end),
        "provider": subscription.provider if subscription else None,
        "demo": bool(subscription and subscription.provider == "demo"),
    }


@router.post("/billing/subscription/checkout")
def subscription_checkout(
    body: CheckoutBody,
    session: SessionDependency,
    principal: PrincipalDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    """Simulate the fixed S$5 checkout in demo/test only; no payment is collected."""
    if settings.app_env not in {"demo", "test"}:
        raise ApiError(404, "not_found", "Endpoint not found")
    demo_action_limiter.check(f"subscription:{principal.user_id}")
    result = _provider(settings).subscription_checkout(principal.user_id, body.idempotency_key)
    subscription = _active_subscription(session, principal.user_id)
    if subscription is None:
        subscription = Subscription(
            user_id=principal.user_id,
            provider="demo",
            provider_customer_id=f"demo_customer_{principal.user_id.hex}",
            provider_subscription_id=result.checkout_id,
            status="active",
            period_end=subscription_period(),
            cancel_at_period_end=False,
        )
        session.add(subscription)
    elif subscription.provider == "demo":
        subscription.status = "active"
        subscription.period_end = subscription_period()
        subscription.cancel_at_period_end = False
    try:
        session.commit()
    except IntegrityError:
        # Parallel demo tabs may race the first insert; the deterministic provider ID
        # makes the already-committed row the same idempotent outcome.
        session.rollback()
        existing = _active_subscription(session, principal.user_id)
        if existing is None or existing.provider_subscription_id != result.checkout_id:
            raise
    effective = _active_subscription(session, principal.user_id)
    return {
        **result.__dict__,
        "period_end": effective.period_end if effective else None,
        "message": "DEMO only — no card charged",
    }


@router.post("/billing/portal")
def billing_portal(
    session: SessionDependency,
    principal: PrincipalDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    """Expose an honest demo portal state without a fake external URL."""
    if settings.app_env not in {"demo", "test"}:
        raise ApiError(404, "not_found", "Endpoint not found")
    demo_action_limiter.check(f"portal:{principal.user_id}")
    subscription = _active_subscription(session, principal.user_id)
    if subscription is None:
        raise ApiError(409, "no_subscription", "No subscription to manage")
    return {"mode": "demo", "message": "Cancellation is simulated by verified demo events."}


@router.post("/lessons/{lesson_id}/checkout")
def lesson_checkout(
    lesson_id: UUID,
    body: CheckoutBody,
    session: SessionDependency,
    principal: PrincipalDependency,
    settings: SettingsDependency,
) -> dict[str, object]:
    """Settle a completed lesson using its frozen server-side amount and commission window."""
    if settings.app_env not in {"demo", "test"}:
        raise ApiError(404, "not_found", "Endpoint not found")
    demo_action_limiter.check(f"lesson:{principal.user_id}")
    lesson = session.scalar(select(Lesson).where(Lesson.id == lesson_id).with_for_update())
    if lesson is None:
        raise ApiError(404, "lesson_not_found", "Lesson not found")
    placement = session.get(Placement, lesson.placement_id)
    if placement is None or principal.user_id != placement.parent_id:
        raise ApiError(404, "lesson_not_found", "Lesson not found")
    if lesson.status != "completed" or lesson.service_at is None:
        raise ApiError(409, "lesson_not_completed", "Complete the lesson before payment")
    existing = session.scalar(
        select(PaymentLedger).where(
            PaymentLedger.lesson_id == lesson.id, PaymentLedger.entry_type == "charge"
        )
    )
    if existing:
        return {
            "payment_id": existing.provider_payment_id,
            "status": "already_succeeded",
            "amount_cents": existing.gross_cents,
            "commission_cents": existing.commission_cents,
            "tutor_share_cents": existing.tutor_share_cents,
        }
    commission = (
        lesson_commission(
            lesson.agreed_amount_cents, lesson.service_at, placement.commission_end_at
        )
        if placement.commission_end_at
        else 0
    )
    if settings.lesson_payment_provider == "stripe":
        if lesson.payment_state == "paid":
            raise ApiError(409, "lesson_already_paid", "This lesson has already been paid")
        if lesson.payment_state == "partially_refunded" or lesson.payment_state == "refunded":
            raise ApiError(409, "lesson_already_paid", "This lesson has already been paid")
        tutor = session.scalar(
            select(TutorProfile).where(TutorProfile.owner_id == placement.tutor_id)
        )
        if tutor is None or not tutor.stripe_account_id:
            raise ApiError(
                409,
                "tutor_payment_setup_required",
                "Tutor is not set up for test payments",
            )
        result = _lesson_provider(settings).lesson_checkout(
            lesson.id,
            lesson.agreed_amount_cents,
            commission,
            placement.currency,
            tutor.stripe_account_id,
            f"lesson-{lesson.id}",
            lesson.checkout_session_id,
        )
        lesson.checkout_session_id = result.checkout_id
        lesson.payment_state = "pending"
        session.commit()
        return {
            "payment_id": result.checkout_id,
            "status": "checkout_required",
            "amount_cents": lesson.agreed_amount_cents,
            "commission_cents": commission,
            "tutor_share_cents": lesson.agreed_amount_cents - commission,
            "checkout_url": result.checkout_url,
            "mode": "stripe_test",
            "message": "Stripe test mode — use a Stripe test card; no real charge is made",
        }

    result = _lesson_provider(settings).lesson_checkout(
        lesson.id, lesson.agreed_amount_cents, body.idempotency_key
    )
    entry = PaymentLedger(
        lesson_id=lesson.id,
        provider="demo",
        provider_payment_id=result.checkout_id,
        entry_type="charge",
        sequence=0,
        gross_cents=lesson.agreed_amount_cents,
        commission_cents=commission,
        tutor_share_cents=lesson.agreed_amount_cents - commission,
        currency=placement.currency,
    )
    session.add(entry)
    lesson.payment_state = "paid"
    session.commit()
    return {
        "payment_id": result.checkout_id,
        "status": result.status,
        "amount_cents": entry.gross_cents,
        "commission_cents": entry.commission_cents,
        "tutor_share_cents": entry.tutor_share_cents,
        "message": "DEMO only — no card charged",
    }


def _process_subscription_event(session: Session, event: dict[str, object]) -> None:
    data = event.get("data")
    if not isinstance(data, dict):
        raise ApiError(422, "invalid_webhook", "Subscription event data is invalid")
    user_id = UUID(str(data.get("user_id")))
    subscription = _active_subscription(session, user_id)
    if subscription is None:
        raise ApiError(422, "unknown_subscription", "Subscription is unknown")
    occurred_at = int(event.get("occurred_at", 0))
    prior = session.scalars(
        select(WebhookEvent).where(WebhookEvent.event_type.like("subscription.%"))
    ).all()
    latest = max(
        (
            int(item.safe_summary.get("occurred_at", 0))
            for item in prior
            if item.safe_summary.get("user_id") == str(user_id) and item.processed
        ),
        default=-1,
    )
    if occurred_at < latest:
        return
    event_type = str(event["type"])
    subscription.status = (
        "cancelled" if event_type == "subscription.deleted" else str(data.get("status", "inactive"))
    )
    if data.get("period_end"):
        subscription.period_end = datetime.fromtimestamp(int(data["period_end"]), tz=UTC)
    subscription.cancel_at_period_end = bool(data.get("cancel_at_period_end", False))


def _process_refund_event(session: Session, event: dict[str, object]) -> None:
    data = event.get("data")
    if not isinstance(data, dict):
        raise ApiError(422, "invalid_webhook", "Refund event data is invalid")
    payment_id = str(data.get("payment_id", ""))
    amount = int(data.get("amount_cents", 0))
    charge = session.scalar(
        select(PaymentLedger).where(
            PaymentLedger.provider_payment_id == payment_id,
            PaymentLedger.entry_type == "charge",
        )
    )
    if charge is None or amount <= 0:
        raise ApiError(422, "invalid_refund", "Refund does not match a payment")
    refunded = -(
        session.scalar(
            select(func.coalesce(func.sum(PaymentLedger.gross_cents), 0)).where(
                PaymentLedger.provider_payment_id == payment_id,
                PaymentLedger.entry_type == "refund",
            )
        )
        or 0
    )
    if refunded + amount > charge.gross_cents:
        raise ApiError(422, "invalid_refund", "Refund exceeds the paid amount")
    commission = (charge.commission_cents * amount + charge.gross_cents // 2) // charge.gross_cents
    sequence = session.scalar(
        select(func.count(PaymentLedger.id)).where(
            PaymentLedger.provider_payment_id == payment_id,
            PaymentLedger.entry_type == "refund",
        )
    )
    session.add(
        PaymentLedger(
            lesson_id=charge.lesson_id,
            provider=charge.provider,
            provider_payment_id=payment_id,
            entry_type="refund",
            sequence=int(sequence or 0) + 1,
            gross_cents=-amount,
            commission_cents=-commission,
            tutor_share_cents=-(amount - commission),
            currency=charge.currency,
        )
    )
    lesson = session.get(Lesson, charge.lesson_id)
    if lesson:
        lesson.payment_state = (
            "refunded" if refunded + amount == charge.gross_cents else "partially_refunded"
        )


@router.post("/billing/webhook")
async def billing_webhook(
    request: Request,
    session: SessionDependency,
    settings: SettingsDependency,
    x_demo_signature: Annotated[str, Header()] = "",
    stripe_signature: Annotated[str, Header()] = "",
) -> dict[str, object]:
    """Verify raw bytes, deduplicate the provider event, then apply safe state changes."""
    payload = await request.body()
    is_stripe = bool(stripe_signature)
    if is_stripe:
        if settings.lesson_payment_provider != "stripe":
            raise ApiError(400, "invalid_webhook_signature", "Stripe webhooks are not enabled")
        event = _lesson_provider(settings).verify_webhook(payload, stripe_signature)
    else:
        event = _provider(settings).verify_webhook(payload, x_demo_signature)
    event_id = str(event.get("id", ""))
    event_type = str(event.get("type", ""))
    if not event_id or not event_type:
        raise ApiError(422, "invalid_webhook", "Webhook event identity is missing")
    inbox = WebhookEvent(
        provider="stripe" if is_stripe else "demo",
        provider_event_id=event_id,
        event_type=event_type,
        processed=False,
        safe_summary={
            "occurred_at": int(event.get("occurred_at", 0)),
            "user_id": str(event.get("data", {}).get("user_id", ""))
            if isinstance(event.get("data"), dict)
            else "",
        },
    )
    session.add(inbox)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        return {"accepted": True, "duplicate": True}
    if is_stripe:
        _process_stripe_event(session, event)
    elif event_type.startswith("subscription."):
        _process_subscription_event(session, event)
    elif event_type == "payment.refunded":
        _process_refund_event(session, event)
    else:
        raise ApiError(422, "unsupported_webhook", "Webhook event type is unsupported")
    inbox.processed = True
    inbox.processed_at = datetime.now(UTC)
    session.commit()
    return {"accepted": True, "duplicate": False}


def _process_stripe_event(session: Session, event: dict[str, object]) -> None:
    """Apply only verified Checkout payment/refund events to the ledger."""
    event_type = str(event.get("type", ""))
    data = event.get("data")
    obj = data.get("object") if isinstance(data, dict) else None
    if not isinstance(obj, dict):
        raise ApiError(422, "invalid_webhook", "Stripe event data is invalid")

    if event_type in {"checkout.session.completed", "checkout.session.async_payment_succeeded"}:
        if obj.get("payment_status") != "paid":
            return
        metadata = obj.get("metadata")
        if not isinstance(metadata, dict) or not metadata.get("lesson_id"):
            raise ApiError(422, "invalid_webhook", "Stripe lesson reference is missing")
        try:
            lesson_id = UUID(str(metadata["lesson_id"]))
        except ValueError as exc:
            raise ApiError(422, "invalid_webhook", "Stripe lesson reference is invalid") from exc
        lesson = session.scalar(select(Lesson).where(Lesson.id == lesson_id).with_for_update())
        if lesson is None or str(lesson.checkout_session_id) != str(obj.get("id", "")):
            raise ApiError(422, "unknown_checkout", "Stripe Checkout session is not recognised")
        if lesson.payment_state == "paid":
            return
        placement = session.get(Placement, lesson.placement_id)
        amount = int(obj.get("amount_total") or 0)
        currency = str(obj.get("currency") or "").upper()
        payment_intent = obj.get("payment_intent")
        if isinstance(payment_intent, dict):
            payment_intent = payment_intent.get("id")
        if (
            placement is None
            or amount != lesson.agreed_amount_cents
            or currency != placement.currency.upper()
            or not payment_intent
        ):
            raise ApiError(422, "invalid_checkout", "Stripe payment does not match this lesson")
        commission = (
            lesson_commission(
                lesson.agreed_amount_cents,
                lesson.service_at,
                placement.commission_end_at,
            )
            if lesson.service_at and placement.commission_end_at
            else 0
        )
        session.add(
            PaymentLedger(
                lesson_id=lesson.id,
                provider="stripe",
                provider_payment_id=str(payment_intent),
                entry_type="charge",
                sequence=0,
                gross_cents=amount,
                commission_cents=commission,
                tutor_share_cents=amount - commission,
                currency=currency,
            )
        )
        lesson.payment_state = "paid"
        return

    if event_type == "checkout.session.expired":
        lesson = session.scalar(
            select(Lesson).where(Lesson.checkout_session_id == str(obj.get("id", "")))
        )
        if lesson and lesson.payment_state == "pending":
            lesson.payment_state = "unpaid"
            lesson.checkout_session_id = None
        return

    if event_type == "charge.refunded":
        payment_intent = obj.get("payment_intent")
        if isinstance(payment_intent, dict):
            payment_intent = payment_intent.get("id")
        if not payment_intent:
            return
        charge = session.scalar(
            select(PaymentLedger).where(
                PaymentLedger.provider == "stripe",
                PaymentLedger.provider_payment_id == str(payment_intent),
                PaymentLedger.entry_type == "charge",
            )
        )
        if charge is None:
            return
        already_refunded = -(
            session.scalar(
                select(func.coalesce(func.sum(PaymentLedger.gross_cents), 0)).where(
                    PaymentLedger.provider == "stripe",
                    PaymentLedger.provider_payment_id == str(payment_intent),
                    PaymentLedger.entry_type == "refund",
                )
            )
            or 0
        )
        cumulative = int(obj.get("amount_refunded") or 0)
        if cumulative > already_refunded:
            _process_refund_event(
                session,
                {
                    "data": {
                        "payment_id": str(payment_intent),
                        "amount_cents": cumulative - already_refunded,
                    }
                },
            )
