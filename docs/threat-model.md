# Threat model

This is a focused prototype review, not a certification or production approval. The review date is 2026-11-30.

## Assets and trust boundaries

- Assets: parent/tutor accounts, minimal student learning history, tutor profiles, private PDFs, subscription state, placement rates, lesson/payment ledger, webhook secret, Supabase service credentials when configured.
- Browser boundary: all client data is untrusted. Prices, roles, verification state, compatibility, entitlements and commission are computed or loaded server-side.
- API/database boundary: FastAPI is the only application writer. PostgreSQL constraints protect unique events, immutable allocations and overlapping bookings.
- Provider boundary: payment events are untrusted until signature verification. The current demo adapter moves no money; live Stripe is not configured.
- Storage boundary: local demo artifacts are private-directory files exposed only through short-lived HMAC tokens. Production private Supabase Storage is unverified.

## Abuse cases and controls

| Threat | Current control | Residual risk / production requirement |
|---|---|---|
| IDOR across worksheets, matches, placements, lessons or assessments | Every private lookup includes owner/participant checks; negative API tests cover cross-user access | Repeat an external penetration test after real auth/RLS integration |
| Forged role, price, verification or commission | Server-owned roles and fields; checkout body has no amount; public tutor projection omits private fields | Database roles must be provisioned from a reviewed admin process |
| Forged/replayed/out-of-order payment event | HMAC over raw bytes, unique provider event ID, transactional inbox, event-time ordering tests | Replace demo HMAC with official Stripe signature verification and authoritative status retrieval |
| Double booking | Transactional application check plus PostgreSQL exclusion constraint | SQLite is never authoritative for this invariant |
| Refund/accounting drift | Append-only integer-cent ledger; proportional reversing entries; full/partial reconciliation tests | Provider fees, disputes, chargebacks and payout policy are unresolved |
| XSS/profile injection | React escaping, no unsafe HTML, CSP/frame denial/nosniff/referrer headers, bounded text inputs | Production CSP should remove `unsafe-inline` with nonces/hashes |
| Cross-origin/CSRF | Explicit CORS allow-list; bearer/demo-header authentication, no cookie session | Reassess if cookie authentication is introduced |
| PDF/path or download leakage | Server-generated safe object keys, private local/Supabase adapter, 10 MiB private PDF bucket, safe ReportLab text, expiring two-segment base64url/HMAC owner token | Live Supabase credential test and restore rehearsal remain required; add malware/type checks if uploads are introduced |
| Child privacy/safeguarding | Fictional demo data, parent-managed history, no child messaging, no exact school/address/DOB, history deletion | PDPA consent/export/deletion, safeguarding and retention policy block production |
| Demo abuse/reset | Demo-only startup gates, deterministic fictional seed, per-user in-process action limiter | Distributed deployments require a shared limiter; demo reset must use an isolated database |
| Dependency/supply-chain compromise | Lockfile, pinned direct dependencies, CI checks, production npm audit currently clean | Automate Python vulnerability scanning and secret scanning in the deployment pipeline |

## Security review outcome

No known production dependency vulnerability remains in `npm audit --omit=dev`; after upgrading Vite/Vitest/plugin-react, the full npm tree also reports zero known vulnerabilities. `pip check` reports no broken requirements. No live credentials were supplied or tested. Live Supabase credential/storage verification, real Stripe signatures/Connect, deletion/export, backups, monitoring, shared rate limiting and legal/compliance reviews remain production blockers.

The deployable demo now enables RLS with no public policies on every application table and stores PDFs in a private Supabase bucket through the backend-only service-role adapter. These controls are migration- and contract-tested locally; live Supabase configuration is still an operator verification step, not a completed external test.
