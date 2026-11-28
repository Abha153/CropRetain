# CropRetain pilot runbook (25-50 farmers, 1-2 FPOs)

Scope: what the operator must do to run the pilot safely. Items marked
**Owner action** cannot be done from the repo.

## 1. Production environment (Render backend)
Set these in the Render dashboard (never in git):

| Variable | Requirement |
|---|---|
| `APP_ENV` | `production` (startup fails fast on demo defaults) |
| `SECRET_KEY` | unique random, 32+ chars (`python -c "import secrets;print(secrets.token_hex(32))"`) |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | unique, not `admin`; password 12+ chars |
| `DATABASE_URL` | Supabase/Render Postgres connection string |
| `CORS_ORIGINS` | only the production Vercel origin(s) |
| `DATA_GOV_IN_API_KEY`, `MARKET_DATA_SOURCE=live` | only when live mandi data is wanted; otherwise leave `demo` and keep the DEMO labels |

## 2. Pre-pilot checklist
- [ ] CI green on `main` (backend tests, frontend build).
- [ ] `GET /health` returns `status: ok`.
- [ ] Demo seed data removed or clearly labelled DEMO for real pilot users. **Owner action**
- [ ] Database backups enabled and one restore tested. **Owner action**
- [ ] Uptime monitor on `/health` (e.g. UptimeRobot free tier). **Owner action**
- [ ] Render free-tier cold start understood: first request can be slow; consider a paid instance for the pilot. **Owner action**
- [ ] Written farmer consent and privacy notice approved by the institution (personal data under India's DPDP Act, 2023). **Owner action**

## 3. Honest-claims rules (keep the pilot credible)
- Demo payment flows are simulated. Do not claim a live payment has occurred unless a production-gateway transaction has been verified.
- Market values stay labelled LIVE / HISTORICAL / DEMO as the app already does.
- No farmer-income, accuracy or revenue claim until measured in the pilot.

## 4. Known limits
- No automated alerting beyond uptime checks and server logs.
- No frontend test script is currently defined in `frontend/package.json`.
