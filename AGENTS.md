# TutorMatch AI contributor guide

`plan.md` is the authoritative product and technical specification. Keep the product a Next.js + FastAPI modular monolith; do not add services, live payments, scraped content, or AI dependencies to the critical path.

## Commands

- Backend setup: `cd backend && python -m pip install -r requirements-dev.txt`
- Backend checks: `cd backend && python -m pytest -q && python -m ruff check .`
- Migrations: `cd backend && python -m alembic upgrade head`
- Frontend setup: `cd frontend && npm ci`
- Frontend checks: `cd frontend && npm run lint && npm run typecheck && npm run test && npm run build`
- Browser tests: `cd frontend && npx playwright test`
- Infrastructure: `docker compose up -d db`

## Boundaries

- Store money as integer cents and timestamps in UTC. Present commission boundaries in Asia/Singapore.
- All private API operations authenticate and authorise server-side. Demo identity headers are accepted only when `APP_ENV=demo` or `test`.
- Public tutor projections never include phone numbers, exact addresses, identity documents, or private auth identifiers.
- Only reviewed, rights-cleared questions may appear in worksheets. Do not fetch arbitrary URLs or expose permanent object paths.
- Payment provider defaults to the deterministic demo adapter. Production refuses demo payment mode.
- Expected API errors use `{code,message,request_id}`.

## Acceptance criteria

Complete each phase only after its targeted tests, lint/type checks, build, diff review, and `docs/progress.md` update. A skipped, mocked, device-only, credential-dependent, or Docker-dependent check is not verified and must be labelled. Preserve negative authorisation, IDOR, boundary-time, idempotency, and responsive browser tests.
