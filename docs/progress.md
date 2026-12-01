# Implementation progress

## Milestones

| Phase | Scope | Status |
|---|---|---|
| A | Foundation, shared schema/contracts, responsive PWA, demo auth | Complete - verified 2026-11-30 |
| B | Rights-aware resources and deterministic PDF worksheets | Complete - verified 2026-11-30 |
| C | Tutor matching, placement lifecycle, commission ledger | Complete - verified 2026-11-30 |
| D | Demo subscription/payment provider and entitlements | Complete - verified 2026-11-30 |
| E | Optional assessment behind a disabled feature flag | Complete - verified 2026-11-30 |
| QA | Threat model, dependency review, full unit/integration/E2E gate | Complete with recorded external limits - verified 2026-11-30 |

## Test log

Commands, exit codes, screenshots, blockers, and remaining work are appended after each phase. No phase is complete until its gate is recorded here.

## Phase A - foundation and responsive PWA

Implemented the Next.js/Tailwind public shell, accessible navigation and states, public-only service worker, install manifest/icons, strict configuration, isolated demo auth, stable error envelope, full shared SQLAlchemy schema, initial Alembic migration, CI, and contributor/setup contracts.

Verification on 2026-11-30:

- `python -m pytest -q` - exit 0, 4 passed (one upstream warning).
- `python -m ruff check .` - exit 0.
- SQLite migration downgrade/base/upgrade - exit 0.
- PostgreSQL 17 container health plus `python -m alembic upgrade head` - exit 0, revision `a6fe306efabe` at head.
- `npm run lint`, `npm run typecheck`, `npm run test`, `npm run build` - all exit 0; 1 Vitest test passed and 9 static routes built.
- `npm audit --omit=dev` - exit 0, 0 production vulnerabilities. The full dev tree reports vulnerabilities inherited through testing tooling and remains for the final dependency audit.
- `npx playwright test` - exit 0, 12 passed across 360, 390, 768 and 1440px projects. Keyboard skip-link, CTAs, overflow and manifest contract checked.
- Visual captures under `frontend/test-results/.../landing-*.png` inspected at all four widths: no clipping, overlap, horizontal overflow, or illegible text observed.

Manual/device limits: actual iOS Add to Home Screen, Android install prompt, HTTPS hosting, service-worker update across deployed versions, Safari keyboard behaviour, and external-network access are not verified because no device or deployment credentials/public URL were provided. These remain explicitly unverified, not complete.

## Phase B - academic repository and paper generation

Implemented all target level catalogue rows (P1-P6 and S1-S5 G1/G2/G3), representative original Primary 5 Mathematics content, honest coverage counts, restricted-record exclusion, indexed filters/pagination, a schema-validating admin import CLI with duplicate detection/dry-run rollback, deterministic duplicate-free selection, immutable snapshots, owner/entitlement checks, HMAC-expiring downloads, ReportLab papers, and a responsive library/builder flow.

Verification on 2026-11-30:

- `python -m pytest -q` - exit 0, 9 passed. Tests cover filters, invalid combinations, restricted exclusion, free-user denial, cross-owner IDOR, deterministic no-duplicate generation, insufficient pool, answer/solution extraction, signed expiry, and valid PDF bytes.
- `python -m ruff check .` - exit 0.
- PostgreSQL demo seed run twice - exit 0 and idempotent. An initial FK ordering failure found only on PostgreSQL was fixed with explicit parent flushes.
- `python -m app.scripts.import_questions tests/fixtures/import-question.json --dry-run` against PostgreSQL - exit 0; one record validated and transaction rolled back.
- Frontend lint, strict typecheck, Vitest and production build - exit 0.
- Full `npx playwright test` - exit 0, 16 passed across 360/390/768/1440. The subscribed demo parent generated a paper and downloaded `%PDF` bytes at every width.
- Generated `backend/tmp/pdfs/test-worksheet.pdf` reopened with pypdf: 3 pages; prompt, answer key, and worked solutions present. All pages rendered with PyMuPDF and visually inspected with no clipping, overlaps, broken glyphs, or page-break faults. System Poppler (`pdfinfo`/`pdftoppm`) was unavailable, so the PDF skill fallback is explicitly recorded.
- Resource page screenshots at all four widths inspected. Form controls remain at least 44px, mobile cards stack, desktop uses two columns, and the ready/download state remains readable.

Remaining Phase B limits: seed coverage is intentionally representative, not complete; diagram rendering is supported in the schema but no reviewed demo diagram asset is seeded; private Supabase Storage signing is not credential-verified, so the local HMAC/private-directory adapter is the tested path.

## Phase C - explainable matching and placements

Implemented strict eligibility filtering, weighted and explainable compatibility, separately disclosed Tutor Plus priority, parent-owned match history, tutor profile/availability updates, placement transitions, two-party lesson completion, frozen 28-day commission policy, and database-enforced no-overlap booking intervals.

Verification on 2026-11-30:

- Backend targeted and full suites passed. Coverage includes optional-assessment absence, hard level/subject/budget constraints, stable ranking, disclosed boost, expired boost removal, role/owner denial, state transitions, sequential overlap, exact window boundary, and 1/2/3/4-week totals.
- PostgreSQL migration `888bb56467d5` passed upgrade; SQLite clean downgrade/upgrade passed using batch mode. PostgreSQL exclusion constraint rejected an overlapping lesson (`1 passed`).
- Frontend lint, typecheck, Vitest and production build passed.
- Full Playwright gate at this phase: 21 passed and 3 intentional mobile/tablet skips for the desktop-only long actor-switch flow. Match UI and complete parent → tutor acceptance → two-party completion flow passed; matching screens passed at 360/390/768/1440.

## Phase D - subscriptions and payment ledger

Implemented the `PaymentProvider` protocol and deterministic no-charge demo adapter, fixed server-owned S$5 price, parent/tutor entitlements, explicit demo status, lesson checkout from frozen server amount, integer-cent commission ledger, HMAC raw-body webhook verification, unique replay inbox, out-of-order subscription protection, proportional partial/full refund reversals, idempotency and demo action limits. Production configuration rejects demo auth/payments.

Verification on 2026-11-30:

- Full backend suite after Phase D/E: `25 passed, 1 skipped` (the skip is the PostgreSQL-only test when its explicit URL is absent from the fast SQLite run). The same PostgreSQL test passed separately against PostgreSQL 17.
- Billing adapter tests cover untrusted client price/role fields, both roles, forged signatures, duplicate events, older event suppression, failed event denial, server amount, idempotent lesson checkout, refund reconciliation and unsafe production rejection.
- Initial four-worker browser checkout exposed a concurrent first-insert unique-key race. The endpoint now resolves the deterministic already-committed subscription; rerun passed `4 passed` across all responsive projects.
- Billing screenshots were inspected. Desktop layout is clean; mobile content stacks without horizontal overflow. A full-page screenshot created a known fixed-header/skip-link capture artifact, so final visual capture uses the real viewport at scroll position zero.

Live Stripe Billing/CLI/Connect, real card collection, payouts, fees, disputes and provider-authoritative status lookup are intentionally unverified because credentials and policy approvals were not provided.

## Phase E - optional assessment

Implemented reviewed objective-question snapshots with no answer leakage, deterministic grading, topic scores with explicit sample sizes, parent ownership/history/delete, and reviewed-explanation fallback. The entire route set is disabled by default and neither matching nor worksheets depends on it.

Verification on 2026-11-30:

- Tests cover disabled/skip behaviour, no answer leakage, exact grading, cross-parent denial, owner history/deletion and timeout fallback.
- No LLM is required or called. This avoids placing an unreviewed model in the educational or matching critical path.

## Final QA and security closure

Verification on 2026-11-30:

- Final backend: Ruff format/check exit 0; pytest `25 passed, 1 skipped`; `pip check` reports no broken requirements. PostgreSQL 17 migration/seed and the exclusion-constraint test pass separately (`1 passed`).
- Final frontend: ESLint, strict TypeScript, Vitest and Next production build exit 0. Ten static routes build, including billing. `npm audit --audit-level=high` reports 0 vulnerabilities after upgrading Vitest/Vite/plugin-react and committing the lockfile.
- Final Playwright: `25 passed, 3 skipped`, no failures or retries, across 360/390/768/1440. The three skips are the deliberately desktop-only duplicate executions of the long actor-switch placement flow; mobile matching, resources, billing, navigation and manifest tests all execute.
- Visual captures for landing, resources, matching and billing were reviewed. Billing viewport captures have no clipping or horizontal overflow; fixed mobile bottom navigation remains visible. The small black `N` badge in local screenshots is Next.js' development indicator, not product UI or a production-build artifact.
- The final browser pass found and fixed an intermittent signed-download parser defect: raw HMAC bytes were previously separated with a byte that could appear inside the signature. Tokens now use independent base64url payload/signature segments, with a 200-token regression test.
- `git diff --check` produced no whitespace errors. A repository scan found no Stripe live/test keys, populated Supabase service-role value or private-key blocks. `docs/threat-model.md` records controls and residual risk.

External/manual limits remain: no public HTTPS deployment, live Supabase project/private Storage verification, Stripe test credentials/CLI/Connect, physical iOS/Android install, real tutor verification, complete curriculum/rights audit, backup restore, monitoring, PDPA/safeguarding/legal review or live payout/dispute flow was available. These are explicitly unverified and block production claims.

## Vercel and Supabase deployment preparation

Implemented on 2026-12-01:

- Added `vercel.toml` for same-origin Next.js/FastAPI services and a Python 3.12 FastAPI entrypoint.
- Added Supabase transaction-pooler settings with prepared statements disabled and a one-connection warm-instance pool; Alembic now accepts a separate direct/session-pooler migration URL.
- Added private local/Supabase artifact adapters. Worksheet PDFs render in memory, upload to a private bucket and download only after the existing owner-scoped HMAC token is verified.
- Added migration `c3d14a9e2f01`, enabling RLS without public policies on all 21 application tables. The PostgreSQL test verifies every SQLAlchemy table has RLS enabled.
- Added guarded `python -m app.scripts.seed_deployment --project-ref ...`. It checks the exact Supabase project ref and migration head, refuses SQLite/non-demo configuration, performs no reset and creates/uploads only fictional demo values.
- Added root `deployment.md`, environment inventory, CI entrypoint/TOML checks and explicit secret scoping.

Verification:

- Backend Ruff format/check: exit 0. Fast suite: `28 passed, 2 skipped`; both PostgreSQL-specific tests passed separately (`2 passed`).
- SQLite clean migration upgrade → downgrade → upgrade: exit 0 through `c3d14a9e2f01`.
- PostgreSQL 17 migration: exit 0. Direct catalog query reported 21 RLS-enabled application tables.
- Frontend ESLint, strict TypeScript, Vitest and Next production build: exit 0. Full Playwright after the storage refactor: `25 passed, 3 intentional skips` across 360/390/768/1440.
- `npm audit --audit-level=high`: 0 vulnerabilities. `vercel.toml` parses with Python `tomllib`, and `backend/main.py` imports the FastAPI app successfully.
- Vercel CLI 68.0.0 was available. `vercel build --yes` reached the CLI but stopped with `login_required`; no Vercel token/account approval was available, so a remote Vercel build and public URL remain explicitly unverified.
- No Supabase credentials/project were supplied. Supabase Storage is covered by adapter contract tests and PostgreSQL RLS by the local PostgreSQL gate, but a live bucket upload/download and Supabase-hosted migration remain unverified until the operator follows `deployment.md`.
- Remote GitHub Actions run `46469596401` passed both jobs after CI installed the backend dependencies required by Playwright. The backend migration/seed/lint/entrypoint/test gate passed; the frontend lint/typecheck/unit/build/audit gate and full Playwright gate passed. The preceding run exposed the missing CI dependency with `ModuleNotFoundError: reportlab`; commit `e335dad` fixed the workflow rather than suppressing the browser test.

## Parent, tutor and learner Playwright journeys

Expanded on 2026-12-01:

- Added durable Playwright coverage for demo parent/tutor identity separation, missing/unknown authentication, and the deliberate rejection of a direct child login. The browser confirms that the parent selects the learner's curriculum level without collecting a child's email or direct account details.
- Covered tutor public-profile editing, preservation of server-owned verification state, private-field exclusion, valid availability replacement, overlapping-availability rejection, and parent denial on tutor-only mutations.
- Covered parent-only matching, cross-parent match isolation, parent placement request, wrong-role and wrong-tutor denial, requested-tutor acceptance, two-party lesson confirmation, participant placement visibility, tutor decline, and invalid accept-after-decline.
- Targeted actor suite: `4 passed, 12 intentional viewport skips`; ESLint and strict TypeScript passed. The skips avoid repeating viewport-independent API contracts in four projects.
- Full Playwright suite: `29 passed, 15 intentional skips` across 360, 390, 768 and 1440. Existing responsive landing, billing, matching and resource flows still execute at every width; the long actor transition flows execute once on desktop against the same browser-managed application stack.
- A separate headless Python Playwright pass exercised mobile parent matching and desktop parent request -> tutor acceptance -> two-party completion. It found no browser console errors or horizontal overflow. Mobile and desktop captures were visually reviewed; the fixed-navigation duplication visible only in stitched full-page captures is a Playwright screenshot artifact, not observed in the real viewport.

Known boundary: public parent/tutor registration and production account provisioning are not implemented as a browser flow. The public demo intentionally uses fictional seeded personas, and a student is not an independent actor. Live Supabase signup/JWT provisioning remains unverified because no configured Supabase Auth project or test credentials were supplied; the new tests verify the supported demo contract rather than claiming production registration works.

## First S$100 revenue analysis

Added on 2026-12-01:

- Added `docs/first-100-report.md`, distinguishing fastest theoretical calendar time, fewest revenue events and exact four-lesson combinations instead of presenting one unsupported forecast as universally fastest.
- The report uses implemented values: S$5 subscriptions, 25% commission during the first 28 days, and fictional seeded lesson rates of S$40/S$45/S$60. It labels all scenarios as gross revenue before fees, refunds, taxes and costs, and records that simulated demo payments are not sales.
- Added `backend/tests/test_first_100.py` to bind the documented arithmetic to the application price constant and commission function. It verifies 20 subscriptions, the four-S$100-lesson benchmark, all three exact seeded four-lesson hybrid paths, and the minimum seeded placement-only lesson counts.
- Backend Ruff format/check passed. Full backend suite: `31 passed, 2 skipped`; the skips remain the explicitly separate PostgreSQL-only gates when their URL is absent from the fast SQLite run.

## Vercel and Supabase operator guide update

Updated on 2026-12-01:

- Reworked `deployment.md` into a macOS/Linux runbook with Supabase project setup, serverless vs migration connection strings, one-time migration/seed, environment-variable placement, smoke checks and rollback notes.
- Documented both the single-project Vercel Services path and the two-project fallback because Services availability can vary by account. The current Vercel docs describe Services as beta.
- Added `API_ORIGIN` support to the frontend Content Security Policy so the separate-project API host can be called without broadening allowed origins. The backend CORS allow-list remains an exact frontend origin.
- Linked the deployment guide from the README with both layouts described.

Verification: no tests or hosted deployment were run for this documentation/configuration update. Live Vercel account eligibility and Supabase credentials remain unavailable; follow the runbook to verify those account-specific steps.

## Supabase-native PostgreSQL URL support

Updated on 2026-12-01:

- Backend settings now accept Supabase's unmodified `postgresql://` URLs (and the common `postgres://` alias) and select the installed Psycopg driver internally for both runtime and migration connections.
- Alembic URL configuration now preserves percent-encoded password characters through ConfigParser interpolation.
- Updated `deployment.md` examples so operators can paste Supabase connection strings without changing the URL scheme.

Verification: tests and live Supabase migration were not run for this change. Use the operator steps and credentials from the deployment guide to verify against the intended Supabase project.

## Supabase Storage API key compatibility

Updated on 2026-12-01:

- Supabase Storage now sends legacy JWT `service_role` keys in both `apikey` and `Authorization: Bearer` headers, while sending new opaque `sb_secret_…` keys only in `apikey` as required by Supabase's current API-key guidance.
- Storage setup errors now include a short response body so provider-side HTTP 400 details are visible without printing request credentials.
- Updated deployment guidance to accept either elevated server-side key and reject publishable/anon keys for storage administration.

Verification: no tests or live Storage API call were run. After applying the code change, rerun the idempotent deployment seed; database rows already committed by the first seed attempt are preserved.

## Supabase Storage missing-bucket response handling

Updated on 2026-12-01:

- The deployment seed now treats Supabase's Storage response `{statusCode: "404", code: "NoSuchBucket"}` wrapped in HTTP 400 as a missing bucket, then creates the configured private bucket.
- Other lookup errors continue to fail with the provider's short response detail for diagnosis.

Verification: no tests or live Supabase Storage call were run. Rerun the guarded seed command; it can continue from the already committed fictional database rows.

## Vercel environment templates

Added on 2026-12-01:

- Added a backend-only environment template and separate Next.js templates for Vercel Services and two-project layouts.
- Templates contain placeholders only and explicitly exclude the migration-only database URL. Linked them from the deployment guide and README.

Verification: no tests or Vercel deployment were run. The partner must replace placeholders with the project's Supabase values in Vercel's environment settings; no secrets were added to the repository.

## Vercel Python dependency discovery

Updated on 2026-12-01:

- Declared the pinned backend runtime dependencies in `backend/pyproject.toml`, which Vercel selects alongside the configured FastAPI entrypoint.
- Added a regression test that keeps the Vercel manifest aligned with `backend/requirements.txt`.
- This addresses the hosted `ModuleNotFoundError: No module named 'fastapi'` observed before application startup.

Verification: backend pytest reports `32 passed, 2 skipped`; Ruff passes; `uv sync --dry-run --no-dev` resolves FastAPI and all runtime dependencies under Python 3.12. A new Vercel deployment is still required before the hosted fix can be marked verified.

## PostgreSQL worksheet selection compatibility

Updated on 2026-12-01:

- Replaced a full-row `SELECT DISTINCT` over questions with an ID subquery, preserving duplicate-free multi-topic selection without asking PostgreSQL to compare the `diagram_refs` JSON column.
- Added a PostgreSQL-dialect SQL regression test for the worksheet candidate query.

Verification: the previously failing one-question worksheet request completed with HTTP 201 against the configured Supabase PostgreSQL database and private Storage. Full backend checks are recorded with the change before deployment.

## Stripe Connect hackathon test mode

- Added a test-key-only Stripe Checkout adapter for lesson destination charges, using server-calculated application fees and connected-account destinations. Existing S$5 subscriptions stay on the demo provider.
- Added private connected-account mapping and pending Checkout session persistence, plus verified webhook handling for successful/expired sessions and refund adjustments. Checkout return URLs do not grant paid state.
- Added the frontend test-mode lesson payment action, Vercel API environment placeholders, migration, and setup guide at `docs/stripe-hackathon.md`.
- Provider-contract and API tests verify test-only credentials, server-owned destination-charge fields, signed webhook authority, duplicate safety and paid-state reconciliation without contacting Stripe. Stripe Dashboard access and test credentials were not available, so an actual test Checkout, connected-account transfer and application fee remain explicitly unverified.

Verification: backend pytest reports `36 passed, 2 skipped`; Ruff passes. Frontend lint, typecheck, Vitest and production build pass. The full local Playwright suite reports `29 passed, 15 skipped`, and the focused desktop matching/payment journey reports `2 passed`. The deployed demo adapter was browser-tested separately; Stripe-hosted test Checkout remains optional and credential-dependent.

## Submission story and repeatable public demo

Improved on 2026-12-01:

- Refocused the landing page on the end-to-end TutorMatch and Stripe Connect story: explainable tutor selection, one completed lesson, and a transparent 75% tutor / 25% first-month platform split.
- Added a visible lesson receipt to the completed placement flow. It identifies the connected tutor account, platform commission, server-owned amount/destination and signed-webhook payment authority without claiming that the no-charge demo moved real money.
- Removed the shared-demo lesson collision caused by a hard-coded interval. Demo lesson windows are now deterministically distributed across future hourly slots, and a regression completes the same public placement journey twice in one environment.
- Made the Plus activation demonstrable after another visitor has already activated it by exposing a replayable, idempotent S$5 simulation action.
- Decoupled the worksheet form from the slower reviewed-paper index, so curriculum controls render immediately while the library continues loading.
- Returned the initial short-lived, owner-scoped worksheet download URL from creation, removing a separate token request while keeping the refresh endpoint for compatibility.

Verification:

- Backend: `36 passed, 2 skipped`; Ruff passes. The two skipped checks are the separately configured PostgreSQL-only gates.
- Frontend: ESLint, strict TypeScript, Vitest and the Next.js production build pass.
- Full Playwright: `31 passed, 21 intentional skips` across 360, 390, 768 and 1440 widths. Viewport-independent actor transitions and the longer repeated-placement/resource timing cases run only in the configured desktop project.
- Desktop payment and mobile landing captures were visually reviewed. The payment split and demo boundary remain legible at the tested sizes.
- Hosted Vercel and Stripe-hosted Checkout behavior were not rerun for this local change set; deployment is still required before those environments can be marked verified.
