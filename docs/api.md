# HTTP API contract

Base path: `/api/v1`. JSON uses snake_case. Dates are ISO 8601 UTC. Money is integer cents with explicit currency. Errors are always:

```json
{"code":"stable_code","message":"Safe human-readable message","request_id":"uuid"}
```

## Identity

Production uses `Authorization: Bearer <Supabase JWT>`. Isolated demo/test mode additionally accepts `X-Demo-User: parent|parent-b|tutor|tutor-jun|tutor-nadia|admin`. Roles are resolved from server-owned identities. There is deliberately no child/student login: learner criteria and optional student profiles remain parent-managed.

## Phase A

- `GET /health` - liveness, no database dependency.
- `GET /ready` - readiness including database connectivity.
- `GET /me` - authenticated safe user projection.
- `GET /admin/ping` - admin-only authorisation probe.

## Phase B

- `GET /curriculum`, `GET /topics`, `GET /papers`, `GET /papers/{id}`.
- `POST /papers/{id}/download` - entitlement checked, short-lived download response.
- `POST /worksheets`, `GET /worksheets/{id}`, `POST /worksheets/{id}/download`.
- `POST /worksheets` returns `409 insufficient_question_pool` with `available_count` detail when the reviewed pool is too small.

## Phase C

- `GET /tutors`, `GET /tutors/{id}`, `PATCH /tutors/me`, `PUT /tutors/me/availability`.
- `POST /matches`, `GET /matches/{id}`.
- `POST /placements`, `GET /placements/me`, and placement transition routes `accept`, `decline`, `end`.
- `POST /placements/{id}/lessons`, `POST /lessons/{id}/complete`.

## Phase D

- `GET /billing/status`, `POST /billing/subscription/checkout`, `POST /billing/portal`.
- `POST /lessons/{id}/checkout`, `POST /billing/webhook`.
- Demo-only mutations execute only in demo/test mode and otherwise return `404`. Clients cannot submit prices or commission rates.
- Subscription checkout body is `{idempotency_key}` and always uses server-owned `500` cents/`SGD`. The demo result is labelled `simulated_succeeded` and never represents a charge.
- Lesson checkout is parent-owned, requires a completed lesson, is idempotent per lesson and returns gross/commission/tutor-share cents.
- When `LESSON_PAYMENT_PROVIDER=stripe`, lesson checkout creates a hosted Stripe test Checkout destination charge. The signed Stripe webhook records payment; returning from Checkout does not mark a lesson paid. Subscription checkout remains on the demo adapter.
- Demo webhook requires `X-Demo-Signature = HMAC-SHA256(raw_body)`. Supported events are `subscription.updated`, `subscription.deleted` and `payment.refunded`; event IDs are unique and older subscription state cannot overwrite newer state.

## Phase E (feature flagged)

- `POST /assessments`, `GET /assessments`, `GET /assessments/{id}`.
- `POST /assessments/{id}/submit`, `DELETE /assessments/{id}`.
- All routes are parent-owned and return `404 feature_disabled` unless `ASSESSMENT_ENABLED=true`. Creation never returns answers. Submission requires exactly one answer per snapshotted question and returns deterministic grading plus topic sample sizes.
