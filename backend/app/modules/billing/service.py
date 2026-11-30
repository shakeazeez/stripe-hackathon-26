"""Provider-neutral billing rules with an isolated, non-charging demo adapter."""

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID, uuid5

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


def subscription_period(now: datetime | None = None) -> datetime:
    """Return the demo monthly entitlement end without promising calendar-month semantics."""
    return (now or datetime.now(UTC)) + timedelta(days=30)


def signed_demo_event(event: dict[str, object], secret: str) -> tuple[bytes, str]:
    """Create canonical test/demo bytes and signature."""
    payload = json.dumps(event, separators=(",", ":"), sort_keys=True).encode()
    return payload, hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
