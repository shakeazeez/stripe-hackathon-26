"""Provider-neutral billing rules with an isolated, non-charging demo adapter."""

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from urllib.parse import parse_qs
from uuid import UUID, uuid5

import httpx

from app.core.errors import ApiError

DEMO_PAYMENT_NAMESPACE = UUID("0b2f1da8-6782-42c3-9512-577ce35e3660")
SUBSCRIPTION_PRICE_CENTS = 500
SUBSCRIPTION_CURRENCY = "SGD"


@dataclass(frozen=True)
class CheckoutResult:
    """Safe provider checkout projection; never contains card data."""

    checkout_id: str
    mode: str
    amount_cents: int
    currency: str
    status: str
    checkout_url: str | None = None


class PaymentProvider(Protocol):
    """Minimal provider boundary needed by the application."""

    def subscription_checkout(self, user_id: UUID, idempotency_key: str) -> CheckoutResult: ...

    def lesson_checkout(
        self, lesson_id: UUID, amount_cents: int, idempotency_key: str
    ) -> CheckoutResult: ...

    def verify_webhook(self, payload: bytes, signature: str) -> dict[str, object]: ...

    def refund(self, payment_id: str, amount_cents: int, idempotency_key: str) -> str: ...

    def status_lookup(self, external_id: str) -> str: ...


class DemoPaymentProvider:
    """Deterministic simulator: records no card details and never transfers money."""

    def __init__(self, webhook_secret: str) -> None:
        self.webhook_secret = webhook_secret.encode()

    @staticmethod
    def _id(kind: str, idempotency_key: str) -> str:
        return f"demo_{kind}_{uuid5(DEMO_PAYMENT_NAMESPACE, idempotency_key).hex}"

    def subscription_checkout(self, user_id: UUID, idempotency_key: str) -> CheckoutResult:
        return CheckoutResult(
            self._id("subscription", f"{user_id}:{idempotency_key}"),
            "demo",
            SUBSCRIPTION_PRICE_CENTS,
            SUBSCRIPTION_CURRENCY,
            "simulated_succeeded",
        )

    def lesson_checkout(
        self, lesson_id: UUID, amount_cents: int, idempotency_key: str
    ) -> CheckoutResult:
        return CheckoutResult(
            self._id("payment", f"{lesson_id}:{idempotency_key}"),
            "demo",
            amount_cents,
            SUBSCRIPTION_CURRENCY,
            "simulated_succeeded",
        )

    def verify_webhook(self, payload: bytes, signature: str) -> dict[str, object]:
        expected = hmac.new(self.webhook_secret, payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise ApiError(400, "invalid_webhook_signature", "Webhook signature is invalid")
        try:
            event = json.loads(payload)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(400, "invalid_webhook", "Webhook payload is invalid") from exc
        if not isinstance(event, dict):
            raise ApiError(400, "invalid_webhook", "Webhook payload is invalid")
        return event

    def refund(self, payment_id: str, amount_cents: int, idempotency_key: str) -> str:
        return self._id("refund", f"{payment_id}:{amount_cents}:{idempotency_key}")

    def status_lookup(self, external_id: str) -> str:
        return "simulated" if external_id.startswith("demo_") else "not_found"


class StripeConnectTestProvider:
    """Stripe-hosted test Checkout using a destination charge and platform fee."""

    def __init__(
        self,
        secret_key: str,
        webhook_secret: str,
        success_url: str,
        cancel_url: str,
    ) -> None:
        if not secret_key.startswith("sk_test_"):
            raise ApiError(503, "stripe_test_key_required", "Stripe test mode is required")
        self.secret_key = secret_key
        self.webhook_secret = webhook_secret.encode()
        self.success_url = success_url
        self.cancel_url = cancel_url

    def lesson_checkout(
        self,
        lesson_id: UUID,
        amount_cents: int,
        commission_cents: int,
        currency: str,
        connected_account_id: str,
        idempotency_key: str,
        existing_session_id: str | None = None,
    ) -> CheckoutResult:
        """Create or recover one Stripe Checkout session without accepting client money data."""
        headers = {"Authorization": f"Bearer {self.secret_key}"}
        try:
            with httpx.Client(timeout=15.0) as client:
                if existing_session_id:
                    response = client.get(
                        f"https://api.stripe.com/v1/checkout/sessions/{existing_session_id}",
                        headers=headers,
                    )
                else:
                    fields = {
                        "mode": "payment",
                        "success_url": self.success_url,
                        "cancel_url": self.cancel_url,
                        "line_items[0][quantity]": "1",
                        "line_items[0][price_data][currency]": currency.lower(),
                        "line_items[0][price_data][unit_amount]": str(amount_cents),
                        "line_items[0][price_data][product_data][name]": (
                            f"TutorMatch lesson {lesson_id}"
                        ),
                        "payment_intent_data[application_fee_amount]": str(commission_cents),
                        "payment_intent_data[transfer_data][destination]": connected_account_id,
                        "payment_intent_data[metadata][lesson_id]": str(lesson_id),
                        "metadata[lesson_id]": str(lesson_id),
                    }
                    response = client.post(
                        "https://api.stripe.com/v1/checkout/sessions",
                        headers={**headers, "Idempotency-Key": idempotency_key},
                        data=fields,
                    )
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ApiError(
                502, "stripe_checkout_failed", "Stripe Checkout could not be started"
            ) from exc
        if not isinstance(payload, dict) or not payload.get("id") or not payload.get("url"):
            raise ApiError(
                502,
                "stripe_checkout_failed",
                "Stripe returned an invalid Checkout session",
            )
        return CheckoutResult(
            checkout_id=str(payload["id"]),
            mode="stripe_test",
            amount_cents=amount_cents,
            currency=currency,
            status=str(payload.get("payment_status", "unpaid")),
            checkout_url=str(payload["url"]),
        )

    def verify_webhook(self, payload: bytes, signature: str) -> dict[str, object]:
        """Verify Stripe's timestamped v1 signature over the exact request bytes."""
        parts = parse_qs(signature.replace(",", "&"), keep_blank_values=True)
        timestamp = (parts.get("t") or [""])[0]
        signatures = parts.get("v1", [])
        if (
            not timestamp.isdigit()
            or abs(int(time.time()) - int(timestamp)) > 300
            or not signatures
        ):
            raise ApiError(400, "invalid_webhook_signature", "Webhook signature is invalid")
        signed_payload = f"{timestamp}.".encode() + payload
        expected = hmac.new(self.webhook_secret, signed_payload, hashlib.sha256).hexdigest()
        if not any(hmac.compare_digest(expected, candidate) for candidate in signatures):
            raise ApiError(400, "invalid_webhook_signature", "Webhook signature is invalid")
        try:
            event = json.loads(payload)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(400, "invalid_webhook", "Webhook payload is invalid") from exc
        if not isinstance(event, dict):
            raise ApiError(400, "invalid_webhook", "Webhook payload is invalid")
        return event

    def status_lookup(self, external_id: str) -> str:
        return "unknown"


def subscription_period(now: datetime | None = None) -> datetime:
    """Return the demo monthly entitlement end without promising calendar-month semantics."""
    return (now or datetime.now(UTC)) + timedelta(days=30)


def signed_demo_event(event: dict[str, object], secret: str) -> tuple[bytes, str]:
    """Create canonical test/demo bytes and signature."""
    payload = json.dumps(event, separators=(",", ":"), sort_keys=True).encode()
    return payload, hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
