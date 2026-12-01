# TutorMatch AI

A hackathon prototype for Singapore families and tutors: rights-aware practice-paper generation, explainable tutor matching, and clearly labelled simulated S$5 subscriptions. `plan.md` is the authoritative specification.

## Local setup

1. Copy `.env.example` to `.env` and keep demo settings for local fictional data.
2. Start PostgreSQL: `docker compose up -d db`.
3. Backend: `cd backend`, install `python -m pip install -r requirements-dev.txt`, run `python -m alembic upgrade head`, then `python -m uvicorn app.main:app --reload`.
4. Frontend: `cd frontend`, run `npm ci`, then `npm run dev`.
5. Open `http://localhost:3000`. The API docs are at `http://localhost:8000/docs`.

Demo identity is isolated from production and uses `X-Demo-User: parent|parent-b|tutor|tutor-jun|tutor-nadia|admin`. See [docs/demo.md](docs/demo.md) for the walkthrough. No card details or real student information are collected.

The working slices are: rights-aware paper/worksheet generation, explainable tutor matching, placement/lesson completion, fixed-price simulated subscriptions, commission/refund ledger reconciliation, and a disabled-by-default optional assessment API. See [docs/api.md](docs/api.md), [docs/progress.md](docs/progress.md), and [docs/threat-model.md](docs/threat-model.md).

For Vercel deployment backed by Supabase PostgreSQL and private Storage, follow [deployment.md](deployment.md). It covers both a single project with Vercel Services and the two-project fallback, with safe environment templates. The guarded deployment seed requires an explicit Supabase project ref and never resets shared data.

For the hackathon-only Stripe Connect test checkout for completed lessons, follow [docs/stripe-hackathon.md](docs/stripe-hackathon.md). The S$5 subscription remains simulated.

See [docs/first-100-report.md](docs/first-100-report.md) for the auditable first S$100 gross-revenue combinations and recommended launch experiment.

## PWA install

- Chrome/Edge desktop or Android: use the browser's Install action when served over HTTPS (localhost is accepted for development).
- iOS/iPadOS Safari: Share, then Add to Home Screen. Universal install prompts are not promised.
- Offline mode caches only the public landing shell and static assets. API responses, profiles, PDFs, billing, downloads, and private pages remain network-only.

## Architecture and limits

Next.js App Router calls the FastAPI `/api/v1` modular monolith backed by PostgreSQL. Local adapters support demo auth, private artifact storage, and deterministic payments. Production requires Supabase JWT/JWKS, private Storage, legal/safeguarding review, rights review, real provider validation, and secrets configured by the host.

This repository does not claim complete curriculum coverage, verified real tutors, market traction, a deployed public URL, native-app behaviour, or production readiness.
