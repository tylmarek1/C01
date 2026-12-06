# Codebase Map

A navigation aid — where things live and what owns them, so a session can
orient in a minute instead of grepping cold. It deliberately does **not**
restate business rules, narrate history, or document every file/function;
source is still ground truth for exact behavior (root `CLAUDE.md` §0).
Complements, without overlapping:

- **`CLAUDE.md`** (root/`backend`/`frontend`) — *how* to work here: process,
  convention, git workflow.
- **`docs/architecture-and-decisions.md`** — *why* the key architectural
  decisions were made (ADRs).
- **`docs/specification.md`** / **`docs/intent-and-change.md`** — *what*
  the system's business rules and domain are.
- **`docs/course/`** — what the course requires.
- **`README.md`** — the project's public-facing introduction.

## High-level architecture

```
React SPA (frontend/) ──fetch, JWT bearer──► FastAPI (backend/src/reservations/main.py)
                                                 │  api/*.py — one thin router per resource
                                                 ▼
                                              lifecycle.py / rules.py / booking_validation.py
                                              achievements.py / waitlist_service.py / worker.py
                                                 │  (business logic lives here, not in routers)
                                                 ▼
                                              SQLAlchemy models/ ──► PostgreSQL 16 (docker-compose)

React SPA (frontend/lib/chat-socket.ts) ──WebSocket──► FastAPI (api/chat.py's /ws/chat)
                                                 │  a second, parallel delivery path alongside the
                                                 ▼  request/response one above — see chat_hub.py below
                                              chat_hub.py's in-process connection registry
```

Two independent toolchains — `uv` for backend, `npm` for frontend — never
mixed (ADR-002).

## Backend (`backend/src/reservations/`)

| Path | Responsible for |
|---|---|
| `main.py` | FastAPI app, CORS, request-context middleware, router registration |
| `venue_access.py` | Which venues a user manages (ADR-008) — `require_court_manager`/`require_venue_manager` for one object, `managed_courts_filter` for manager lists and reports; `get_current_manager` alone only says "is a manager somewhere" |
| `observability.py`, `audit.py` | Structured logging (request id + user on every `reservations.*` line, `LOG_FORMAT=text\|json`, one `reservations.access` line per request) and the audit-log writer — an `after_flush` listener that records allowlisted field changes of audited models into `audit_log` in the same transaction (ADR-007) |
| `api/*.py` | One thin `APIRouter` per resource — booking domain: `auth`, `venues`, `courts`, `reservations`, `payments`, `admin`, `facility_blocks`, `favorites`, `notifications`, `reviews`, `stats`, `waitlist`, `push`; community domain (see below): `social`, `chat`, `teams`, `ratings`, `challenges`, `activity`. Parse/validate, call a service module, return a schema — real logic doesn't live here. |
| `lifecycle.py` | The reservation state machine — the *only* place a reservation's status should change. Edge table + `GUARDS` table (BR-09), detailed design in `architecture-and-decisions.md` § "C05 Detailed Design" |
| `rules.py`, `booking_validation.py` | Booking business rules (lead time, slot length/alignment, opening hours, per-user limits) |
| `payments.py`, `payment_gateway.py` | Paying for a reservation (ADR-010): `payments.py` charges between two commits, records cash, queues refunds when `lifecycle.transition` releases a reservation, and makes them from the worker; `payment_gateway.py` is the provider boundary (a `MockGateway` until a real one is chosen), imported only by `payments.py` (`tests/test_architecture.py`) |
| `opening_hours.py`, `pricing.py` | Venue opening hours per weekday and court rates per weekday/time, both read from the database (ADR-009); `pricing.quote()` prices a slot per half hour and is snapshotted into `Reservation.price_total` at booking |
| `achievements.py`, `approval_service.py`, `calendar_export.py`, `waitlist_service.py`, `notifications.py`, `images.py`, `rate_limit.py` | One feature-specific service module per concern — the real logic behind each booking-domain feature. `calendar_export.py` builds the per-reservation `.ics` and the personal feed `GET /reservations/calendar.ics?token=…`, authorised by a per-user calendar token (issued by `POST /auth/me/calendar-token`, not the JWT). `rate_limit.py` is an in-memory, per-process limiter, used by `POST /auth/register` and `POST /auth/login` |
| `chat.py`, `chat_hub.py`, `ratings.py`, `challenges.py`, `activity.py` | The "Courtly Communities" social layer's service modules: `chat.py` owns Conversation/participant persistence (DM/reservation/team chat all share it); `chat_hub.py` is the in-process `dict[user_id, set[WebSocket]]` live-delivery registry for `/ws/chat` — same single-process tradeoff already accepted by `rate_limit.py`/`worker.py`, not built to survive a multi-process deployment; `ratings.py` is the Elo update; `challenges.py` mirrors `achievements.py`'s compute-fresh/store-the-marker shape but time-boxed; `activity.py`'s `emit_activity()` is called from across several of the above (and from `achievements.py`/`reservations.py`) to populate the activity feed at the point of action |
| `worker.py` | In-process background tasks — `_SUB_TASKS` is the list: hold expiry, approval expiry, reminders, auto-complete (`COMPLETED` / `NO_SHOW`), waitlist offer expiry and cascade, refunds (`payments.process_refunds`) — plus the 5 s Web Push dispatch loop; both loops run their work in a thread (`asyncio.to_thread`) |
| `notifications.py`, `push_delivery.py` | `notify()` writes the in-app `Notification` and queues a `PushDelivery` outbox row in the caller's transaction — no network I/O; `push_delivery.py` is the only module that talks to the Web Push vendor (`pywebpush`), sending/retrying queued rows after commit (ADR-005, guarded by `tests/test_architecture.py`) |
| `models/` | One SQLAlchemy model per file. Booking domain: `Venue`, `VenueManager`, `Court`, `CourtImage`, `User`, `Reservation`, `ReservationEvent`, `ReservationGuest`, `ReservationSeries`, `Favorite`, `Review`, `ReviewImage`, `ReviewVote`, `ReviewComment`, `Notification`, `PushSubscription`, `PushDelivery`, `FacilityBlock`, `WaitlistEntry`, `UserAchievement`, `JoinRequest`. Community domain: `PlayerFollow`, `Conversation`, `ConversationParticipant`, `Message`, `MessageReaction`, `Team`, `TeamMember`, `TeamJoinRequest`, `SkillRating`, `MatchResult`, `Challenge`, `ChallengeCompletion`, `ActivityEvent`. `Payment`, `VenueOpeningHours`, `CourtPriceRule`. Cross-cutting: `AuditLog` |
| `schemas/` | Pydantic request/response models, mirroring `models/` roughly 1:1 |
| `config.py` | Runtime settings read once from environment variables, with local-dev defaults (the insecure `SECRET_KEY`/VAPID fallbacks are dev-only, ADR-003) |
| `deps.py`, `security.py` | Current-user/DB-session dependencies; password hashing + JWT |
| `db.py` | Engine/session factory; `upgrade_schema`/`downgrade_schema`/`drop_schema` over the Alembic migrations (ADR-006) |
| `migrations/` | Alembic environment and `versions/` — the schema's source of truth; `0001_baseline` is the pre-Alembic `create_all` schema |
| `seed.py` | Idempotent demo-data seeder — booking domain only; the community-domain tables above start empty for every fresh seed (no demo teams/chats/challenges/follows) |

The no-double-booking guarantee lives in `models/reservation.py`'s
PostgreSQL exclusion constraint, not in application code (ADR-001) — see
`backend/CLAUDE.md`'s "Concurrency correctness" section before touching it.

## Frontend (`frontend/src/`)

| Path | Responsible for |
|---|---|
| `components/ui/` | shadcn/ui registry primitives (button, card, dialog, select, tabs, ...), pulled via the `shadcn` CLI and hand-adapted onto the app's design tokens/variants. Add a new primitive with `npx shadcn add <name>` from `frontend/`, then reapply this app's variant/token deltas the same way the existing files do — don't hand-roll one from scratch. |
| `components/shared/` | Composite, app-specific components built from `components/ui/` primitives — the app shell (`app-layout`, `app-nav` — venue strip, masthead, mobile tab bar and menu — `command-menu`, `user-menu`, `notifications-bell`), page anatomy (`page-header`, `empty-state`, `error-state`, `marketing`), and domain pieces (`court-card`, `reservation-card`, `reservation-detail-dialog`, `slot-picker`, `week-calendar`, `charts`, ...). Pages are built *from* `ui/` + `shared/`, not with one-off markup. |
| `pages/{landing,auth,app,courts}/` | Page-level composition per area; `app/` is behind `ProtectedRoute` and renders in the masthead shell; `app/admin/` holds one file per admin tab (incl. `VenuesTab` — venues, opening hours, managers; `PaymentsTab`; `AuditTab`, admin-only; `PriceRulesDialog` from `CourtsTab`); `courts/` uses `AdaptiveLayout` (shell when signed in, marketing chrome otherwise) |
| `pages/` (top level) | `AboutPage`, `ContactPage`, `HelpPage`, `NotFoundPage` — standalone pages that don't belong to one of the areas above |
| `lib/api.ts` | The only fetch wrapper — throws `ApiError`; never call raw `fetch()` from a component |
| `lib/chat-socket.ts` | The one WebSocket client — a module-level singleton connection, opened/closed by `auth-context.tsx` alongside the JWT session; not per-component |
| `lib/auth-context.tsx` | `AuthProvider`/`useAuth` — JWT held client-side |
| `lib/i18n.tsx` | `t()` + the EN/CS language switcher |
| `lib/payment-status.ts`, `lib/time-of-day.ts` | Payment status labels/badge tones and which reservation states can be paid online or in cash (display mirror of `payments.py`); half-hour "HH:MM" times for hours and rates |
| `lib/format.ts`, `lib/use-now.ts` | `useFormatters()` — every date/time/number on screen, following the UI language; `useNow()` — the render-safe "current time" |
| `lib/slots.ts`, `lib/venue.ts` | Booking-picker hints mirrored from the backend (lead time, advance window, slot classification) and the venue clock/status for the "open now" strip, computed from each venue's real opening hours (ADR-009) in venue-local time — display only; the backend enforces the rules |
| `lib/queries.ts`, `lib/query-client.ts` | Shared TanStack Query hooks for resources read from more than one place (conversations, admin stats, my reservations, courts); the one app-wide `QueryClient` and its defaults |
| `lib/push.ts` | Browser side of Web Push (ADR-005): registers `/sw.js`, subscribes with the server's VAPID key, sends the subscription to the backend |
| `lib/reservation-status.ts`, `lib/user-role.ts`, `lib/notification-categories.ts`, `lib/amenities.ts` | Presentation helpers for enums: badge tones, grouping and localized labels for reservation statuses (BR-09) and user roles; notification types grouped for the mute settings; amenity order, icons and names |
| `lib/booking.ts`, `lib/image.ts` | Deep links into the booking page (`/app/book`); client-side downscaling/re-encoding of images before upload (the server re-compresses too) |
| `lib/theme.tsx` | `ThemeProvider`/`useTheme` — light/dark, persisted to `localStorage`, toggled via `components/shared/theme-toggle.tsx` |
| `locales/en.ts` / `cs.ts` | `en.ts` defines `TranslationKey`; `cs.ts` is typed against it, so a *missing* translation is a compile error — a hardcoded string that never became a key is not (see `i18n-check`) |
| `types/` | Hand-maintained TypeScript mirror of the backend's Pydantic schemas — **no codegen**, so a backend shape change doesn't automatically surface here (see `schema-change-sweep`) |

The design system is documented in the repo-root `DESIGN.md`; its tokens are
`index.css`'s CSS variables (consumed via Tailwind's `@theme inline`) — a
single source of tokens, never a hardcoded color in a component (see
`component-design`).

## Conventions easy to miss

- **Routers stay thin.** Business logic belongs in a service module
  (`lifecycle.py`, `rules.py`, a feature-specific module), not inline in an
  `api/*.py` handler.
- **A business rule enforced only in the frontend doesn't count.** The
  backend is the only enforcement that matters; a frontend check is a UX
  nicety, not a substitute (root `CLAUDE.md`'s known-pitfall #3).
- **Frontend types and the design system are both hand-maintained**, not
  generated — see the two rows above.
- **`ConfirmDialog`** (`components/shared/confirm-dialog.tsx`) is the one
  destructive-action confirmation primitive, already wired into cancel/
  remove/delete flows across the app — reuse it rather than inventing a
  second one.
- Deeper traps that have actually caused a bug here (timezone comparisons,
  the exclusion constraint's status list, a schema change the
  migration doesn't carry) are tracked in root `CLAUDE.md`'s "Known pitfalls" —
  not repeated here.

## Keeping this current

A **living document**: update it only when a change makes a line above
inaccurate, or introduces a genuinely new subsystem/boundary worth knowing
at a glance. Don't touch it for a bug fix, a new endpoint on an existing
router, a new page inside an existing area, or anything that doesn't shift
*where* responsibility lives. Prefer a small, targeted edit over a rewrite,
and never let this accumulate history — that belongs in
`docs/evidence-and-evolution.md` or commit messages, not here. See
`update-docs` for the trigger, and `architecture-review`/`refactoring` for
when a change is structural enough to warrant one.
