# Vercel + Supabase deployment

This runbook deploys the verified **fictional hackathon demo**: Next.js and FastAPI run as two services in one Vercel project, while Supabase supplies PostgreSQL and private object storage. Billing remains visibly simulated and no card data is collected.

Live Stripe, real-user onboarding, tutor verification and production legal/compliance controls are outside this deployment. Do not change `APP_ENV` to `production` until those integrations are implemented and reviewed.

## Architecture

```text
Browser
  └─ https://<your-domain>/
       ├─ /*       → Vercel web service (frontend/ Next.js)
       └─ /api/*   → Vercel api service (backend/ FastAPI)
                         ├─ Supabase PostgreSQL transaction pooler
                         └─ private Supabase Storage bucket
```

The same-origin `/api` rewrite means browser calls do not expose a database credential and do not require wildcard CORS. `vercel.toml` defines both services. Vercel currently documents Python 3.12+ FastAPI support and monorepo services; Supabase recommends its transaction pooler for serverless traffic: [Vercel FastAPI](https://vercel.com/docs/frameworks/backend/fastapi), [Vercel monorepos](https://vercel.com/docs/monorepos), [Supabase connection methods](https://supabase.com/docs/guides/database/connecting-to-postgres).

## 1. Prerequisites

- A Supabase project, preferably in or near Singapore.
- A Vercel account connected to the GitHub repository.
- Python 3.12 and the backend dependencies installed locally.
- Vercel CLI 48.1.8 or newer if deploying from the command line.
- A clean `main` branch pushed to GitHub.

Never paste the Supabase database password or service-role key into Git, frontend variables, screenshots, or issue comments.

## 2. Collect Supabase values

From the Supabase dashboard:

1. Open **Connect** and copy the **Transaction pooler** URI for runtime traffic. It normally uses port `6543` and a username containing the project ref. Convert the scheme to `postgresql+psycopg://` and retain `sslmode=require`.
2. Copy a **direct connection** URI for migrations. If the machine running migrations has no IPv6 route, use the **Session pooler** URI on port `5432`. Migrations must not use transaction-pooler mode.
3. From **Project Settings → API**, copy the project URL and service-role key.
4. Record the project ref from `https://<project-ref>.supabase.co`.

Example shapes only—do not copy these placeholders literally:

```dotenv
DATABASE_URL=postgresql+psycopg://postgres.PROJECT_REF:PERCENT_ENCODED_PASSWORD@POOLER_HOST:6543/postgres?sslmode=require
MIGRATION_DATABASE_URL=postgresql+psycopg://postgres.PROJECT_REF:PERCENT_ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require
SUPABASE_URL=https://PROJECT_REF.supabase.co
SUPABASE_SERVICE_ROLE_KEY=REDACTED
```

Percent-encode reserved password characters. The migration URL is used only from a trusted operator/CI environment; it does not need to be stored in Vercel.

## 3. Migrate and seed Supabase

From `backend/`, set these variables in a private shell or local `.env` file:

```dotenv
APP_ENV=demo
DEMO_AUTH_ENABLED=true
PAYMENT_PROVIDER=demo
DATABASE_SERVERLESS=true
DATABASE_URL=<transaction-pooler-uri>
MIGRATION_DATABASE_URL=<direct-or-session-pooler-uri>
STORAGE_BACKEND=supabase
SUPABASE_URL=<project-url>
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
SUPABASE_STORAGE_BUCKET=private-artifacts
DOWNLOAD_SIGNING_SECRET=<at-least-32-random-bytes>
DEMO_WEBHOOK_SECRET=<at-least-32-random-bytes>
```

Generate independent secrets, for example:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Run the schema migration first:

```powershell
python -m alembic upgrade head
python -m alembic current
```

The final migration enables row-level security with no public policies on every application table. This denies direct Supabase Data API access; FastAPI remains the only application boundary.

Then run the guarded, idempotent deployment seed:

```powershell
python -m app.scripts.seed_deployment --project-ref YOUR_PROJECT_REF
```

The script:

- refuses SQLite, non-demo mode, a mismatched project ref, or an unmigrated schema;
- inserts only fictional users, curriculum, tutors, subscriptions and original questions;
- creates a private `private-artifacts` bucket if absent;
- uploads the original sample PDF with a 10 MiB bucket limit;
- never drops or truncates data.

It is intended to bootstrap a fresh project. `seed_demo --reset` remains blocked outside local `demo`/`test` use and must never be aimed at shared data.

## 4. Configure Vercel

Import the GitHub repository as one Vercel project. Vercel reads `vercel.toml` and creates the `web` and `api` services. Use the Singapore function region when the project settings expose region selection, keeping compute close to Supabase.

Set these variables on the **api** service for Preview and Production:

| Variable | Value |
|---|---|
| `APP_ENV` | `demo` |
| `DEMO_AUTH_ENABLED` | `true` |
| `PAYMENT_PROVIDER` | `demo` |
| `DATABASE_SERVERLESS` | `true` |
| `DATABASE_URL` | Supabase transaction-pooler URI |
| `STORAGE_BACKEND` | `supabase` |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service-role key; sensitive |
| `SUPABASE_STORAGE_BUCKET` | `private-artifacts` |
| `DOWNLOAD_SIGNING_SECRET` | generated secret; sensitive |
| `DEMO_WEBHOOK_SECRET` | different generated secret; sensitive |
| `API_ALLOWED_ORIGINS` | canonical Vercel/custom-domain origin |
| `ASSESSMENT_ENABLED` | `false` |

Do **not** set `MIGRATION_DATABASE_URL` in the running service and do not expose any of the API-service secrets to the web service.

Set on the **web** service:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | `/api/v1` |
| `NEXT_PUBLIC_DEMO_MODE` | `true` |

`NEXT_PUBLIC_*` values are public by design. They must never contain Supabase service keys, database URLs or signing secrets.

## 5. Deploy

Git integration deploys automatically after the push in this runbook. For a CLI preview instead:

```powershell
vercel link --repo
vercel deploy
vercel --prod
```

Do not run migrations as a Vercel build command: parallel preview/production builds can race. Apply migrations once from a trusted operator shell before deploying code that requires them.

## 6. Smoke test

Replace `APP_URL` and run:

```powershell
$appUrl = "https://YOUR_DOMAIN"
Invoke-RestMethod "$appUrl/api/v1/health"
Invoke-RestMethod "$appUrl/api/v1/ready"
Invoke-WebRequest "$appUrl/" -UseBasicParsing | Select-Object StatusCode
```

Expected results:

- `/api/v1/health` returns `status: ok`.
- `/api/v1/ready` returns `status: ready` and therefore proves database connectivity.
- The landing page returns HTTP 200.
- `/resources` can generate and download a PDF as the fictional subscribed parent.
- `/billing` says **DEMO** and never renders a card field.
- `/tutors` returns fictional eligible tutors and the disclosed priority label.

Also inspect Vercel logs for startup/configuration failures without logging secret values.

## 7. Rollback and rotation

- Roll back application code using Vercel's previous deployment promotion.
- Prefer forward-compatible database fixes. Before a destructive schema rollback, take a Supabase backup and verify the Alembic downgrade against a copy.
- Rotate the database password, service-role key and both signing secrets immediately if any leak is suspected; update Vercel and redeploy.
- Changing `DOWNLOAD_SIGNING_SECRET` intentionally invalidates all outstanding two-minute download links.
- When adding a custom domain, update `API_ALLOWED_ORIGINS` and redeploy.

## Known production blockers

This configuration is deployable as the judged demo, not as a production marketplace. Production still requires real Supabase user provisioning, Stripe Billing/Connect and authoritative webhooks, shared rate limiting, safeguarding/PDPA processes, verified tutor operations, backup-restore rehearsal, monitoring and legal review. `Settings` deliberately rejects the current demo adapters when `APP_ENV=production`.
