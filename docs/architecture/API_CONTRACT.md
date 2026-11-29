# API contract (v0.1)

The live OpenAPI schema is at `GET /docs` and `GET /openapi.json` on the backend (dev only; production hides them unless `BS_EXPOSE_DOCS=true`). This page summarises the contract and the rules behind it. For the cross-layer wiring (endpoint → schema → table → client type → screen), see [`CONTRACT_GRAPH.md`](CONTRACT_GRAPH.md).

## Conventions

- JSON with snake_case fields. Dates are ISO `YYYY-MM-DD` and timestamps are ISO 8601 UTC.
- Auth: `Authorization: Bearer <access_token>`. Access tokens last 30 minutes and refresh tokens 30 days.
- Errors: `{"detail": "<human message>"}`. Validation errors (422) return a list under `detail`.
- `401` means re-authenticate, `402` means premium content, and `404` covers both "doesn't exist" and "not yours".
- **Language:** parent endpoints localize text by `?lang=` or `Accept-Language` (`en he ar ru es de fr it nl`; `iw` → `he`), falling back to English per field. Content stores `translations` as `{locale: {field: value}}`; admins set them with `PUT /admin/{weeks/{n}|exercises/{id}|milestones/{id}}/translations/{locale}` (an empty value removes that field). Push text uses each device's `locale`.
- **Caching (added):** every `200` JSON `GET` carries an `ETag` and `Cache-Control: private, no-cache`. Send it back as `If-None-Match` and an unchanged response is `304` with no body. Responses are per parent, so shared caches (Cloudflare) never store them.
- **Rate limits (added):** `POST /auth/login` and `/auth/register` return `429` with `Retry-After: 60` after too many attempts per email and IP (default 20 a minute, `BS_AUTH_RATE_LIMIT_PER_MINUTE`), or ten times that per IP.
- **Time zone (added):** clients send `X-Timezone: <IANA name>` (for example `Asia/Jerusalem`). "Today", ages, the active week and the daily plan use the parent's local date. Without the header (older clients) or with an invalid one, the server uses UTC.
- **Webhook (changed behaviour, same shape):** `POST /webhooks/revenuecat` always answers `204` for well-formed calls. With `BS_REVENUECAT_SECRET_KEY` set, each event triggers a re-read of the named users' real state from RevenueCat (safe against late, duplicate and out-of-order events and `TRANSFER`). Events for unknown users or other entitlements are ignored.
- **Health (added):** `GET /health` is liveness (no database). `GET /health/ready` is readiness: `200 {"status":"ready"}` when Postgres answers, `503` otherwise.
- **Evolution:** additive only. Add optional fields or new endpoints, and never rename or retype a field. Clients ignore unknown fields.

## Week scope

`week_number` is always an integer in `0..52` (53 weeks: Week 0 through Week 52). The API rejects anything outside that range.

## Endpoints

| Area | Method and path | Notes |
|---|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh` | Returns `TokenPair` with `role` |
| Auth (added) | `POST /auth/password/forgot` | `{email}` → 202 `{status: sent}` whatever the e-mail. Mails a 6-digit code (15 min) |
| Auth (added) | `POST /auth/password/reset` | `{email, code, new_password}` → 204. Wrong or expired code → 400. Weak password → 422 `{code: weak_password, reasons}` and the code is kept. 5 wrong codes stop a code |
| Auth (rules) | `POST /auth/register`, `POST /auth/password/reset` | Password rules in `app/domain/password.py`: 10+ characters, letters and digits, not a common password, not containing the e-mail name. Failures → 422 with `reasons` |
| Profile | `GET /me/babies`, `POST /me/babies`, `PATCH /me/babies/{baby_id}` | `BabyOut.age` is computed server-side |
| Profile (added) | `GET /me/subscription`, `PUT /me/devices` | Premium status. `PUT /me/devices` is the older token registration; it also feeds `device_push_tokens` |
| Push | `POST /notifications/devices/register` | `{platform: android\|ios, fcm_token, device_id?, locale}`. Idempotent upsert; a new token for the same `device_id` retires the old one |
| Push | `POST /notifications/devices/unregister` | `{fcm_token}` → 204. Call before sign-out |
| Push | `GET`/`PATCH /notifications/preferences` | `weekly_stage_enabled`, `daily_exercises_enabled`, `quiet_hours_start`/`_end` (`"HH:MM"`), `timezone` (IANA). Defaults: on, on, 21:30–08:30, UTC |
| Admin | `POST /admin/notifications/test-send` | Sends one push now (default: to yourself). `route` `today\|roadmap\|week_detail` (+ `baby_id`, `week_number` 0..52). Returns the delivery row |
| Parent | `GET /babies/{id}/today` | 2–3 cards; locked cards have null detail fields |
| Parent | `GET /babies/{id}/roadmap` | All 53 weeks, progress, domain breakdown, milestones |
| Parent | `GET /babies/{id}/weeks/{n}` | 404 if the week isn't published |
| Parent | `POST`/`DELETE /babies/{id}/exercises/{ex}/complete?week_number=` | Idempotent; the week defaults to the active week |
| Parent (added) | `POST`/`DELETE /babies/{id}/steps/{step}/complete` | For `check_in` and `milestone_focus` steps |
| Parent | `PUT /babies/{id}/milestones/{m}` | `{"status": "not_yet" \| "in_progress" \| "achieved"}` |
| Admin | `GET /admin/weeks`, `GET`/`PUT /admin/weeks/{n}` | `GET` lists all 53 weeks; missing rows are created as drafts |
| Admin | `PUT /admin/weeks/{n}/steps` | Replaces the ordered list. Send `id` to keep a step and its parent progress |
| Admin (added) | `PUT /admin/weeks/{n}/exercises` | Ordered exercise ids feeding the Today plan |
| Admin | `GET`/`POST /admin/exercises`, `PATCH`/`DELETE /admin/exercises/{id}` | |
| Admin | `GET`/`POST /admin/milestones`, `PATCH /admin/milestones/{id}` | `typical_week_start <= typical_week_end`, both in `0..52` |
| Admin | `POST /admin/media/upload-url` | Presigned PUT to S3-compatible storage |
| Admin (added) | `GET /admin/metrics` | Overview dashboard |
| Webhook (added) | `POST /webhooks/revenuecat` | Requires a shared-secret `Authorization` header |
| Billing | `POST /me/subscription/sync` | After a store purchase or restore: reads the customer from RevenueCat (`BS_REVENUECAT_SECRET_KEY`) and returns `SubscriptionOut`. `SubscriptionOut.app_user_id` is the RevenueCat app user id. Setup: [`MONETIZATION.md`](../MONETIZATION.md) |

"Added" marks additive endpoints beyond the original spec. Each one is needed by a spec'd feature (step check-offs, week exercise assignment, gating, push and metrics).

## Business rules (single source of truth)

| Rule | Where | Summary |
|---|---|---|
| Age and active week | `backend/app/domain/age.py` | Chronological age from `birth_date`. For premature babies, adjusted age comes from `expected_due_date` (or `gestational_weeks_at_birth`). The active week is the driving age clamped to `0..52`. `curriculum_complete` is set after Week 52. |
| Daily plan | `backend/app/domain/plan.py` | Exercises assigned to the week (plus step-linked ones), rotated by day, one per domain first, total within the budget (5, 10 or 15 min), and always at least 2 when available. |
| Access | `backend/app/domain/access.py` | Premium means status `trial` or `active` (`cancelled` keeps access until `expires_at`). Free-preview exercises are always visible. |
| Language | `backend/app/i18n/` | Supported locales, `Accept-Language` resolution, CLDR plural rules and per-field English fallback. Server text (age labels, budget, disclaimer, push) lives in `messages.py`; the app gets the same text from the generated `GeneratedMessages.kt`. |
| Push notifications | `backend/app/domain/notifications.py` | Events `baby_week_advanced` (dedup `baby_week_advanced:{baby}:week_{n}`), `daily_plan_ready` (once per local day, from the baby's fixed minute in 09:00–09:44 so sends are spread, not on a week's first day when weekly is on), `trial_ending_soon`. Preferences first (`skipped_disabled`, final), then quiet hours in the parent's time zone (`skipped_quiet_hours`, sent on a later pass). FCM `data` = string values `route`, `baby_id`, `week_number` (0..52), `event_type`, `event_id`; parsed by `PushDeepLinkParser.kt`. Tokens rejected with `UNREGISTERED`/`NOT_FOUND` are deactivated. |
| Progress | `backend/app/domain/progress.py` | Week status is past, current or upcoming. An activity step is done when its linked exercise was completed for that week or the step was ticked. |
