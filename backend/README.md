# Backend — Sports Court Reservations API

FastAPI + SQLAlchemy 2 + PostgreSQL 16 service for the reservation system.
See the [repository root README](../README.md) for the full project overview,
domain model and team info.

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (installs Python 3.12 automatically)
- Docker with Compose (for PostgreSQL — run from the repo root)

## Run

```bash
cp .env.example .env             # optional, and only read via `uv run --env-file .env …`: the app reads real environment variables; unset ones fall back to the defaults below (.env.example lists a subset, SECRET_KEY as a placeholder)
docker compose up -d --wait db   # from the repo root — starts PostgreSQL on localhost:5432
uv sync                          # create .venv and install dependencies
uv run python -m reservations.seed   # migrates the schema to head (adopting a pre-Alembic DB), then demo venue, courts, accounts and reservations
uv run fastapi dev src/reservations/main.py   # API at http://localhost:8000 (docs: /docs)
curl localhost:8000/health       # -> {"status":"ok"}
```

## Tests

```bash
uv run pytest -v   # runs against the real PostgreSQL started above
```

The test suite uses its own database: `reservations_test`, or the name in
`DATABASE_URL` plus `_test`, or `TEST_DATABASE_URL` if set. It creates that
database on first run and drops and recreates its schema once per run (see
`tests/conftest.py`). Your seeded dev data is not touched, and the tests can
run while the dev server is up.

## Configuration (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://reservations:reservations@localhost:5432/reservations` | SQLAlchemy connection string |
| `SECRET_KEY` | insecure dev fallback | Signs JWT access tokens — set a real value outside local dev |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | JWT access token lifetime |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | Allowed CORS origin (the Vite dev server) |
| `UPLOAD_DIR` | `backend/uploads` | Where uploaded images are stored (avatars, court and review photos, chat attachments) |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` | dev-only keypair | Identify this server to browser push services; set your own outside local dev |
| `VAPID_CONTACT_EMAIL` | `admin@courtly.example` | Contact sent to push services |
| `LOG_FORMAT` | `text` | `text` (key=value) or `json` (one object per line), ADR-007 |
| `LOG_LEVEL` | `INFO` | Application log level |

## API overview

| Method & path | Auth | Purpose |
|---|---|---|
| `GET /health` | — | Liveness check |
| `POST /auth/register` | — | Create a `PLAYER` account, returns a JWT |
| `POST /auth/login` | — | Exchange email/password for a JWT |
| `GET /auth/me` | Bearer | Current user |
| `GET /courts` | — | List active courts |
| `GET /courts/{id}/availability/check?start_time=&end_time=` | — | Is the court free for exactly this interval? `{available, reason}` — reason `RESERVATION_OVERLAP` or `FACILITY_BLOCK` |
| `POST /reservations` | Bearer | Create a `PENDING` reservation — a 5-minute hold that already blocks the court (validates the 60/90/120 min slot rule, `:00`/`:30` alignment, the venue's opening hours, booking window, limits; 409 if the slot is held/booked) |
| `GET /reservations` | Bearer | List the current user's reservations |
| `POST /reservations/{id}/confirm` | Bearer | `PENDING` → `CONFIRMED`; on a court with `requires_approval` → `PENDING_APPROVAL` instead (409 if the hold expired or the court was deactivated) |
| `POST /reservations/{id}/approve` | Manager of the court's venue, or admin | `PENDING_APPROVAL` → `CONFIRMED` |
| `POST /reservations/{id}/reject` | Manager of the court's venue, or admin | `PENDING_APPROVAL` → `REJECTED`, releases the slot |
| `POST /reservations/{id}/cancel` | Bearer | `PENDING`/`PENDING_APPROVAL`/`CONFIRMED` → `CANCELLED`, only before the start time; a player's `CONFIRMED` booking only until 2 h before it (BR-03 item 4; a venue manager is exempt). 409 otherwise |

That's the core reservation lifecycle. The API has grown well past it:
check-in, reschedule, guests/cost-split, join requests and
calendar export are more endpoints on this same `reservations` router;
court rates and the price quote are on the `courts` router; every other
area (venues, payments, the venue desk's `admin` endpoints, the community
features, …) has its own router under `src/reservations/api/` — the
current list is in [`docs/codebase-map.md`](../docs/codebase-map.md), not
repeated here. A venue manager reaches only the venues they're assigned to
(ADR-008). `UserRole` has a third value, `ADMIN`, above `VENUE_MANAGER` —
it inherits every venue-manager endpoint, and only an admin may create a
venue (`POST /venues`), assign or remove a venue's managers
(`PUT`/`DELETE /venues/{id}/managers/{user_id}`), read the audit log
(`GET /admin/audit-log`), and delete a court (`DELETE /courts/{id}`, only
for a court with no reservation history). Changing a role
(`PATCH /admin/users/{id}/role`) is open to venue managers for the
`PLAYER` ↔ `VENUE_MANAGER` toggle; granting or revoking `ADMIN`, or
changing an admin's role, is admin-only. Rather than hand-duplicating a table that goes stale
the next time an endpoint is added, browse the live, always-current
reference: run the server and open `/docs` (Swagger UI) or `/openapi.json`.

The behaviour behind the reservation endpoints — rules, states, rejection
outcomes — is specified in [`docs/specification.md`](../docs/specification.md).

Passwords are hashed with `bcrypt`; access tokens are `HS256` JWTs carrying the
user id as `sub`. The common no-overlap rule is enforced by a PostgreSQL
exclusion constraint (see `src/reservations/models/reservation.py`), not
application code — see [`docs/architecture-and-decisions.md`](../docs/architecture-and-decisions.md).

## Layout

```
src/reservations/
  main.py         FastAPI app, CORS, router registration
  config.py       env-based settings
  db.py           engine/session factory, Alembic upgrade (ADR-006)
  migrations/     Alembic environment and versions/ — the schema's source of truth
  security.py     password hashing + JWT
  deps.py         DB session & current-user dependencies
  seed.py         demo data seeding script
  lifecycle.py    the reservation state machine (C05 detailed design)
  rules.py, booking_validation.py            booking business rules
  achievements.py, approval_service.py, calendar_export.py,
  waitlist_service.py, notifications.py, images.py   feature-specific
                  service modules — the real logic; routers stay thin
  push_delivery.py  Web Push outbox dispatcher — the only pywebpush user (ADR-005)
  venue_access.py   who may manage which venue (ADR-008)
  opening_hours.py, pricing.py   opening hours and court rates as data (ADR-009)
  payments.py, payment_gateway.py   payments and refunds; the gateway boundary (ADR-010)
  audit.py, observability.py   audit log and structured logs (ADR-007)
  worker.py       in-process background tasks (hold-expiry, reminders, ...,
                  push dispatch loop)
  models/         one SQLAlchemy model per file
  schemas/        Pydantic request/response models, mirroring models/
  api/            one APIRouter per resource
tests/            pytest suite (runs against the real database)
```

For the current, exact list of models/routers/service modules — this
README intentionally doesn't duplicate it, see
[`docs/codebase-map.md`](../docs/codebase-map.md) instead.
