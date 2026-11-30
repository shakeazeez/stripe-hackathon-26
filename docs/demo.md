# Demo runbook

All identities and content are fictional. Demo checkout never asks for a card and never moves money.

## Start

1. Copy `.env.example` to `.env`.
2. Run `docker compose up -d db`.
3. From `backend`, run `python -m alembic upgrade head`, `python -m app.scripts.seed_demo`, then `python -m uvicorn app.main:app --reload`.
4. From `frontend`, run `npm ci` and `npm run dev`.
5. Open `http://localhost:3000`.

Reset is restricted to `APP_ENV=demo|test`: `python -m app.scripts.seed_demo --reset`. Never point reset at production data.

## Five-minute walkthrough

1. Home: show the two product paths and the explicit fictional/demo boundary.
2. Papers: use the subscribed `parent-b` persona, choose Primary 5 Mathematics/Fractions, generate and download the original reviewed PDF.
3. Tutors: submit requirements without an assessment, explain compatibility versus the separately disclosed Plus priority, request Aisha, accept as the fictional tutor, then complete the lesson with both confirmations.
4. Pricing: activate the S$5 parent simulation. Point out that the browser sends no price or role and there is no card form.
5. API/docs: show the owner checks, PostgreSQL no-overlap constraint, payment ledger and test results in `docs/progress.md`.

The optional assessment API is disabled by default (`ASSESSMENT_ENABLED=false`). Enabling it exposes parent-owned objective diagnostics; it is never required for matching or worksheets.

## Personas

- `parent`: unsubscribed parent used for matching and checkout.
- `parent-b`: subscribed parent used for worksheet generation.
- `tutor`: Aisha R., free tutor.
- `tutor-jun`: Jun Liang, active Tutor Plus example.
- `tutor-nadia`: ineligible examples for hard-filter tests.
- `admin`: import/administration probe only.

## Honest limitations

There is no live Stripe/Supabase/deployment integration, complete curriculum corpus, real tutor verification, real-user data, payout, escrow, dispute flow or production legal/compliance approval. Test-mode Stripe CLI and physical iOS/Android installation remain unverified because credentials/devices were not provided.
