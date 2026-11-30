# Architecture and product decisions

## D-001 - Modular monolith and demo-first adapters

- Status: accepted for hackathon prototype
- The frontend is one Next.js application and the backend one FastAPI application.
- PostgreSQL is authoritative; SQLite may be used only for fast unit/API tests that do not assert PostgreSQL locking or exclusion semantics.
- Storage, authentication, and payments sit behind narrow adapters. Local/demo adapters are explicit and production startup rejects unsafe demo configuration.

## D-002 - Proposed commission month

- Status: assumption pending product-owner confirmation
- The initial commission window is the half-open interval `[first_completed_service_time, +28 days)` in Asia/Singapore.
- Rate and window are frozen on the placement. Commission is 25%, rounded half-up per eligible paid lesson. Refunds append reversing ledger entries.

## D-003 - Seeded educational content

- Status: accepted for public demo
- Seed content is original fictional content labelled `original-demo`, reviewed, and rights-cleared. Coverage is representative rather than complete.
- Restricted records remain filterable only for administration and never appear in public downloads or worksheet selection.

## D-004 - Visual direction

- Status: accepted
- The UI uses an annotated-exercise-book language: paper, navy ink, a red-pencil margin, and jade success cues. The hero's live match sheet is the single signature element.
- System font stacks avoid runtime font fetches. Touch targets are at least 44px and reduced motion is respected.

## D-005 - Authentication in demo and production

- Status: accepted with production blocker
- Demo/test accepts short-lived seeded persona tokens through an isolated adapter and never real data. Production requires Supabase issuer, audience, and JWKS configuration and rejects demo tokens.
- Roles are loaded from the application database, not trusted from JWT claims.

## D-006 - Demo billing and settlement

- Status: accepted for prototype; live provider blocked
- A narrow `PaymentProvider` protocol owns subscription checkout, lesson checkout, webhook verification, refund and status lookup. `DemoPaymentProvider` returns deterministic identifiers and never collects card data or transfers money.
- S$5 and SGD are server constants. Lesson amount, 25% commission and the 28-day half-open window come from frozen server state. Refunds append proportional reversing entries.
- The demo checkout immediately simulates success for judging. Production must rely only on verified provider state; redirect success never grants access.

## D-007 - Optional assessment

- Status: implemented but disabled by default
- Objective, reviewed questions are snapshotted without answers, graded deterministically and parent-owned. Results state sample size and make no mastery/diagnostic claim.
- Matching and worksheet generation do not depend on the flag or assessment history. There is no live LLM dependency; reviewed explanations are the fallback.

## D-008 - Demo rate limiting

- Status: accepted for single-process demo only
- Payment demo actions use a small in-process fixed-window limiter. Production/multi-instance deployments require a shared gateway or datastore-backed limiter for billing, matching, generation and downloads.

## D-009 - Vercel Services and Supabase deployment

- Status: accepted for the public hackathon demo
- Next.js and FastAPI deploy as separate services in one Vercel project with same-origin `/api/*` routing. Python 3.12 is pinned for the API service.
- Runtime SQL uses the Supabase transaction pooler with prepared statements disabled and a one-connection application pool. Alembic uses a separate direct/session-pooler URL.
- PDFs use a private Supabase Storage bucket through a backend-only service-role adapter. Application tables enable RLS without public policies so Supabase Data API access is deny-by-default.
- Migrations are an explicit operator step, never a Vercel build hook. The deployment seed requires a matching project ref and performs no destructive reset.

## Unresolved production decisions

- Confirm 28 days versus calendar month.
- Confirm payment-processing fee allocation and Stripe Connect availability/flow in Singapore.
- Complete paper distribution-rights review and exact curriculum coverage audit.
- Complete privacy, safeguarding, tutor verification, dispute, deletion/export, and legal review.
- Select and verify live Stripe Billing/Connect flow; configure authoritative out-of-order subscription lookup.
- Replace in-process limits with shared enforcement and complete Supabase RLS/private Storage tests.
