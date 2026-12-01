# Deploy TutorMatch on Vercel with Supabase

This guide deploys the fictional hackathon demo. Next.js and FastAPI use the existing Vercel configuration when the account has access to Vercel Services. If Services is unavailable, deploy the frontend and API as two Vercel projects; this guide covers both paths. Supabase provides PostgreSQL and private PDF storage. Billing stays simulated and collects no card data.

This is a demo deployment, not a production marketplace. Do not set `APP_ENV=production`: production account provisioning, live billing, safeguarding, privacy/legal review and operational controls are not implemented.

## What you need

- A Supabase project, ideally in or near Singapore.
- A GitHub repository and Vercel account.
- Python 3.12+ on your Mac for the one-time database migration and seed.
- Access to Vercel Services for the single-project option. Services are in beta; use the two-project option if the Services project type is unavailable in your account.

Keep the Supabase database password, service-role key and signing secrets out of Git, frontend variables, screenshots and chat. Use Vercel's sensitive environment-variable setting for backend secrets.

## 1. Create the Supabase project and collect connection details

In Supabase, create a project and note its project ref (the name in `https://<project-ref>.supabase.co`). In **Connect**, copy:

1. The **Transaction pooler** URI for Vercel runtime traffic (port `6543`).
2. The **Direct connection** URI for migrations. If your Mac cannot connect over IPv6, use the **Session pooler** URI (port `5432`) instead.
3. In **Project Settings → API Keys**, copy the project URL and a server-side elevated key. The backend accepts either the legacy `service_role` JWT key or a new `sb_secret_…` key. Do not use a publishable/anon key for this setting.

Paste Supabase's standard `postgresql://` connection strings as provided. The backend automatically selects its Psycopg driver. Keep `sslmode=require` if Supabase includes it; URL-encode reserved characters in the password. The example below shows the shape only:

```text
postgresql://postgres.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:6543/postgres?sslmode=require
```

The transaction pooler is for the serverless runtime. Do not run Alembic migrations through it. The API is configured to keep one SQLAlchemy connection per warm Vercel instance and disable prepared statements in transaction-pooler mode.

## 2. Migrate and seed the database once

From the repository root, prepare a local backend environment:

```sh
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Create `.env` in the current `backend/` directory (it is ignored by Git) with the values below. Use your real connection strings and secrets; do not commit this file.

```dotenv
APP_ENV=demo
DEMO_AUTH_ENABLED=true
PAYMENT_PROVIDER=demo
DATABASE_SERVERLESS=true
DATABASE_URL=postgresql://...6543/postgres?sslmode=require
MIGRATION_DATABASE_URL=postgresql://...5432/postgres?sslmode=require
STORAGE_BACKEND=supabase
SUPABASE_URL=https://PROJECT_REF.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
SUPABASE_STORAGE_BUCKET=private-artifacts
DOWNLOAD_SIGNING_SECRET=replace-with-a-long-random-secret
DEMO_WEBHOOK_SECRET=replace-with-a-different-long-random-secret
```

Generate two independent secrets in separate invocations:

```sh
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Then, still in `backend/`, migrate and seed the fictional demo records:

```sh
python -m alembic upgrade head
python -m alembic current
python -m app.scripts.seed_deployment --project-ref PROJECT_REF
```

The seed command requires the exact project ref, demo mode, Supabase storage and a migrated non-SQLite database. It creates a private bucket and adds fictional users, tutor profiles and original sample questions. It does not truncate or reset tables. The migration enables RLS without public table policies, so application access goes through FastAPI.

## 3. Choose a Vercel layout

### Option A — one Vercel project (Services access)

Import the repository at Vercel and select the **Services** framework/project type if it is available to your account. The root [`vercel.toml`](vercel.toml) defines `frontend/` as the Next.js `web` service, `backend/` as the FastAPI `api` service, and routes `/api/*` to FastAPI on the same domain. Set `NEXT_PUBLIC_API_URL=/api/v1` on the web service. No `API_ORIGIN` is needed because requests are same-origin.

Configure the variables listed in the next section on their respective services. Choose Singapore (`sin1`) for the function region if Vercel exposes that setting for the API service.

### Option B — two Vercel projects (Services unavailable)

Create two Vercel projects from the same Git repository:

1. **Web project:** set Root Directory to `frontend`. Vercel should detect Next.js. Set `NEXT_PUBLIC_API_URL` to `https://YOUR_API_DOMAIN/api/v1` and `API_ORIGIN` to `https://YOUR_API_DOMAIN`.
2. **API project:** set Root Directory to `backend`. Vercel should detect FastAPI using `backend/main.py` and `backend/pyproject.toml`. Set the backend variables in the next section. The API routes already include `/api/v1`; its public base URL will be `https://YOUR_API_DOMAIN/api/v1`.
3. In the API project's `API_ALLOWED_ORIGINS`, set the exact public web origin, such as `https://YOUR_WEB_DOMAIN` (no trailing slash). Do not use `*`.
4. Add the same web origin to the API allow-list when using a custom domain, then redeploy the API. For Preview deployments, the API must allow the exact preview origin; use a stable preview alias or configure each preview URL explicitly.

`API_ORIGIN` is used only to add the API host to the frontend Content Security Policy. `NEXT_PUBLIC_API_URL` is visible to browsers and must contain only the API URL. Never put a database URL, Supabase service-role key or signing secret in a `NEXT_PUBLIC_*` variable.

## 4. Add Vercel environment variables

Safe copyable templates are provided at [`vercel-api.env.example`](vercel-api.env.example), [`vercel-web-services.env.example`](vercel-web-services.env.example), and [`vercel-web-split.env.example`](vercel-web-split.env.example). They contain placeholders only; replace them in Vercel's Environment Variables settings and never commit real secrets.

Set these on the **API service/project** for Preview and Production (the demo remains in `APP_ENV=demo`):

| Variable | Value |
|---|---|
| `APP_ENV` | `demo` |
| `DEMO_AUTH_ENABLED` | `true` |
| `PAYMENT_PROVIDER` | `demo` |
| `DATABASE_SERVERLESS` | `true` |
| `DATABASE_URL` | Supabase transaction-pooler URI on port `6543` |
| `STORAGE_BACKEND` | `supabase` |
| `SUPABASE_URL` | `https://PROJECT_REF.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Legacy `service_role` key or new `sb_secret_…` key (sensitive) |
| `SUPABASE_STORAGE_BUCKET` | `private-artifacts` |
| `DOWNLOAD_SIGNING_SECRET` | First generated secret (sensitive) |
| `DEMO_WEBHOOK_SECRET` | Second generated secret (sensitive) |
| `API_ALLOWED_ORIGINS` | Canonical web origin; required for the two-project layout |
| `ASSESSMENT_ENABLED` | `false` |

Do not add `MIGRATION_DATABASE_URL` to Vercel. It is only for the trusted migration step and never needed by the running API.

Set these on the **web service/project**:

| Variable | One project with Services | Two projects |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `/api/v1` | `https://YOUR_API_DOMAIN/api/v1` |
| `NEXT_PUBLIC_DEMO_MODE` | `true` | `true` |
| `API_ORIGIN` | omit | `https://YOUR_API_DOMAIN` |

After changing environment variables, create a new deployment so the build and function receive the updated values.

## 5. Deploy

Connect the repository to Vercel and deploy the `main` branch. Each push then creates a deployment. For a CLI preview, install/use the Vercel CLI, run `vercel link` from the project root for the Services layout (or from the relevant app directory for the two-project layout), then run `vercel` for Preview or `vercel --prod` for Production.

Run migrations manually once, before deploying code that depends on a new schema. Do not run Alembic from a Vercel build command: concurrent builds can race migrations.

## 6. Check the deployment

Use the final public web origin:

```sh
curl -fsS https://YOUR_WEB_DOMAIN/api/v1/health
curl -fsS https://YOUR_WEB_DOMAIN/api/v1/ready
curl -fsSI https://YOUR_WEB_DOMAIN/
```

For the two-project layout, run health checks against the API domain instead:

```sh
curl -fsS https://YOUR_API_DOMAIN/api/v1/health
curl -fsS https://YOUR_API_DOMAIN/api/v1/ready
```

Expected: health returns `status: ok`, readiness returns `status: ready`, and the web page returns HTTP 200. Then use `/resources` to generate and download a PDF, confirm `/billing` is clearly marked as a simulation with no card form, and confirm `/tutors` shows fictional profiles and disclosed priority. Check Vercel function logs for startup/configuration errors; do not copy secret values into logs or reports.

## 7. Rollback and limits

- Roll back application code by promoting the previous Vercel deployment.
- Prefer forward-compatible migrations. Before a destructive schema rollback, back up Supabase and rehearse the downgrade against a copy.
- If a database password, service-role key or signing secret leaks, rotate it in Supabase, update the API environment and redeploy. Rotating `DOWNLOAD_SIGNING_SECRET` invalidates outstanding two-minute download links.
- The hosted demo is not production-ready. Real Supabase account provisioning, Stripe Billing/Connect, authoritative webhooks, shared rate limits, safeguarding/PDPA processes, tutor verification, legal review, backup/restore rehearsal and monitoring remain outstanding.

## Provider references

- [Vercel Services](https://vercel.com/docs/services) and [FastAPI on Vercel](https://vercel.com/docs/frameworks/backend/fastapi)
- [Supabase database connection methods](https://supabase.com/docs/guides/database/connecting-to-postgres) and [connection pooling](https://supabase.com/docs/guides/database/connecting-to-postgres/pooling-and-limits)
