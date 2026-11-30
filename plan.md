# TutorMatch AI — Hack the Halls implementation plan

**Status:** implementation specification, not an implemented or tested application. **Team:** four. **Market:** Singapore primary and secondary education. **Currency:** SGD. **Delivery:** public responsive website and installable PWA.

## 1. Product contract and hackathon constraints

Build two independently accessible features around a shared curriculum and account system:

1. Intelligent tutor matching: parents enter requirements and immediately receive eligible, ranked tutors. A diagnostic assessment is optional, never a gate. Tutors create profiles and accept placements.
2. Academic resources: searchable authorised past-year papers and printable topic-specific practice papers with answers and worked solutions. Parents and tutors may subscribe for S$5/month; subscribed tutors also receive disclosed, bounded priority visibility.

Support Primary 1–6 and Secondary 1–5 where applicable, including G1/G2/G3 and relevant primary subject variants. Do not assume every subject or level combination exists. Model curriculum by year, level, subject and syllabus version; seed representative coverage and label gaps honestly. Support mainstream subjects through data, not hardcoded UI. Do not claim full content coverage until verified.

Hack the Halls asks for one working feature, a credible first S$100, teams of four, and a public live link or downloadable build. Slides must be publicly accessible if used. Attendee voting selects five finalists; each has two minutes; three winners are selected. No Stripe account, real checkout or sales are required. Submission mechanics are pending. Deliver the paper-generation vertical slice first as the guaranteed working feature, then the matching slice. Both are intended deliverables; do not sacrifice the working demo for breadth. No messaging, video, native apps, OCR pipeline or chatbot in the critical path.

## 2. Pricing and business rules (authoritative)

| Capability | Free parent | Free tutor | Parent Plus | Tutor Plus |
|---|---|---|---|---|
| Matching / eligible visibility | Yes | Yes | Yes | Yes |
| Sample resources | Yes | Yes | Yes | Yes |
| Full authorised library and custom papers | No | No | Yes | Yes |
| Disclosed priority visibility | No | No | No | Yes |
| Monthly subscription | S$0 | S$0 | S$5 | S$5 |

Placement commission is 25% of actual completed, paid tuition fees during the initial month of a placement; 0% thereafter. No fee for uncompleted lessons; early termination does not create a minimum charge. Parent pays the agreed tuition price, no matching surcharge. After the first month, direct parent-to-tutor payment is permitted and no platform placement commission is collected. Do not silently deduct processing fees from the promised tutor share; production fee allocation must be agreed before launch. Subscription does not change commission.

Proposed operational definition pending team confirmation: first month = 28 days from first completed lesson, half-open interval [start, end), Singapore timezone. Freeze rate and window on placement; rescheduling does not restart it. A new placement is a genuinely new relationship, not a way to reset fees. Commission is based on lesson service date and net eligible paid amount, not webhook arrival date. Refunds reverse corresponding commission. Store cents as integers, use deterministic rounding (half-up per lesson), and reconcile partial refunds against original allocations. Do not add a separate cap unless product owners approve it.

| Weeks completed at S$100/week | Benchmark agency (50%) | TutorMatch (25%) | TutorMatch tutor share |
|---|---:|---:|---:|
| 1 | 50 | 25 | 75 |
| 2 | 100 | 50 | 150 |
| 3 | 150 | 75 | 225 |
| 4 | 200 | 100 | 300 |
| 5 | 200 | 100 | 400 |

Benchmark is user-provided, not independently verified industry pricing. Automation of filtering, scheduling and settlement may reduce coordination costs; validate this rather than claiming proven profitability. Lower commission attracts tutors; subscriptions provide independent recurring revenue.

First S$100 gross revenue: 20 subscribers × S$5; or one placement at S$100/week for four weeks × 25%; or 5 parent + 5 tutor subscribers plus one S$50/week placement for four weeks. Excludes costs. Recruit tutors through university networks, offer sample worksheets to parents through permitted community channels, interview at least five tutors and five parents if time allows, record consented feedback and willingness to pay; do not invent traction.

## 3. Codex operating instructions

At repository start, read this file and existing AGENTS.md files; inspect available skills and their actual SKILL.md instructions before invoking them. Skill names below are capability descriptions, not claims that a particular skill is installed. Use the matching installed skill when available; otherwise use the documented CLI/library and record fallback. Never install unknown skills or execute untrusted scripts without review. Use official framework/provider documentation for version-sensitive APIs. Pin compatible dependencies and commit lockfiles. Do not assume any plugin, browser, Stripe account or credentials exist.

For every phase: inspect existing code → propose small changes → implement → run targeted tests → run lint/type checks → inspect diff → update `docs/progress.md` with commands, outcomes, blockers and remaining work. Do not mark a phase complete on mocked or skipped tests without labeling them. Never expose secrets, use production payments, or deploy without authorised credentials. Avoid unrelated refactors. Maintain `docs/decisions.md` for assumptions and `docs/api.md` for API contracts. Create root AGENTS.md summarising commands, boundaries and acceptance criteria; do not overwrite existing instructions blindly.

## 4. Architecture and repository

Use Next.js App Router + TypeScript + Tailwind, FastAPI modular monolith + Pydantic, PostgreSQL + SQLAlchemy 2 + Alembic, Supabase Auth and private Storage. Optional pgvector only if retrieval quality requires it. Use an LLM only for optional explanations or reviewed question enrichment; deterministic core must work offline from AI. Stripe Billing and Connect behind adapters; mock provider default for hackathon. Vercel frontend and Render backend are proposed hosts; Supabase managed database. Use Docker Compose for local Postgres; use a local storage adapter and seeded demo auth only in isolated demo mode. No microservices.

```text
/
  AGENTS.md
  plan.md
  README.md
  .env.example
  compose.yaml
  frontend/
    app/ (marketing, auth, dashboard, tutors, resources, billing)
    components/ lib/ public/ tests/
  backend/
    app/main.py
    app/core/ (config, auth, errors, logging)
    app/db/ (models, sessions)
    app/modules/ (users, curriculum, resources, matching, placements, billing, assessments)
    app/integrations/ (storage, payments, llm)
    alembic/ tests/ scripts/
  docs/ (api.md, decisions.md, progress.md, demo.md, threat-model.md)
  .github/workflows/ci.yml
```

Browser → Next.js UI → FastAPI `/api/v1` → PostgreSQL/private storage. Backend validates identity and permissions for every private operation. Prefer same-origin API proxy via Next.js deployment configuration; if cross-origin required, allow only explicit origins, never wildcard credentialed CORS. Generate typed frontend API client from FastAPI OpenAPI or maintain validated shared contracts. Use stable error envelope `{code,message,request_id}`. UTC timestamps internally, Asia/Singapore for presentation and commission boundaries.

## 5. Data model and invariants

UUID primary keys, foreign keys, timestamps, unique constraints, indexes and migrations. Use server-generated identifiers. Store money in cents with currency. Define deletion/retention policies; do not expose private fields in public DTOs.

| Table | Key fields / invariants |
|---|---|
| users | auth subject unique, role parent/tutor/admin; role changes privileged |
| student_profiles | parent owner, alias, level; minimal optional data |
| curriculum_levels | stage, year, subject band, syllabus version |
| subjects, topics | valid curriculum links, stable codes |
| tutor_profiles | owner, public alias, bio, qualifications, verification state, rate, mode, broad area |
| tutor_subjects | tutor, level, subject, expertise topics; unique combination |
| availability | tutor, start/end, timezone; end > start |
| papers | source, year, school label, exam type, level, subject, rights status, private object key |
| questions | paper optional, topic, difficulty, marks, content, answer, solution, diagram refs, rights, review state, immutable version |
| question_topics | question/topic mapping, primary topic |
| worksheets | owner, configuration, question-version snapshots, output object key, status |
| subscriptions | user, provider IDs unique, status, period end, cancellation flag |
| match_requests | parent owner, requirements, optional assessment reference |
| match_results | request, tutor, compatibility, boost, reasons, algorithm version |
| placements | parent, tutor, subject, status, agreed rate, commission rate/window snapshot |
| lessons | placement, scheduled/service time, status, agreed amount, payment state |
| payment_ledger | provider event/payment IDs, gross, commission, tutor share, refunds; append-only adjustments |
| webhook_events | provider/event ID unique, processed status |
| assessments, answers | optional owner-scoped history, question versions, scores |

Index tutor subjects, rates, paper filters, question topics, subscription owner/status, placement participants and lesson times. Use transactions and PostgreSQL exclusion constraint or equivalent locking for overlapping confirmed bookings. Ensure concurrency tests use PostgreSQL, not SQLite alone.

## 6. Phase A — foundation and responsive PWA

**Codex skills:** repository planning, frontend design, accessibility, database migration, browser testing if available.

1. Scaffold apps and environment validation; document exact setup commands. Provide `.env.example` with placeholders only. Configure lint, formatting, type checks and CI.
2. Create landing page with two clear CTAs: Find a tutor / Browse papers. Add pricing, how it works, demo label, privacy and terms placeholders clearly marked as not production legal documents.
3. Create responsive layouts: desktop navigation, mobile bottom navigation where useful, touch targets at least 44px, keyboard focus, accessible labels, loading/empty/error states. Test 360, 390, 768 and 1440px widths.
4. Add manifest (name, short_name, start_url, scope, standalone, theme/background, 192/512 icons including maskable), HTTPS deployment, install guidance for Android/desktop and iOS Add to Home Screen. Service worker caches public static shell only; never cache authenticated API responses, PDFs, payments or private pages. Offline state explains network requirement. Version caches and clear on update; logout clears private client state. Do not promise native features or universal install prompts.
5. Integrate Supabase Auth; verify JWT signature using configured issuer/JWKS or provider-supported verification, audience, expiry and subject. Do not trust client role claims without server authorisation. Demo auth is isolated from production, short-lived and cannot access real data. Guest users can browse sample content and try seeded flows without personal details.

**Test gate:** clean checkout boots; migrations run; health/readiness endpoints work; role checks reject unauthorised requests; responsive screenshots and keyboard navigation checked; manifest valid; install and offline behaviour manually tested on supported browsers; CI passes. Use Playwright/browser skill if installed, otherwise Playwright CLI.

## 7. Phase B — academic repository and paper generation (first vertical slice)

**Codex skills:** data modelling, PDF/document generation, frontend design, browser testing. Read installed PDF skill if available before PDF work; use ReportLab or equivalent server-side renderer, not screenshots of HTML as the sole output.

1. Seed curriculum catalogue for all target levels; seed a small, reviewed set of original or authorised papers/questions across representative levels. Track coverage counts. Never scrape or redistribute papers without rights. Store restricted references separately; exclude them from downloads and generation. Preserve attribution, source and licence. Publicly accessible does not mean commercially reusable.
2. Import structured JSON/CSV through an admin-only CLI with schema validation, duplicate detection, dry-run and transaction rollback. Store PDF/diagram assets in private storage; validate file type, size, object key, checksum and rights. No arbitrary URL fetching or untrusted file uploads in demo.
3. Implement filters by level, subject, topic, year, school and exam type. Use SQL indexed filters first; optional semantic search later. Return pagination and coverage metadata. Free users see samples and previews; backend checks active entitlement before full download.
4. Worksheet form: level, subject, one or more topics, difficulty, count, optional answers/worked solutions. Select reviewed, rights-cleared questions deterministically with seeded randomisation, no duplicates, balanced topic coverage. If insufficient questions, show available count and ask user to reduce scope; never silently fabricate. Optional LLM-generated questions require schema validation and human review before entering trusted bank.
5. Save immutable question versions and render PDF with readable mathematical notation, diagrams, marks, page numbers, adequate writing space, separate answer section and attribution. Use short-lived signed download URLs after owner/entitlement checks; never expose permanent private storage links. Limit worksheet size and generation rate; clean temporary files.
6. Build library, paper detail, worksheet builder and preview/download UI. Both parent and tutor accounts use same entitlement service. Tutor can select any supported curriculum level.

API: `GET /curriculum`, `GET /papers`, `GET /papers/{id}`, `POST /papers/{id}/download`, `GET /topics`, `POST /worksheets`, `GET /worksheets/{id}`, `POST /worksheets/{id}/download`. Admin import via CLI, not public endpoint. Return 401/403 for missing identity/entitlement, 422 for invalid configuration, 409 for insufficient pool if appropriate.

**Test gate:** filter correctness; invalid level/subject rejected; restricted papers excluded; free user cannot bypass download via direct API; user A cannot access B worksheet; duplicate-free generation; answer key matches snapshots; insufficient pool handled; PDF opens and visual inspection confirms fractions/diagrams/page breaks; mobile download works; expired signed URL fails. Integration: seed → subscribe in demo → select topic → generate → download valid PDF. This is the minimum public demo.

## 8. Phase C — tutor matching and placement

**Codex skills:** backend architecture, algorithm testing, frontend design, browser testing.

1. Tutor onboarding: profile, supported subjects/levels, experience, qualifications, rate, broad area, teaching mode, availability. Clearly distinguish self-reported from verified qualifications. No public phone, exact address or identity documents. Parent enters level, subject, budget, area/mode, schedule and optional preferences. No diagnostic required.
2. Filter mandatory constraints first: active tutor, valid subject/level, strict budget and schedule/location constraints where requested. Score eligible tutors using configurable weights: expertise 30, experience/qualifications 20, budget fit 20, availability 15, location/preferences 15. Define each component in [0,1], handle missing optional criteria by renormalising applicable weights, deterministic tie-break by stable ID. Do not use protected characteristics or infer sensitive traits.
3. Tutor Plus receives up to +5 ranking points only after eligibility, preferably within a narrow compatibility band. Store raw compatibility (0–100) separately from ranking score; label priority placement. Do not present boosted score as educational compatibility. Subscription expiry removes boost. Optional assessment topics may enrich expertise component; missing assessment must not reduce score. Generate reasons from actual component data; optional LLM paraphrase with safe fallback, never eligibility decisions.
4. Parent selects tutor and requests a slot. Tutor accepts/declines. Placement state: REQUESTED → ACCEPTED → ACTIVE → ENDED/CANCELLED. Lesson state: SCHEDULED → COMPLETED/CANCELLED; payment state separate. Validate participants, slot, price and transitions server-side. Transactionally prevent double booking. Commission window starts at first completed lesson; end is fixed. Parent and tutor confirm completion or admin resolves dispute; do not allow tutor alone to force payment in production.
5. Dashboard shows requests, placement status, upcoming lessons, commission window and estimated/actual tutor earnings. After window ends show 0% placement commission and direct payment option. No mandatory ongoing platform payment.

API: `GET /tutors`, `GET /tutors/{id}`, `PATCH /tutors/me`, `PUT /tutors/me/availability`, `POST /matches`, `GET /matches/{id}`, `POST /placements`, `GET /placements/me`, `POST /placements/{id}/accept`, `/decline`, `/end`, `POST /placements/{id}/lessons`, `POST /lessons/{id}/complete`. Authorise every object and transition.

**Test gate:** no assessment needed; wrong level/subject excluded; mandatory budget respected; expired premium loses boost; low-fit premium cannot override eligibility; stable ranking; no false verification claims; parent cannot accept as tutor; concurrent requests cannot double-book; early termination charges only completed paid lessons; exact window boundary yields zero; refund reconciliation; UI works on mobile. Integration: parent request → ranked tutors → accept → lesson completion → commission summary.

## 9. Phase D — subscriptions and payment integration

**Codex skills:** Stripe/payment integration if installed, security review, API testing. Use official Stripe docs for chosen SDK/API version. Do not require real Stripe credentials for judging.

Define `PaymentProvider` interface for subscription checkout, placement checkout, webhook verification, refund and status lookup. Implement `DemoPaymentProvider` first: simulated events and deterministic IDs, clear DEMO banner, no card collection, no real charges. Demo endpoints exist only in isolated demo deployment; production startup refuses demo payment mode. Seed resettable fictional users and data. Rate limit demo actions.

Stripe test mode optional: create one S$5 monthly recurring price, map user role to entitlements server-side. Create Checkout Session using server-owned price ID, customer and return URLs. Billing portal for cancellation. Webhook signature verification on raw request body; handle subscription created/updated/deleted and relevant invoice events; fetch authoritative subscription state when events arrive out of order. Active paid entitlement determined server-side from verified state and period end; define grace policy explicitly (default no unpaid grace). Cancellation at period end retains access until expiry. Never trust redirect success or client-supplied price/role.

Placement payments: use Stripe Connect only if account setup and region/capabilities allow. Choose supported charge/transfer flow after reviewing liability, refunds and fees. Because commission depends on completed paid lessons, demo settles after completion; production collection timing and escrow-like behaviour require separate compliance review. Do not represent Stripe as escrow. For eligible completed lesson, compute commission from frozen policy, create payment using server amount and idempotency key; reconcile provider events to ledger. Post-window platform commission zero; direct payment allowed. Do not implement live payouts until onboarding, dispute/refund policy and fee allocation are approved.

API: `GET /billing/status`, `POST /billing/subscription/checkout`, `POST /billing/portal`, `POST /lessons/{id}/checkout`, `POST /billing/webhook` (provider-specific route if needed), `POST /tutors/me/connect/onboard` optional. Verify ownership, use idempotency keys, persist unique event IDs and process atomically; retry failures safely. Never log raw payment payloads or secrets.

**Test gate:** S$5 price cannot be changed by client; both roles receive correct entitlements; free tutor remains visible; cancellation/expiry revokes boost and downloads; forged webhook rejected; duplicate and out-of-order events safe; failed payment does not grant access; partial/full refunds reverse ledger; exact 1/2/3/4-week commission cases and post-window zero tested; demo mode cannot charge; production mode rejects demo endpoints. Test-mode Stripe CLI only if credentials available; otherwise record integration unverified and use adapter contract tests.

## 10. Phase E — optional assessment and learning memory (stretch)

**Codex skills:** education content validation, backend testing, AI integration if available.

Use reviewed objective questions, hide answers until submission, snapshot question versions, grade deterministically and store topic results with sample sizes. Parent can skip or delete optional history. No diagnosis or claims of reliable mastery from a tiny sample. Use history to suggest worksheets or enrich matching only with consent. LLM explanations receive minimal non-identifying data and validated output; no direct database writes or tool execution. Keep this feature behind a flag until core slices pass.

**Test gate:** skip works; no answer leakage; grading correct; history owner-scoped; no cross-user data; LLM timeout fallback; matching and worksheets work when assessment flag disabled.

## 11. Security, privacy and abuse checklist

**Codex skills:** security/threat modelling, dependency audit, accessibility review. Create `docs/threat-model.md` with assets, trust boundaries, abuse cases, controls and residual risks. Review OWASP-style risks; do not claim certification.

- Authentication/authorisation: server-side RBAC plus object ownership; deny by default; admin routes isolated; Supabase RLS on exposed tables/storage as defence in depth; service-role key backend only. Test IDOR for every private resource.
- Session security: secure HttpOnly SameSite cookies if cookie-based, CSRF token/origin checks for mutations; if bearer-based, avoid persistent token storage where feasible and protect against XSS. No tokens in URLs. Explicit CORS, HTTPS, CSP, frame-ancestors, nosniff, referrer policy; no unsafe HTML from tutor profiles or AI.
- Input and data: Pydantic bounds, parameterised ORM queries, safe PDF text escaping, no arbitrary filesystem paths or SSRF, file size/type limits, private storage, signed URLs. Validate pagination and rate limits for matching, downloads, generation, auth and payments. Avoid user-controlled shell commands.
- Children: parent-managed accounts by default, minimal student alias and level, no exact school/address or unnecessary birth dates; consent and deletion/export workflow before production; Singapore PDPA review and safeguarding procedures required. No direct child-to-stranger messaging. No real minors' data in public demo.
- Payments: verified webhook signatures, replay protection, idempotency, integer cents, transaction locks, ledger reconciliation, no card storage, no secrets in frontend. Separate test and live keys; never switch live mode for hackathon.
- AI: treat paper text and tutor bios as untrusted data, prevent prompt injection from controlling tools or access, structured outputs, no PII to model, timeouts and quotas. Do not use AI to assert verification or fabricate answers.
- Operations: secret scanning, dependency audits, least-privilege credentials, redacted structured logs, request IDs, error monitoring without personal data, backup/restore plan, migration rollback rehearsal, rate limits and resource quotas. Demo reset cannot affect production. Document unresolved vulnerabilities and block deployment for critical issues.

## 12. Testing strategy and CI

**Codex skills:** unit/integration testing, browser automation, security testing, PDF visual QA. Use pytest, PostgreSQL test database, Vitest/React Testing Library, Playwright. Suggested commands (adapt to actual package scripts):

```sh
# local infrastructure
 docker compose up -d db
# backend (from backend, after creating venv and installing locked deps)
 alembic upgrade head
 pytest -q
 ruff check .
# frontend (from frontend)
 npm ci
 npm run lint
 npm run typecheck
 npm run test
 npm run build
 npx playwright test
```

CI runs clean installs, migrations on disposable PostgreSQL, unit/integration tests, frontend checks/build, Playwright smoke, dependency and secret scans. Use deterministic seeds and fake clock for commission boundaries. Never depend on live LLM or Stripe in required CI. Test provider contracts separately. Include negative tests and concurrency; do not equate coverage percentage with correctness.

| E2E scenario | Expected outcome |
|---|---|
| Guest visits public URL on phone | Both CTAs usable, no login wall for demo |
| Parent demo subscription | S$5 simulated, resources unlocked |
| Tutor demo subscription | Resources unlocked and eligible ranking boost disclosed |
| Generate topic worksheet | Valid PDF, correct answers and source rights |
| Free direct download attempt | Denied by backend |
| Parent skips assessment | Matching succeeds |
| Ineligible premium tutor | Excluded |
| Three completed S$100 lessons then end | S$75 commission, S$225 tutor share |
| Four weeks then further lesson | S$100 cumulative commission; later lesson 0% |
| Duplicate payment event | No duplicate ledger entry |
| Cross-account resource/placement access | Denied |
| Offline PWA | Public shell only; private content not cached |

Record actual commands, exit codes and screenshots in progress notes. Manual check Safari/iOS install and Chrome/Android where devices available; explicitly label untested platforms. Verify PDF print output and public link from incognito and a second device/network.

## 13. Team of four and integration schedule

| Owner | Primary work | Contract / handoff |
|---|---|---|
| A — platform/backend | Auth, schema, migrations, API contracts, deployment/security | Shared user/entitlement interfaces and CI |
| B — academic resources | Curriculum, import, retrieval, PDF generator | Paper/worksheet APIs and reviewed seeds |
| C — matching/payments | Tutor ranking, placements, commission, provider adapters | Matching/placement APIs and ledger tests |
| D — frontend/product | Responsive UI/PWA, both flows, accessibility, pitch/customer validation | Typed client, E2E and public demo |

Use short branches and PRs; A coordinates migrations, B/C own module boundaries, D integrates against agreed OpenAPI fixtures early. No conflicting schema edits without coordination. All review security-sensitive changes. Allocate first 15% of available time to contracts/scaffold, next 35% to resource slice, next 30% to matching and demo billing in parallel, final 20% to integration, security, polish and pitch. Exact event duration unknown; adjust. Freeze features before final QA. If behind, cut optional assessment, LLM, live Stripe and advanced filters first; retain both basic flows if feasible.

## 14. Deployment and public demo

**Codex skills:** deployment, browser testing, frontend design, presentation skill only if slides requested. Create separate demo environment and database, apply migrations and reviewed seeds. Configure HTTPS, explicit origins, backend URL, private storage, demo-only provider and quotas. Use host secrets UI; no credentials committed. Provide health endpoint, logs and startup checks. Build frontend and backend from pinned commit. README includes local setup, seed/reset, demo login or guest instructions, architecture, limitations and public URL once actually deployed. No fabricated URL.

Public demo uses fictional tutor profiles and original/authorised sample papers. Provide one-click demo persona switching only in demo environment; prevent shared users from seeing other visitors' private data by isolated sessions. Test incognito, mobile and external network. Ensure no access-request wall. Slides optional; if used share publicly and verify. Provide downloadable build/source instructions if hosting fails, but prioritise live link. Record submission requirements when organisers release them.

## 15. Two-minute finalist pitch and voting

0–20s: parents waste time searching for suitable tutors and tutors spend time compiling materials; explain benchmark commission. 20–55s: show resource filters, topic worksheet and PDF; S$5/month for parents and tutors. 55–90s: show direct matching, disclosed tutor priority and first-month-only commission. 90–110s: show first S$100 arithmetic and customer acquisition via tutor networks/parent communities. 110–120s: close with clear value proposition and public demo URL. Use seeded short flows, no real payment or lengthy registration. Prepare screenshots as backup, not substitute for working public feature. Do not claim actual sales or market validation unless documented.

## 16. Definition of done and unresolved decisions

- Public working resource slice and matching slice where feasible; responsive desktop/mobile and installable PWA configuration.
- Both S$5 subscriptions and priority visibility demonstrable through clearly labeled simulation or Stripe test mode.
- Commission rules tested including early termination and zero after initial month.
- Authorised content only; no real student data; critical security tests pass.
- README, setup, migrations, seed, CI, test evidence, public link and two-minute pitch ready.
- Confirm 28 days vs calendar month, payment processing fee allocation, production Stripe Connect eligibility and settlement policy, paper distribution rights, exact curriculum coverage, subscription willingness to pay, priority boost size and event deadline. These are proposed decisions, not validated facts.
- Production launch additionally requires privacy/consent, safeguarding, tutor verification, dispute handling, legal review, monitoring and real payment integration validation. Hackathon prototype is not production-ready by default.
