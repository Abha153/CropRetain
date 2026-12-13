# CropRetain security audit and hardening

Scope: code review of authentication, authorization, sessions, APIs, uploads,
secrets and dependencies, plus `pip-audit` and `npm audit`. This was not a
penetration test and did not touch any deployed environment.

## Architecture as found
- Bearer JWT (HS256, 24 h) stored in browser `localStorage`; no cookies.
- Farmer, buyer and transporter accounts with bcrypt hashes; one admin from environment variables.
- Role checks through FastAPI dependencies; SQLAlchemy ORM; `create_all` plus additive migrations.

## Findings
No Critical issue was found.

| Severity | Finding | Status |
|---|---|---|
| High | No rate limit on user or admin login | Fixed |
| High | Vulnerable Pillow (parses uploaded images), Starlette, python-multipart | Upgraded |
| High | Tokens could not be revoked; logout only cleared the browser | Fixed (server-side sessions) |
| Medium | Farmer/buyer passwords had no minimum length; transporter minimum was 6 | Fixed (8-72 bytes, new registrations only) |
| Medium | Admin sign-ins were not recorded; no IP/device audit trail | Fixed |
| Medium | Upload was fully buffered before the size check | Fixed in the handler; also cap body size at the proxy |
| Medium | Token in `localStorage` is readable by any XSS | Open: needs cookie auth plus CSRF protection |
| Medium | No password recovery or change-password flow | Open: not built |
| Medium | No email ownership verification at registration | Open: not built |
| Low | No security headers; API docs public in production; `*` accepted as CORS origin | Fixed |
| Low | Registration reveals whether an email exists; login timing differs for unknown emails | Open (registration is rate limited) |
| Low | `POST /grievances` accepts any `against_user_id` | Open |
| Low | Unset `SECRET_KEY` gives a random per-process key | Open: set it in production |
| Low | python-jose PYSEC-2026-4298 and its `ecdsa` dependency PYSEC-2026-1325: no fixed version listed. Only HS256 is used | Open: consider moving to PyJWT |
| Low | Vite/esbuild advisories affect the development server only | Open: needs a major Vite upgrade |

CSRF does not apply: authentication is an `Authorization` header, never an
automatically sent cookie. Object-level checks on transactions, payments,
receipts, grievances and notifications were spot-checked and enforce
ownership; not every one of the ~180 routes was reviewed line by line.

## What is recorded
`login_audit`: event, success, role, account id, keyed hash of the typed login
name, IP, user agent, session id, new-device and suspicious flags, UTC time.
`user_sessions`: session id, account, IP, user agent, created/last-seen/expiry/revoked.
Passwords and tokens are never stored or logged. `login_events` is unchanged.

## Endpoints
| Caller | Endpoint |
|---|---|
| Signed-in user | `POST /auth/logout`, `GET /auth/sessions`, `DELETE /auth/sessions/{id}`, `POST /auth/sessions/revoke-others`, `GET /auth/login-history` |
| Admin only | `GET /admin/login-events`, `GET /admin/login-stats`, `GET /admin/sessions`, `DELETE /admin/sessions/{id}` |

## Database migration
Two new tables, `user_sessions` and `login_audit`. They are created
automatically at startup (`create_all`); no existing table changes.

**Supabase:** if the database is Supabase, enable Row Level Security on the new
tables after first start so the Data API cannot read them (the backend's owner
connection is unaffected):

```sql
ALTER TABLE user_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE login_audit ENABLE ROW LEVEL SECURITY;
```
Check the other tables too; this review could not see the live database settings.

## Deployment
1. Back up the database.
2. Set `APP_ENV=production`, `SECRET_KEY` (`python -c "import secrets;print(secrets.token_hex(32))"`),
   `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `CORS_ORIGINS`.
3. Set `TRUSTED_PROXY_HOPS=1` on Render, then confirm the dashboard shows real client IPs.
   With 0, all users share the proxy's IP, so the per-IP limits apply to everyone together.
4. Optionally set the `SMTP_*`, `SECURITY_ALERT_EMAIL` and `LOGIN_ALERTS` variables
   (see `backend/.env.example`). Check that your host allows outbound SMTP.
5. Deploy the backend, then the frontend.

Everyone must sign in again after the deploy: production rejects older tokens.
Rolling back is safe; the new tables are simply ignored.

## Limitations
- Limits are counted in the database; simultaneous requests can slightly exceed them.
- Someone sharing a victim's IP can lock that account out for the window.
- Email is sent in the background without retry; failures are only logged.
- A "new device" means a new user-agent string, so browser updates can trigger it.
- Changing the admin password does not end admin sessions; revoke them from the admin API.
- New screens have English text only; other languages fall back to English.
