<!-- Generováno skriptem docs/wiki/gen-code-reference.py z docstringů v kódu. Neupravujte ručně: upravte docstring v kódu a skript spusťte znovu. -->

# Backend: moduly, třídy a funkce

[← Domů](README.md) · [API: endpointy](07-api.md) · [Frontend](09-frontend.md)

Celý balíček `backend/src/reservations/`: u každého modulu jeho docstring, pak každá třída (s metodami) a funkce se signaturou, odkazem na řádek a celým docstringem. Revize migrací (`migrations/versions/`) nejsou zahrnuté: jsou to záznamy historie schématu, ne API.

Kudy začít: stavový automat rezervace je [`lifecycle.py`](#lifecyclepy), obchodní pravidla [`rules.py`](#rulespy) a [`booking_validation.py`](#booking_validationpy), tabulka rezervací s exclusion constraintem [`models/reservation.py`](#modelsreservationpy).

Zdokumentováno **644 z 644** (100 %). Počítá se modul, každá třída, funkce i metoda.


## Doména a služby


[`__init__.py`](#__init__py) · [`achievements.py`](#achievementspy) · [`activity.py`](#activitypy) · [`approval_service.py`](#approval_servicepy) · [`audit.py`](#auditpy) · [`booking_validation.py`](#booking_validationpy) · [`calendar_export.py`](#calendar_exportpy) · [`challenges.py`](#challengespy) · [`chat.py`](#chatpy) · [`chat_hub.py`](#chat_hubpy) · [`config.py`](#configpy) · [`db.py`](#dbpy) · [`deps.py`](#depspy) · [`images.py`](#imagespy) · [`lifecycle.py`](#lifecyclepy) · [`main.py`](#mainpy) · [`notifications.py`](#notificationspy) · [`observability.py`](#observabilitypy) · [`opening_hours.py`](#opening_hourspy) · [`payment_gateway.py`](#payment_gatewaypy) · [`payments.py`](#paymentspy) · [`pricing.py`](#pricingpy) · [`push_delivery.py`](#push_deliverypy) · [`rate_limit.py`](#rate_limitpy) · [`ratings.py`](#ratingspy) · [`rules.py`](#rulespy) · [`security.py`](#securitypy) · [`seed.py`](#seedpy) · [`venue_access.py`](#venue_accesspy) · [`waitlist_service.py`](#waitlist_servicepy) · [`worker.py`](#workerpy)


### `__init__.py`

[Zdrojový soubor](../../backend/src/reservations/__init__.py)


Sports court reservation system.



### `achievements.py`

[Zdrojový soubor](../../backend/src/reservations/achievements.py)


Achievement catalog and awarding logic — entirely derived from existing reservation/review/join-request history, no new user input required. Kept out of the route handlers the same way rules.py/lifecycle.py are.


- **[`class AchievementStats`](../../backend/src/reservations/achievements.py#L30)**


  Per-user counters the achievement predicates read, all derived from history (`_compute_stats`). `weeks_played` holds ISO (year, week) pairs of completed games in venue-local time; it only feeds `current_streak_weeks`.


- **[`class AchievementDef`](../../backend/src/reservations/achievements.py#L50)**


  One catalog entry: a stable `key` (stored in UserAchievement), the user-facing `title`/`description`/`icon`, and `check`, the predicate over `AchievementStats` that decides whether it is earned.


- **[`def _compute_stats(db: Session, user_id: uuid.UUID) -> AchievementStats`](../../backend/src/reservations/achievements.py#L63)**


  Recompute every `AchievementStats` counter for `user_id` from the database.

  COMPLETED reservations drive the play counters (distinct courts, sports, early-bird starts before 08:00 and night-owl starts at/after 20:00 venue local); NO_SHOW reservations, guests invited, ACCEPTED join requests and reviews are counted separately. The streak counts consecutive ISO weeks with a completed game going back from the current week, or from last week while the current one has no game yet — it resets to 0 only once a whole week has passed without one. Read-only; one query per counter.


- **[`def evaluate_and_award(db: Session, user_id: uuid.UUID) -> list[AchievementDef]`](../../backend/src/reservations/achievements.py#L232)**


  Recomputes stats for a user and inserts UserAchievement rows for any newly-earned achievements, notifying them. Doesn't commit — callers already do that after their own transition/notify calls.


- **[`def player_stats(db: Session, user_id: uuid.UUID) -> AchievementStats`](../../backend/src/reservations/achievements.py#L269)**


  Public read-only access to the computed `AchievementStats` for `user_id` (profile/statistics views); same as `_compute_stats`.



### `activity.py`

[Zdrojový soubor](../../backend/src/reservations/activity.py)


Activity feed — emit_activity() is called at the point of action across several modules (social.py, teams.py, ratings.py, challenges.py, achievements.py, reservations.py) rather than the feed being assembled as a live union query across five differently-shaped tables at read time: cheaper to read, and each call site already knows exactly what happened. See models/activity_event.py for why `type` is a plain string.


- **[`def emit_activity(db: Session, user_id: uuid.UUID, type_: str, **payload: object) -> None`](../../backend/src/reservations/activity.py#L15)**


  Append an ActivityEvent for `user_id` to the caller's session.

  `type_` is the event kind (a plain string, see models/activity_event.py) and the keyword arguments become its JSON `payload`. Only `db.add` — no flush or commit; the event lands with the caller's transaction.



### `approval_service.py`

[Zdrojový soubor](../../backend/src/reservations/approval_service.py)


The approval process for courts that require it (BR-11 / BR-12 in docs/specification.md): computing the approval deadline and moving a held reservation into PENDING_APPROVAL, telling the people who have to act.


- **[`def approval_deadline(start_time: datetime, now: datetime | None=None) -> datetime`](../../backend/src/reservations/approval_service.py#L21)**


  BR-12: min(submission + APPROVAL_WINDOW, start) — never later than the slot itself, so a request can't be decided after the game began.


- **[`def notify_approval_requested(db: Session, reservation: Reservation) -> None`](../../backend/src/reservations/approval_service.py#L28)**


  Owner gets a receipt; the managers of the court's venue — and the admins, who can decide anywhere — learn there is something to decide.


- **[`def submit_for_approval(db: Session, reservation: Reservation, actor_id) -> None`](../../backend/src/reservations/approval_service.py#L50)**


  PENDING -&gt; PENDING_APPROVAL: the player's Confirm on an approval-required court.

  Runs `lifecycle.transition` (raises TransitionRejected 409 if a guard fails), then sets the BR-12 approval deadline and notifies the owner and the venue's staff. The caller holds the reservation lock and commits.



### `audit.py`

[Zdrojový soubor](../../backend/src/reservations/audit.py)


Audit log writer (ADR-007).

An `after_flush` listener on every session from `db.make_session_factory` turns each flushed create/update/delete of an audited model into an `audit_log` row, inserted on the same connection — so it commits or rolls back together with the change itself. No route has to remember to call it.

Only the fields listed in AUDITED_FIELDS are recorded. It's an allowlist on purpose: a new column (or a secret like `password_hash`/`calendar_token`) never ends up in the log unless someone adds it here.


- **[`def _jsonable(value: Any) -> Any`](../../backend/src/reservations/audit.py#L81)**


  Convert one attribute value to a JSON-safe form for `audit_log.changes`: enums to their value, UUIDs and dates/times to strings, Decimals to float, lists/tuples element-wise; anything else unchanged.


- **[`def _row(obj: Any, action: AuditAction, changes: dict[str, list[Any]]) -> dict[str, Any]`](../../backend/src/reservations/audit.py#L100)**


  Build one `audit_log` insert row for `obj`.

  The actor and request id come from the current request context (observability.py); outside a request — e.g. the background worker — both are None. `changes` maps field name to `[old, new]`.


- **[`def _updated_fields(obj: Any, fields: tuple[str, ...]) -> dict[str, list[Any]]`](../../backend/src/reservations/audit.py#L121)**


  Return `{field: [old, new]}` for every audited field of a dirty `obj` whose value really changed in this flush, read from SQLAlchemy attribute history.


- **[`def _record_changes(session: Session, _flush_context: Any) -> None`](../../backend/src/reservations/audit.py#L137)**


  `after_flush` listener: write audit rows for this flush.

  For each new, dirty or deleted object of a type in AUDITED_FIELDS it records a CREATE (non-null fields as `[None, value]`), UPDATE (only changed fields; skipped if none) or DELETE (`[value, None]`). All rows go in one INSERT on the session's own connection, so they share the transaction.


- **[`def install(factory: sessionmaker) -> None`](../../backend/src/reservations/audit.py#L174)**


  Register `_record_changes` as an `after_flush` listener on `factory`, exactly once per factory (idempotent; see the comment for why a flag is used).



### `booking_validation.py`

[Zdrojový soubor](../../backend/src/reservations/booking_validation.py)


Checks shared by new bookings, reschedules, and recurring-series occurrences — kept out of the route handlers so they stay easy to read.


- **[`def _overlapping_facility_block(db: Session, court_id: uuid.UUID, start_time: datetime, end_time: datetime) -> FacilityBlock | None`](../../backend/src/reservations/booking_validation.py#L28)**


  Return one FacilityBlock on `court_id` overlapping `[start_time, end_time)` (half-open, BR-01), or None.


- **[`def check_within_opening_hours(db: Session, court: Court, start_time: datetime, end_time: datetime) -> None`](../../backend/src/reservations/booking_validation.py#L42)**


  BR-04: the whole slot lies within the venue's opening hours on the venue-local day it starts (ADR-009). INVALID_INPUT (422) like the rest of the slot shape.


- **[`def check_facility_available(db: Session, court_id: uuid.UUID, start_time: datetime, end_time: datetime) -> None`](../../backend/src/reservations/booking_validation.py#L63)**


  BR-08: reject a slot that overlaps a facility block on the court.

  **Raises:** HTTPException: 409 "Court unavailable: &lt;block reason&gt;".


- **[`def find_availability_conflict(db: Session, court_id: uuid.UUID, start_time: datetime, end_time: datetime) -> str | None`](../../backend/src/reservations/booking_validation.py#L78)**


  OP-02 / REQ-03: what, if anything, makes the interval unavailable — occupancy only. User-specific rules (booking window, limits) are Create's.


- **[`def check_within_booking_window(start_time: datetime, now: datetime | None=None) -> None`](../../backend/src/reservations/booking_validation.py#L97)**


  BR-05: the start must be at least MIN_LEAD_MINUTES and at most MAX_ADVANCE_DAYS from `now` (default: current UTC instant). Both bounds are inclusive.

  **Raises:** HTTPException: 409 when the start is too soon or too far ahead.


- **[`def check_active_reservation_limit(db: Session, user: User) -> None`](../../backend/src/reservations/booking_validation.py#L120)**


  BR-07 active limit: reject when `user` already owns as many reservations in a blocking status (ACTIVE_RESERVATION_STATUSES) as their role allows.

  **Raises:** HTTPException: 409 when the limit is reached.


- **[`def check_no_show_penalty(db: Session, user: User) -> None`](../../backend/src/reservations/booking_validation.py#L142)**


  BR-07 no-show pause: reject when `user` has NO_SHOW_LIMIT or more NO_SHOW reservations that started within the last NO_SHOW_WINDOW_DAYS.

  **Raises:** HTTPException: 409 with a message explaining the pause.



### `calendar_export.py`

[Zdrojový soubor](../../backend/src/reservations/calendar_export.py)


Hand-rolled RFC 5545 (iCalendar) export — no third-party ics library needed for something this small. Two entry points: a single VEVENT for downloading one reservation, and a full VCALENDAR feed for the personal subscription URL.


- **[`def _fold(line: str) -> str`](../../backend/src/reservations/calendar_export.py#L23)**


  RFC 5545 §3.1 line folding: no physical line longer than 75 octets (UTF-8 bytes, not characters), with continuations starting with a single space. A multi-byte character is never split across two lines.


- **[`def _escape(text: str) -> str`](../../backend/src/reservations/calendar_export.py#L42)**


  Escape an iCalendar TEXT value (RFC 5545 §3.3.11): backslash, semicolon, comma and newline.


- **[`def _stamp(value: datetime) -> str`](../../backend/src/reservations/calendar_export.py#L53)**


  Format `value` as an RFC 5545 UTC date-time (`YYYYMMDDTHHMMSSZ`).


- **[`def _event_lines(reservation: Reservation) -> list[str]`](../../backend/src/reservations/calendar_export.py#L58)**


  The VEVENT lines for one reservation: a stable UID derived from its id, start/end in UTC, "&lt;Sport&gt; — &lt;court&gt;" as summary, the court name as location, and STATUS mapped through `_STATUS_MAP` (TENTATIVE / CONFIRMED / CANCELLED).


- **[`def build_single_event_ics(reservation: Reservation) -> str`](../../backend/src/reservations/calendar_export.py#L77)**


  A complete VCALENDAR document (CRLF line endings) containing just `reservation` — the per-reservation `.ics` download.


- **[`def build_calendar_feed_ics(reservations: list[Reservation]) -> str`](../../backend/src/reservations/calendar_export.py#L91)**


  A complete VCALENDAR feed of `reservations` for the personal subscription URL, named "Courtly reservations" and hinting clients to refresh hourly. The caller chooses which reservations to include.



### `challenges.py`

[Zdrojový soubor](../../backend/src/reservations/challenges.py)


Seasonal challenges — the same shape as achievements.py (compute the metric fresh each call, store only the earned/completed marker) but scoped to a time window and, optionally, one sport. Unlike the achievement catalog, a Challenge is admin/manager-authored via the API rather than hardcoded in code, so a manager can run a new seasonal push without a redeploy.


- **[`def _metric_value(db: Session, user_id: uuid.UUID, challenge: Challenge) -> int`](../../backend/src/reservations/challenges.py#L28)**


  Compute `user_id`'s current value of `challenge.metric` inside the challenge window `[starts_at, ends_at]` (both ends inclusive), filtered to `challenge.sport_type` when set.

  Reservation metrics are windowed by the reservation's start time (only COMPLETED ones count for RESERVATIONS_COMPLETED / COURTS_PLAYED; guests count regardless of reservation status); REVIEWS_WRITTEN is windowed by the review's `created_at`. Raises AssertionError for an unknown metric.


- **[`def progress(db: Session, user_id: uuid.UUID, challenge: Challenge) -> int`](../../backend/src/reservations/challenges.py#L103)**


  Public entry point: the user's current progress towards `challenge` (see `_metric_value`). Read-only.


- **[`def evaluate_and_award(db: Session, user_id: uuid.UUID, challenge: Challenge, current_progress: int) -> bool`](../../backend/src/reservations/challenges.py#L109)**


  Inserts a ChallengeCompletion if `current_progress` newly reaches the target — takes the already-computed progress rather than recomputing it, since the caller needs that value for its own response anyway. Doesn't commit — callers already do that. Returns whether this call just completed it (for a fresh notification).



### `chat.py`

[Zdrojový soubor](../../backend/src/reservations/chat.py)


Chat conversations — DM and per-reservation group chat. This module owns persistence and membership rules (same split as lifecycle.py/ waitlist_service.py: real logic here, not in the router); live delivery is chat_hub.py's in-process WebSocket registry.


- **[`def _dm_key(user_a: uuid.UUID, user_b: uuid.UUID) -> str`](../../backend/src/reservations/chat.py#L26)**


  Order-independent key for the DM between two users (`"<smaller uuid>:<larger uuid>"`), so A→B and B→A resolve to the same conversation.


- **[`def get_or_create_dm_conversation(db: Session, user_a: uuid.UUID, user_b: uuid.UUID) -> Conversation`](../../backend/src/reservations/chat.py#L33)**


  Return the DM conversation between `user_a` and `user_b`, creating it with both as participants if it doesn't exist yet.

  Flushes (to get the new conversation's id) but does not commit.


- **[`def get_or_create_reservation_conversation(db: Session, reservation: Reservation) -> Conversation`](../../backend/src/reservations/chat.py#L55)**


  Get-or-create, and re-sync participants to the reservation's current booker + guests (its `ReservationGuest` rows) every call — cheaper and less bug-prone than keeping a separate membership-change hook in every place a guest is added/removed. A guest who's later removed keeps their read history (harmless) rather than being pruned.


- **[`def get_or_create_team_conversation(db: Session, team: Team) -> Conversation`](../../backend/src/reservations/chat.py#L95)**


  Get-or-create, and fully sync participants to the team's current roster every call — unlike a reservation guest, team membership is a deliberate, ongoing relationship, so a member removed from the team also loses the conversation immediately rather than keeping stale access to it.


- **[`def is_participant(db: Session, conversation_id: uuid.UUID, user_id: uuid.UUID) -> bool`](../../backend/src/reservations/chat.py#L131)**


  True iff `user_id` is a participant of `conversation_id` — the access check every chat read/write uses.


- **[`def participant_ids(db: Session, conversation_id: uuid.UUID) -> list[uuid.UUID]`](../../backend/src/reservations/chat.py#L144)**


  User ids of every participant of `conversation_id` — the recipients for a `chat_hub.broadcast`.


- **[`def count_unread(db: Session, conversation_id: uuid.UUID, user_id: uuid.UUID, last_read_at: datetime | None) -> int`](../../backend/src/reservations/chat.py#L156)**


  Count the messages in a conversation that `user_id` hasn't read: sent by someone else after `last_read_at` (all of them when the user has never read it). Tombstoned (deleted) messages are excluded — there is nothing left in them to read. One `COUNT(*)` query.


- **[`def get_conversation_context(db: Session, conversation_id: uuid.UUID, viewer_id: uuid.UUID) -> tuple[list[User], Message | None, datetime…`](../../backend/src/reservations/chat.py#L178)**


  Participants, most recent message, the viewer's last-read time, and their unread count for one conversation — the shared assembly a "get me this one conversation" endpoint needs, whether it's chat.py's DM/ reservation routes or teams.py's team-chat route. `list_my_conversations` (api/chat.py) has its own bulk-query variant of this for listing many conversations at once — not reused here, different access pattern.


- **[`def to_conversation_out(conversation: Conversation, participants: list[User], last_message: Message | None, unread_count: int) -> Convers…`](../../backend/src/reservations/chat.py#L212)**


  The one canonical way to build a ConversationOut — shared by every router that returns one (chat.py's DM/reservation/list endpoints, teams.py's team-chat endpoint) so the shape can't drift between them.

  last_message.reactions is always [] here rather than a real per-viewer count: the conversation list only ever renders last_message.body as a preview snippet, never its reactions, so computing them for every conversation in a list would be pure wasted work.



### `chat_hub.py`

[Zdrojový soubor](../../backend/src/reservations/chat_hub.py)


In-process WebSocket connection registry for live chat delivery — same single-process tradeoff already accepted by rate_limit.py's store and worker.py's in-process task, not warranted at this scale (see root CLAUDE.md's "Known gaps"). A socket that fails to send (closed without a clean disconnect, e.g. a laptop lid closing) is pruned lazily on that failed attempt rather than tracked with a heartbeat.


- **[`def register(user_id: uuid.UUID, websocket: WebSocket) -> None`](../../backend/src/reservations/chat_hub.py#L18)**


  Add `websocket` to the set of live sockets for `user_id` (a user may have several tabs open).


- **[`def unregister(user_id: uuid.UUID, websocket: WebSocket) -> None`](../../backend/src/reservations/chat_hub.py#L24)**


  Remove `websocket` from `user_id`'s sockets, dropping the user's entry once none remain. Safe to call for an unknown user or socket.


- **[`async def broadcast(user_ids: list[uuid.UUID], payload: dict) -> None`](../../backend/src/reservations/chat_hub.py#L35)**


  Send `payload` as JSON to every live socket of every user in `user_ids`.

  A socket whose send raises is logged as dead and unregistered; the broadcast carries on with the remaining sockets. Users with no open socket are silently skipped (they see the message on next fetch).



### `config.py`

[Zdrojový soubor](../../backend/src/reservations/config.py)


Runtime configuration read from environment variables, with local-dev defaults. The insecure `SECRET_KEY` and VAPID fallbacks are deliberate dev-only conveniences (ADR-003) and must be overridden outside local dev.


- **[`class Settings`](../../backend/src/reservations/config.py#L24)**


  Snapshot of the environment taken once at import time (`settings` below).

  Attributes: `database_url`, `secret_key`, `access_token_expire_minutes`, `frontend_origin` (CORS), `upload_dir`, the VAPID keypair and contact email (Web Push, ADR-005), and `log_format`/`log_level` (observability.py).


  - [`def __init__(self) -> None`](../../backend/src/reservations/config.py#L32)


    Read each setting from its environment variable, falling back to the module-level defaults.



### `db.py`

[Zdrojový soubor](../../backend/src/reservations/db.py)


Database plumbing: the SQLAlchemy declarative base, engine and session factory construction, and the Alembic-driven schema helpers (ADR-006) used by the app at startup and by the tests.


- **[`class Base(DeclarativeBase)`](../../backend/src/reservations/db.py#L19)**


  Declarative base every ORM model in `reservations.models` inherits from; its metadata is what Alembic autogenerate compares against.


- **[`def make_engine(url: str | None=None) -> Engine`](../../backend/src/reservations/db.py#L32)**


  Create an engine for `url` (default: `settings.database_url`) with a libpq connect timeout so a down database fails fast instead of hanging.


- **[`def make_session_factory(engine: Engine) -> sessionmaker`](../../backend/src/reservations/db.py#L41)**


  Return a sessionmaker bound to `engine`, with the audit-log flush listener installed (ADR-007, `audit.install`).

  `expire_on_commit=False` keeps loaded objects readable after a commit, which route handlers rely on when serialising the response.


- **[`def alembic_config() -> Config`](../../backend/src/reservations/db.py#L55)**


  Build an in-memory Alembic Config pointing at this package's `migrations/` directory (no alembic.ini needed).


- **[`def upgrade_schema(engine: Engine, revision: str='head') -> None`](../../backend/src/reservations/db.py#L63)**


  Bring the database up to `revision` through the Alembic migrations.

  A database built by the old `create_all` (tables, but no `alembic_version`) is stamped at the baseline first rather than migrated through it — the baseline is exactly what it already has, so nothing in it is altered or recreated.


- **[`def downgrade_schema(engine: Engine, revision: str) -> None`](../../backend/src/reservations/db.py#L79)**


  Test-only: run Alembic downgrades to `revision` in one transaction on `engine` (used by `tests/test_migrations.py`; never called by the app).


- **[`def drop_schema(engine: Engine) -> None`](../../backend/src/reservations/db.py#L88)**


  Test-only: drop every table and type the models define, plus Alembic's own bookkeeping table — leaves an empty database for `upgrade_schema` (used by the test fixtures in `tests/conftest.py`; never called by the app).



### `deps.py`

[Zdrojový soubor](../../backend/src/reservations/deps.py)


FastAPI dependencies shared by the routers: the per-request database session and the authentication/role checks built on the JWT bearer token (ADR-003). Also owns the process-wide engine and session factory.


- **[`def get_db() -> Iterator[Session]`](../../backend/src/reservations/deps.py#L27)**


  Yield a fresh Session for one request and always close it afterwards. Does not commit — route handlers commit explicitly.


- **[`def get_current_user(credentials: HTTPAuthorizationCredentials | None, db: Session) -> User`](../../backend/src/reservations/deps.py#L37)**


  Resolve the bearer token to the signed-in User, or reject the request.

  Binds the user id to the request's log context (`bind_user`) on success.

  **Raises:** HTTPException: 401 when the header is missing, the token is invalid; or expired, or its subject no longer exists.


- **[`def get_current_manager(current_user: User) -> User`](../../backend/src/reservations/deps.py#L65)**


  Venue-manager-level access — ADMIN inherits everything a manager can do.


- **[`def get_current_admin(current_user: User) -> User`](../../backend/src/reservations/deps.py#L72)**


  The small set of capabilities above venue manager: granting/revoking roles and permanently deleting a court.


- **[`def get_optional_user(credentials: HTTPAuthorizationCredentials | None, db: Session) -> User | None`](../../backend/src/reservations/deps.py#L80)**


  Like get_current_user, but for endpoints that behave differently for signed-in vs anonymous visitors instead of rejecting anonymous ones.



### `images.py`

[Zdrojový soubor](../../backend/src/reservations/images.py)


Upload storage: resize + re-encode so a phone photo never ships multi-megabyte over the wire, and normalize to one predictable format/name.


- **[`def _upload_subdir(name: str) -> Path`](../../backend/src/reservations/images.py#L30)**


  Return `settings.upload_dir / name`, creating the directory if needed.


- **[`def _compress_and_store(upload: UploadFile, raw: bytes, subdir: str, max_dimension: int) -> str`](../../backend/src/reservations/images.py#L37)**


  Validate an uploaded image, normalise it and write it to disk.

  Accepts JPEG/PNG/WEBP/GIF up to MAX_UPLOAD_BYTES and MAX_IMAGE_PIXELS; applies the EXIF orientation, converts to RGB, shrinks it to fit within `max_dimension` (never enlarges) and re-encodes it as JPEG under a random UUID filename in `subdir`. The original bytes are never stored.

  **Returns:** The public URL path, `/static/<subdir>/<uuid>.jpg`.

  **Raises:** HTTPException: 400 for a disallowed content type, an oversized file,; undecodable data or too many pixels.


- **[`def compress_and_store_avatar(upload: UploadFile, raw: bytes) -> str`](../../backend/src/reservations/images.py#L99)**


  Store a user avatar (max 512 px side) under `avatars/`; see `_compress_and_store`.


- **[`def compress_and_store_team_avatar(upload: UploadFile, raw: bytes) -> str`](../../backend/src/reservations/images.py#L105)**


  Store a team avatar (max 512 px side) under `team_avatars/`; see `_compress_and_store`.


- **[`def compress_and_store_court_image(upload: UploadFile, raw: bytes) -> str`](../../backend/src/reservations/images.py#L111)**


  Store a court photo (max 1600 px side) under `courts/`; see `_compress_and_store`.


- **[`def compress_and_store_review_image(upload: UploadFile, raw: bytes) -> str`](../../backend/src/reservations/images.py#L117)**


  Store a review photo (max 1200 px side) under `reviews/`; see `_compress_and_store`.


- **[`def compress_and_store_chat_attachment(upload: UploadFile, raw: bytes) -> str`](../../backend/src/reservations/images.py#L123)**


  Store a chat image attachment (max 1200 px side) under `chat/`; see `_compress_and_store`.



### `lifecycle.py`

[Zdrojový soubor](../../backend/src/reservations/lifecycle.py)


The reservation state machine. Every status change — user-driven or from the background worker — goes through `transition()` so illegal jumps (e.g. COMPLETED -&gt; CONFIRMED) are rejected and every change leaves an audit trail in reservation_events.

Detailed design: docs/architecture-and-decisions.md § "C05 Detailed Design". The decision is two tables, read in order: `ALLOWED_TRANSITIONS` (is the edge in BR-09 at all?) and `GUARDS` (the BR-09 guard column for that edge, first failing guard wins). A rule change is a change to one of them.


- **[`class Rejection(enum.StrEnum)`](../../backend/src/reservations/lifecycle.py#L79)**


  Why the Lifecycle refused a transition — one value per guard, so a test (or a caller) can tell the reasons apart without parsing text.


- **[`class TransitionRejected(HTTPException)`](../../backend/src/reservations/lifecycle.py#L118)**


  A refused transition: always 409, with the reason as a code. An HTTPException like every other rule check here (`rules.py`, `booking_validation.py`), so routes need no mapping of their own.


  - [`def __init__(self, reason: Rejection, detail: str | None=None) -> None`](../../backend/src/reservations/lifecycle.py#L123)


    Build a 409 carrying `reason`; `detail` overrides the default message from `_MESSAGES` (used for ILLEGAL_TRANSITION and NOT_CANCELLABLE, which name the actual states).


- **[`def _lapsed(deadline: datetime | None, now: datetime) -> bool`](../../backend/src/reservations/lifecycle.py#L131)**


  BR-06 / BR-12: a deadline has passed iff `deadline < now` — at the deadline instant itself the hold or request is still alive.


- **[`def _hold_alive(r: Reservation, now: datetime, _: bool) -> Rejection | None`](../../backend/src/reservations/lifecycle.py#L142)**


  Guard: the PENDING hold must not have lapsed (BR-06), else HOLD_EXPIRED.


- **[`def _hold_lapsed(r: Reservation, now: datetime, _: bool) -> Rejection | None`](../../backend/src/reservations/lifecycle.py#L148)**


  Guard for PENDING -&gt; EXPIRED: the hold deadline must already have passed (BR-06), else HOLD_NOT_EXPIRED — the worker can't expire early.


- **[`def _court_active(r: Reservation, _now: datetime, _: bool) -> Rejection | None`](../../backend/src/reservations/lifecycle.py#L154)**


  Guard: the reservation's court must still be active, else COURT_INACTIVE.


- **[`def _no_approval_needed(r: Reservation, _now: datetime, _: bool) -> Rejection | None`](../../backend/src/reservations/lifecycle.py#L159)**


  Guard for PENDING -&gt; CONFIRMED: the court must not require approval (BR-11), else APPROVAL_REQUIRED.


- **[`def _approval_needed(r: Reservation, _now: datetime, _: bool) -> Rejection | None`](../../backend/src/reservations/lifecycle.py#L166)**


  Guard for PENDING -&gt; PENDING_APPROVAL: the court must require approval, else APPROVAL_NOT_REQUIRED.


- **[`def _manager_decision(_r: Reservation, _now: datetime, decision: bool) -> Rejection | None`](../../backend/src/reservations/lifecycle.py#L172)**


  Guard for leaving PENDING_APPROVAL by decision: the caller must be Approve/Reject (`decision=True`, BR-10), else DECISION_REQUIRED.


- **[`def _request_alive(r: Reservation, now: datetime, _: bool) -> Rejection | None`](../../backend/src/reservations/lifecycle.py#L181)**


  Guard: the approval deadline must not have lapsed (BR-12), else APPROVAL_EXPIRED — an expired request can be neither approved nor rejected.


- **[`def _request_lapsed(r: Reservation, now: datetime, _: bool) -> Rejection | None`](../../backend/src/reservations/lifecycle.py#L187)**


  Guard for PENDING_APPROVAL -&gt; EXPIRED: the approval deadline must already have passed (BR-12), else APPROVAL_NOT_EXPIRED.


- **[`def check_transition(reservation: Reservation, new_status: ReservationStatus, *, approval_decision: bool=False, now: datetime | None=None…`](../../backend/src/reservations/lifecycle.py#L225)**


  Decide whether `reservation` may move to `new_status` now. Pure: reads the reservation and its court, changes nothing; raises TransitionRejected.

  Order: the edge must be in `ALLOWED_TRANSITIONS` (else ILLEGAL_TRANSITION); an `approval_decision` is only accepted from PENDING_APPROVAL (else NOT_AWAITING_APPROVAL); then the edge's `GUARDS` run in order and the first failing one is raised. `now` defaults to the current UTC instant.

  **Raises:** TransitionRejected: 409 with the `Rejection` reason as described above.


- **[`def check_cancellable(reservation: Reservation, now: datetime | None=None, *, by_manager: bool=False) -> None`](../../backend/src/reservations/lifecycle.py#L261)**


  BR-03 (state + time part): cancellable only while PENDING, PENDING_APPROVAL or CONFIRMED and strictly before the start instant; a CONFIRMED booking cancelled by anyone but a manager of its venue also only strictly before `start - CANCEL_CUTOFF` (item 4, C08 CR-01). Who the caller is — owner or manager — is checked by the caller and passed in as `by_manager`; the default is the stricter player rule.

  Pure like `check_transition`: changes nothing. Called by the Cancel operation before `transition(..., CANCELLED)`; a facility block cancels without it (see `GUARDS` comment).

  **Raises:** TransitionRejected: 409 with NOT_CANCELLABLE, ALREADY_STARTED or; CANCEL_CUTOFF_PASSED.


- **[`def transition(db: Session, reservation: Reservation, new_status: ReservationStatus, actor_id: uuid.UUID | None=None, note: str | None=No…`](../../backend/src/reservations/lifecycle.py#L298)**


  Check, then perform: status, deadlines, audit event, payment release — all in the caller's transaction, or none of it if the check fails.

  `approval_decision=True` is passed only by Approve/Reject, after they have checked the caller is a venue manager (BR-10, BR-11). `now` is the decision instant; the worker passes the one its sweep selected with.

  Concurrency contract (not enforced here — see docs/capability-map.md): the caller must already hold a row lock on `reservation` (`SELECT ... FOR UPDATE`, e.g. `_get_owned_reservation(..., lock=True)` in `api/reservations.py`, or a `.with_for_update()`-selected row as in `worker.py`/`facility_blocks.py`) before calling this. Every call site in this codebase either does, or (waitlist accept in `api/waitlist.py`) created the row in the same uncommitted transaction, so no other transaction can see it; a new one that does neither would silently reopen the race two concurrent transitions on the same reservation would otherwise hit — this function only checks the state-machine edge, not isolation.

  Side effects on success: sets `status`; clears `hold_expires_at` on entering CONFIRMED or PENDING_APPROVAL; clears `approval_expires_at` on entering anything but PENDING_APPROVAL; adds a `ReservationEvent` for the new status; calls `payments.release_for` (for CANCELLED, REJECTED or EXPIRED it selects the payments FOR UPDATE — which autoflushes the session — marks a PAID one REFUND_PENDING and fails a PENDING one; no network I/O). Does not set `approval_expires_at` (the caller does, BR-12) and never commits.

  **Raises:** TransitionRejected: 409, from `check_transition`; nothing is changed.



### `main.py`

[Zdrojový soubor](../../backend/src/reservations/main.py)


The FastAPI application: lifespan (background worker + push dispatcher), CORS and request-context middleware, the cached `/static` upload mount, every router, and the app-wide error handling (503 for a database outage or an exhausted connection pool, logged 500 for an unhandled bug — produced inside CORSMiddleware so the browser can read it).


- **[`async def lifespan(_app: FastAPI) -> AsyncIterator[None]`](../../backend/src/reservations/main.py#L52)**


  Start the background worker loop and the Web Push dispatcher (ADR-005) as asyncio tasks for the server's lifetime, and cancel them on shutdown.

  Also configures structured logging. All of it is skipped when `PYTEST_CURRENT_TEST` is set, so tests never run a second worker.


- **[`class UnhandledErrorMiddleware`](../../backend/src/reservations/main.py#L82)**


  Turn an unhandled exception into the generic logged 500 *inside* CORSMiddleware.

  FastAPI runs an `exception_handler(Exception)` in ServerErrorMiddleware, the outermost layer, so its 500 never passed through CORSMiddleware and had no `Access-Control-Allow-Origin`: the browser reported a CORS error, the frontend never saw the response, and a form silently reset (multi-agent browser simulation, 2026-12-07). Added before CORSMiddleware, so it sits inside it. If the response has already started the exception is re-raised — nothing valid can be sent any more.


  - [`def __init__(self, app: ASGIApp) -> None`](../../backend/src/reservations/main.py#L94)


    Wrap the downstream ASGI `app`.


  - [`async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None`](../../backend/src/reservations/main.py#L98)


    Pass the connection through; on an exception before the response started, log it and send `500 {"detail": "Internal server error"}`.


- **[`class _CachedStaticFiles(StaticFiles)`](../../backend/src/reservations/main.py#L145)**


  images.py always writes a fresh UUID filename (never overwrites an existing one), so a URL under /static never changes its content — safe to tell the browser to cache it indefinitely instead of revalidating with the server on every page view.


  - [`def file_response(self, *args, **kwargs) -> Response`](../../backend/src/reservations/main.py#L151)


    Serve the file as StaticFiles does, adding a one-year `immutable` Cache-Control header.


- **[`async def database_unavailable(request: Request, exc: OperationalError) -> JSONResponse`](../../backend/src/reservations/main.py#L184)**


  The database could not be reached or dropped the connection: an outage of a dependency, not a bug, so a 503 and one ERROR line naming the operation and the driver's error (its text has host and port, never the password), without a traceback. Found missing in C10 situation 3.


- **[`async def connection_pool_exhausted(request: Request, exc: PoolTimeoutError) -> JSONResponse`](../../backend/src/reservations/main.py#L203)**


  No pooled database connection became free in time: the database side is overloaded, a dependency outage like `database_unavailable`, so the same 503 the frontend can show, and one ERROR line without a traceback.


- **[`async def log_unhandled_exception(request: Request, exc: Exception) -> JSONResponse`](../../backend/src/reservations/main.py#L220)**


  Routers raise HTTPException deliberately (handled by FastAPI's own default handler, untouched by this); this only catches genuine bugs — previously an unhandled exception produced no application-level log line anywhere. Not a logging platform, just the minimum that makes an unexpected 500 visible instead of silent.


- **[`def health() -> dict[str, str]`](../../backend/src/reservations/main.py#L231)**


  Liveness probe. Public, no authentication; always returns `{"status": "ok"}` while the process is serving requests. Does not touch the database.



### `notifications.py`

[Zdrojový soubor](../../backend/src/reservations/notifications.py)


Creating in-app notifications (and queueing their Web Push copy, ADR-005). Every module that tells a user something goes through `notify`.


- **[`def notify(db: Session, user_id: uuid.UUID, type_: NotificationType, title: str, message: str) -> Notification | None`](../../backend/src/reservations/notifications.py#L18)**


  Record an in-app notification and, if the user has a push subscription, queue a Web Push for it — both in the caller's transaction, with no network I/O (ADR-005). The push is sent by `push_delivery.py` after the caller commits; a rollback drops both.

  Returns the new Notification, or None (nothing recorded, no push) when the user has muted this notification type.



### `observability.py`

[Zdrojový soubor](../../backend/src/reservations/observability.py)


Structured application logs (ADR-007).

Every request gets a request id (a valid incoming `X-Request-ID`, else a fresh one), echoed back in the response header and attached — together with the signed-in user's id — to every `reservations.*` log line written while that request is handled, and to the audit log rows it causes (`audit.py`).

`configure_logging()` is only called by the running server (`main.py`'s lifespan); under pytest the stdlib defaults stay in place so `caplog` sees records as usual.


- **[`class RequestContext`](../../backend/src/reservations/observability.py#L30)**


  Per-request logging context: the request id and, once authenticated, the user id (both strings).


- **[`def current_context() -> RequestContext | None`](../../backend/src/reservations/observability.py#L47)**


  The RequestContext of the request being handled, or None outside a request (e.g. in the background worker).


- **[`def bind_user(user_id: uuid.UUID) -> None`](../../backend/src/reservations/observability.py#L53)**


  Record `user_id` on the current request's context so later log lines and audit rows carry it. No-op outside a request.


- **[`class RequestContextMiddleware`](../../backend/src/reservations/observability.py#L61)**


  Pure ASGI (not BaseHTTPMiddleware) so the context is set in the same task the route runs in, and the status code is read off the response as it's sent.


  - [`def __init__(self, app: ASGIApp) -> None`](../../backend/src/reservations/observability.py#L66)


    Wrap the downstream ASGI `app`.


  - [`async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None`](../../backend/src/reservations/observability.py#L70)


    Handle one ASGI connection.

    Non-HTTP scopes (WebSockets, lifespan) pass straight through. For HTTP it adopts a valid incoming `X-Request-ID` (else generates one), installs the RequestContext, adds the id to the response headers, and after the response — even if the app raised — writes one `reservations.access` line with method, route template, status (500 if no response started), user and duration.


- **[`class ContextFilter(logging.Filter)`](../../backend/src/reservations/observability.py#L146)**


  Stamps the current request's id and user on a record, unless the caller already passed them (the access log line does).


  - [`def filter(self, record: logging.LogRecord) -> bool`](../../backend/src/reservations/observability.py#L150)


    Set `request_id`/`user_id` on `record` from the current context where missing; never drops a record.


- **[`def _fields(record: logging.LogRecord) -> dict[str, object]`](../../backend/src/reservations/observability.py#L161)**


  The structured fields of `record`: request/user id plus any `extra=` attributes, with None values dropped.


- **[`def _timestamp(record: logging.LogRecord) -> str`](../../backend/src/reservations/observability.py#L178)**


  The record's creation time as an ISO-8601 UTC string with millisecond precision.


- **[`class JsonFormatter(logging.Formatter)`](../../backend/src/reservations/observability.py#L186)**


  One JSON object per line — for anything that ships logs somewhere.


  - [`def format(self, record: logging.LogRecord) -> str`](../../backend/src/reservations/observability.py#L189)


    Render `record` as one JSON object (ts, level, logger, message, structured fields, and `exc` if there is an exception).


- **[`class KeyValueFormatter(logging.Formatter)`](../../backend/src/reservations/observability.py#L204)**


  Readable in a terminal, still greppable: `... message key=value`.


  - [`def format(self, record: logging.LogRecord) -> str`](../../backend/src/reservations/observability.py#L207)


    Render `record` as `<ts> <LEVEL> <logger> <message> key=value ...`, followed by the traceback if there is one.


- **[`def configure_logging(log_format: str, level: str) -> None`](../../backend/src/reservations/observability.py#L219)**


  Install one stderr handler on the `reservations` logger with the context filter and the formatter for `log_format` ("json", anything else = key=value), set its level, stop propagation to the root logger, and disable uvicorn's duplicate access log. Called only from the server's lifespan.



### `opening_hours.py`

[Zdrojový soubor](../../backend/src/reservations/opening_hours.py)


Venue opening hours, read from the database (ADR-009).

Times are venue-local wall-clock minutes since midnight. Every comparison converts the instant to VENUE_TZ first (known pitfall #1).


- **[`def add_default_hours(db: Session, venue: Venue) -> None`](../../backend/src/reservations/opening_hours.py#L21)**


  Add the default 07:00–22:00 opening hours for all seven weekdays of a newly created `venue` to the session (no flush).


- **[`def weekly_hours(db: Session, venue_id: uuid.UUID) -> dict[int, tuple[int, int]]`](../../backend/src/reservations/opening_hours.py#L35)**


  {weekday: (opens_minute, closes_minute)}; a missing weekday is closed.


- **[`def hours_on(db: Session, venue_id: uuid.UUID, day: date) -> tuple[datetime, datetime] | None`](../../backend/src/reservations/opening_hours.py#L43)**


  Opening and closing instants on a venue-local calendar day, or None when the venue is closed that day.


- **[`def instants(day: date, minutes: tuple[int, int]) -> tuple[datetime, datetime]`](../../backend/src/reservations/opening_hours.py#L52)**


  Turn venue-local `(opens_minute, closes_minute)` on `day` into two zone-aware datetimes in VENUE_TZ.



### `payment_gateway.py`

[Zdrojový soubor](../../backend/src/reservations/payment_gateway.py)


The payment gateway boundary (ADR-010).

No real provider is integrated yet: `MockGateway` approves every charge (unless asked to decline one) and every refund, without any network I/O. A real provider (Stripe, GoPay, ...) would implement the same two calls. Only `payments.py` may import this module — `tests/test_architecture.py` enforces it — so the vendor never leaks into a route or a business transaction, the same rule ADR-005 set for Web Push.


- **[`class ChargeResult`](../../backend/src/reservations/payment_gateway.py#L17)**


  Outcome of `PaymentGateway.charge`: `ok`, the provider's reference for a successful charge (needed to refund it later), or an `error` message.


- **[`class RefundResult`](../../backend/src/reservations/payment_gateway.py#L27)**


  Outcome of `PaymentGateway.refund`: `ok`, or an `error` message.


- **[`class PaymentGateway(Protocol)`](../../backend/src/reservations/payment_gateway.py#L34)**


  The two calls `payments.py` needs from a payment provider; `name` identifies the provider. Implementations do network I/O, so they are only called outside a database transaction (ADR-010).


  - [`def charge(self, payment_id: uuid.UUID, amount: Decimal, currency: str, *, decline: bool=False) -> ChargeResult`](../../backend/src/reservations/payment_gateway.py#L41)


    Charge `amount` in `currency` for our payment `payment_id` (usable as an idempotency key). `decline` asks a test gateway to refuse; a real provider may ignore it. Must not raise for a declined card — report it as `ok=False`.


  - [`def refund(self, provider_ref: str, amount: Decimal, currency: str) -> RefundResult`](../../backend/src/reservations/payment_gateway.py#L55)


    Refund `amount` in `currency` of the charge identified by `provider_ref`; a failure is reported as `ok=False`.


- **[`class MockGateway`](../../backend/src/reservations/payment_gateway.py#L61)**


  Stands in for a provider until one is chosen. `decline=True` lets a client (and the tests) exercise the failure path on purpose.


  - [`def charge(self, payment_id: uuid.UUID, amount: Decimal, currency: str, *, decline: bool=False) -> ChargeResult`](../../backend/src/reservations/payment_gateway.py#L67)


    Approve the charge with reference `mock_<payment id hex>`, or decline it when `decline=True`. No I/O.


  - [`def refund(self, provider_ref: str, amount: Decimal, currency: str) -> RefundResult`](../../backend/src/reservations/payment_gateway.py#L81)


    Always succeed. No I/O.


- **[`def get_gateway() -> PaymentGateway`](../../backend/src/reservations/payment_gateway.py#L89)**


  The gateway currently in use (MockGateway unless a test swapped it with `set_gateway`).


- **[`def set_gateway(gateway: PaymentGateway) -> None`](../../backend/src/reservations/payment_gateway.py#L95)**


  Test-only: swap in a gateway that fails or records calls (never called by the app, which always uses the default mock gateway).



### `payments.py`

[Zdrojový soubor](../../backend/src/reservations/payments.py)


Payments for reservations (ADR-010) — the only module that talks to the payment gateway.

The rule from ADR-005 holds here too: no gateway call inside a business transaction. Paying is three steps — record a PENDING payment and commit; call the gateway with no transaction open; record the result in a new transaction. Refunds are only *queued* where a reservation is released (`release_for`, called by `lifecycle.transition`); `process_refunds` in the background worker makes the gateway calls, and a venue manager hands cash back at the desk (`refund_cash`).

Paying never changes a reservation's status: a reservation is confirmed by the specified Confirm/Approve flow whether or not it has been paid (decision recorded in ADR-010).


- **[`def _amount_due(reservation: Reservation) -> Decimal`](../../backend/src/reservations/payments.py#L67)**


  The reservation's `price_total`, which is what a payment charges.

  **Raises:** HTTPException: 409 when the reservation has no positive price.


- **[`def _add(db: Session, payment: Payment) -> Payment`](../../backend/src/reservations/payments.py#L80)**


  Add and flush a new Payment. A flush that violates the database's one-live-payment-per-reservation uniqueness rolls the session back.

  **Raises:** HTTPException: 409 "already paid or being paid" on that IntegrityError.


- **[`def pay_online(db: Session, reservation_id, payer: User, *, decline: bool=False) -> Payment`](../../backend/src/reservations/payments.py#L98)**


  Charge the booker for their reservation. Commits twice, around the gateway call; returns the payment as PAID, FAILED or — if the reservation was released while the charge ran — REFUND_PENDING.

  Step 1 locks the reservation (`FOR UPDATE`), records a PENDING payment and commits; step 2 calls the gateway with no transaction open; step 3 re-reads and locks the payment and records the outcome (notifying the payer on PAID). The gateway is never called while a reservation lock is held (ADR-010).

  **Raises:** HTTPException: 404 unknown reservation; 403 the payer is not the; booker; 409 the reservation isn't in a payable status, has no; price, or already has a live payment.


- **[`def record_cash(db: Session, reservation: Reservation, manager: User) -> Payment`](../../backend/src/reservations/payments.py#L185)**


  A venue manager took the price in cash. Caller holds the reservation lock, has checked the manager's venue, and commits.

  Creates a PAID cash payment for the booker, recorded by `manager`, and notifies the booker. Raises HTTPException 409 if the reservation is not CONFIRMED/CHECKED_IN/COMPLETED, has no price, or already has a live payment.


- **[`def refund_cash(db: Session, payment: Payment) -> None`](../../backend/src/reservations/payments.py#L214)**


  A venue manager handed a released reservation's cash back. Caller holds the payment lock, has checked the manager's venue, and commits.

  Raises HTTPException 409 unless it is a CASH payment in REFUND_PENDING.


- **[`def retry_refund(db: Session, payment: Payment) -> None`](../../backend/src/reservations/payments.py#L230)**


  Put a refund the gateway kept refusing back in the worker's queue: REFUND_FAILED -&gt; REFUND_PENDING with the attempt counter reset. The caller commits. Raises HTTPException 409 for any other status.


- **[`def latest_status_by_reservation(db: Session, reservation_ids: list) -> dict`](../../backend/src/reservations/payments.py#L243)**


  {reservation_id: status of its most recent payment}, for the reservation lists (`ReservationOut.payment_status`).


- **[`def _money(payment: Payment) -> str`](../../backend/src/reservations/payments.py#L257)**


  Format the payment's amount for a notification, e.g. `"300.00 CZK"`.


- **[`def _notify_paid(db: Session, payment: Payment) -> None`](../../backend/src/reservations/payments.py#L262)**


  Tell the payer their payment for the reservation's court was received (PAYMENT_RECEIVED notification).


- **[`def _mark_refunded(db: Session, payment: Payment) -> None`](../../backend/src/reservations/payments.py#L275)**


  Mark `payment` REFUNDED now, clear its failure reason and notify the payer (PAYMENT_REFUNDED). Does not commit.


- **[`def release_for(db: Session, reservation: Reservation) -> None`](../../backend/src/reservations/payments.py#L290)**


  Called by `lifecycle.transition` when a reservation is released. Queues the refund of a paid payment — the worker refunds an online one, a manager hands cash back (`refund_cash`) — and gives up a charge still in flight (pay_online refunds it if it goes through). No network I/O.


- **[`def process_refunds(db: Session) -> None`](../../backend/src/reservations/payments.py#L312)**


  Worker sub-task: refund queued payments, and give up abandoned ones. Holds only the payment rows' locks (SKIP LOCKED), never a reservation's.

  PENDING payments older than ABANDONED_AFTER become FAILED. Up to REFUND_BATCH online REFUND_PENDING payments are sent to the gateway: success marks them REFUNDED (payer notified); a failure counts an attempt, and after REFUND_MAX_ATTEMPTS the payment becomes REFUND_FAILED and the venue's staff are notified to resolve it by hand. The worker commits.



### `pricing.py`

[Zdrojový soubor](../../backend/src/reservations/pricing.py)


Price of a slot from the court's rates (ADR-009).

A slot is priced in half-hour steps (every slot starts on :00/:30 and lasts a whole number of half hours, BR-04). Each step costs half the hourly rate that applies at its venue-local start: the court's matching price rule for that weekday, else its base `price_per_hour`. If any step has no rate at all, the slot has no price (None) rather than a misleadingly low one.


- **[`def quote(db: Session, court: Court, start_time: datetime, end_time: datetime) -> Decimal | None`](../../backend/src/reservations/pricing.py#L22)**


  Price of booking `court` for `[start_time, end_time)`, or None.

  Walks the interval in 30-minute steps; each step costs half of the hourly rate in force at its venue-local start — the first of the court's `CourtPriceRule`s for that weekday whose `[start_minute, end_minute)` contains the step, else the court's base `price_per_hour`. Returns None as soon as a step has no rate at all. The total is rounded to cents. Read-only.



### `push_delivery.py`

[Zdrojový soubor](../../backend/src/reservations/push_delivery.py)


Web Push integration (ADR-005) — the only module that knows the push vendor API (`pywebpush`, VAPID). It drains the `push_deliveries` outbox that `notifications.notify()` fills inside business transactions, so a slow or failing push service can neither hold a reservation's row lock nor announce a change that later rolled back.

Delivery is at-least-once: a delivery that reached one of a user's subscriptions but failed transiently on another is retried as a whole.


- **[`def _send_to_subscriptions(db: Session, delivery: PushDelivery) -> str | None`](../../backend/src/reservations/push_delivery.py#L32)**


  Push to every subscription the user has right now. Returns the last transient error, or None if nothing needs retrying.


- **[`def dispatch_due(db: Session, now: datetime | None=None) -> int`](../../backend/src/reservations/push_delivery.py#L67)**


  Attempt every PENDING delivery whose next attempt is due. Rows are locked with SKIP LOCKED, so two dispatchers never send the same row at once. Returns how many deliveries were attempted.


- **[`def dispatch_once(session_factory: sessionmaker) -> None`](../../backend/src/reservations/push_delivery.py#L99)**


  One dispatcher cycle: open a session, send whatever is due (`dispatch_due`) and commit. Called repeatedly by `worker.run_push_dispatcher`.



### `rate_limit.py`

[Zdrojový soubor](../../backend/src/reservations/rate_limit.py)


In-memory, per-process rate limiting for abuse-prone endpoints.

Single-process only — this app has no server-side session store either (ADR-003), and runs as one in-process worker (`worker.py`), so an in-memory limiter matches the current deployment model rather than adding a Redis/DB dependency for a scale this project doesn't operate at. If the app is ever run as multiple processes/instances, this stops being effective and needs a shared store instead — treat that as a signal this has outgrown "no infra," not something to silently work around.


- **[`def enforce_rate_limit(key: str, *, max_attempts: int, window_seconds: float) -> None`](../../backend/src/reservations/rate_limit.py#L22)**


  Raise 429 if `key` has hit `max_attempts` within the trailing `window_seconds`.

  Counts this call as an attempt only when it is allowed (a rejected call is not recorded). Callers that want a success to not count against the window should call `reset(key)` afterward.

  **Raises:** HTTPException: 429 "Too many attempts" when the limit is reached.


- **[`def reset(key: str) -> None`](../../backend/src/reservations/rate_limit.py#L46)**


  Forget every recorded attempt for `key` — e.g. after a successful login, so it doesn't count against the window.


- **[`def reset_all() -> None`](../../backend/src/reservations/rate_limit.py#L53)**


  Test-only: clear all rate-limit state between tests.



### `ratings.py`

[Zdrojový soubor](../../backend/src/reservations/ratings.py)


Skill rating — a standard Elo update per sport, same register as everything else here (achievements.py's stats, waitlist_service.py's offers): good enough for a casual club, not a competitive-league engine.

Deliberately scoped to 1-on-1 reservations only. ReservationGuest has no "side"/team field, so a group booking (more than one guest) has no well-defined winner/loser pairing — building a team-assignment UI just to rate group games would be exactly the overengineering this app's "no overengineering" instruction calls out. A group reservation can still be marked COMPLETED and reviewed; it just isn't rateable.


- **[`def _expected_score(rating_a: int, rating_b: int) -> float`](../../backend/src/reservations/ratings.py#L23)**


  Elo expected score of a player rated `rating_a` against one rated `rating_b` (0..1).


- **[`def _get_or_create_rating(db: Session, user_id: uuid.UUID, sport_type: SportType) -> SkillRating`](../../backend/src/reservations/ratings.py#L29)**


  The user's SkillRating for `sport_type`, creating (and flushing) one at DEFAULT_RATING with zero matches if it doesn't exist.


- **[`def record_result(db: Session, sport_type: SportType, user_a: uuid.UUID, user_b: uuid.UUID, winner_user_id: uuid.UUID | None) -> None`](../../backend/src/reservations/ratings.py#L51)**


  Apply one Elo update (K = K_FACTOR) to both players' ratings for `sport_type` and count the match for each.

  `winner_user_id` None is a draw (0.5 each); equal to `user_a` is a win for A; any other value is treated as a win for B — the caller must have validated it is one of the two players. Ratings are rounded to integers. Does not commit.



### `rules.py`

[Zdrojový soubor](../../backend/src/reservations/rules.py)


Booking rules — the limits every reservation is checked against, gathered in one place so the numbers can be reasoned about (and tuned) together.


- **[`def max_active_reservations(role: UserRole) -> int`](../../backend/src/reservations/rules.py#L52)**


  BR-07 active limit for `role`; an unknown role gets the PLAYER limit.



### `security.py`

[Zdrojový soubor](../../backend/src/reservations/security.py)


Password hashing (bcrypt) and stateless JWT access tokens (HS256, ADR-003). Never log the values that pass through here.


- **[`def hash_password(password: str) -> str`](../../backend/src/reservations/security.py#L18)**


  Hash `password` with bcrypt and a fresh salt; returns the hash as a UTF-8 string for storage.


- **[`def verify_password(password: str, password_hash: str) -> bool`](../../backend/src/reservations/security.py#L24)**


  Return True iff `password` matches the stored bcrypt `password_hash`.

  A password over BCRYPT_MAX_BYTES can never match (none can be stored), so it is simply False rather than bcrypt's ValueError (a 500 at login).


- **[`def create_access_token(subject: str) -> str`](../../backend/src/reservations/security.py#L35)**


  Issue a signed JWT whose `sub` is `subject` (the user id) and which expires after `settings.access_token_expire_minutes`.


- **[`def decode_access_token(token: str) -> str`](../../backend/src/reservations/security.py#L45)**


  Verify `token`'s signature and expiry and return its `sub` claim.

  **Raises:** jwt.PyJWTError: the token is malformed, tampered with or expired; (callers in deps.py map this to 401).



### `seed.py`

[Zdrojový soubor](../../backend/src/reservations/seed.py)


Seed demo courts (with amenities), a demo player + teammate + venue manager + admin account, a handful of demo reservations (with history, a review, a favorite, a guest invite, notifications) and one facility block so the frontend has something real to look at.

Run with: uv run python -m reservations.seed


- **[`def _slot(days_ahead: int, hour: int, duration_minutes: int=60) -> tuple[datetime, datetime]`](../../backend/src/reservations/seed.py#L158)**


  A `(start, end)` pair `days_ahead` days from today at `hour`:00 venue-local time, lasting `duration_minutes`.


- **[`def main() -> None`](../../backend/src/reservations/seed.py#L169)**


  Bring the database to the latest migration, then idempotently seed the demo data: venue with default opening hours, courts and price rules, the four demo accounts (the venue manager assigned to the venue), the player's upcoming/past reservations with their events, a review, a guest invite, a favorite, two notifications, a facility block, and awarded achievements.

  Each part is only created when its marker data is missing, so re-running it adds nothing twice. Commits as it goes and prints the demo logins. Bypasses the API and the Lifecycle on purpose (statuses are set directly).



### `venue_access.py`

[Zdrojový soubor](../../backend/src/reservations/venue_access.py)


Which venues a user may manage (ADR-008).

`get_current_manager` (deps.py) still answers "is this a manager at all"; these helpers answer "a manager of *what*". An ADMIN manages every venue; a VENUE_MANAGER only the venues in `venue_managers`; anyone else none.


- **[`def managed_venue_ids(db: Session, user: User) -> set[uuid.UUID] | None`](../../backend/src/reservations/venue_access.py#L16)**


  None means "every venue" (an admin); otherwise the explicit set.


- **[`def manages_venue(db: Session, user: User, venue_id: uuid.UUID) -> bool`](../../backend/src/reservations/venue_access.py#L27)**


  True iff `user` may manage `venue_id`: an admin always, a venue manager only for an assigned venue.


- **[`def require_venue_manager(db: Session, user: User, venue_id: uuid.UUID) -> None`](../../backend/src/reservations/venue_access.py#L34)**


  Raise 403 unless `user` manages `venue_id` (ADR-008, BR-10 venue scope).

  **Raises:** HTTPException: 403 "You don't manage this venue".


- **[`def require_court_manager(db: Session, user: User, court: Court) -> None`](../../backend/src/reservations/venue_access.py#L44)**


  Raise 403 unless `user` manages the venue `court` belongs to (see `require_venue_manager`).


- **[`def managed_courts_filter(db: Session, user: User, court_id_column: ColumnElement) -> ColumnElement[bool]`](../../backend/src/reservations/venue_access.py#L50)**


  A WHERE clause limiting a query to courts the user manages — for the manager-facing lists and reports.


- **[`def venue_staff(db: Session, venue_id: uuid.UUID) -> list[User]`](../../backend/src/reservations/venue_access.py#L61)**


  Who has to act on something at a venue: its managers and every admin.



### `waitlist_service.py`

[Zdrojový soubor](../../backend/src/reservations/waitlist_service.py)


Offering a freed-up slot to the waitlist. Matching is by exact court+start+end — the waitlist is for a specific slot, not a fuzzy time range.


- **[`def offer_next(db: Session, court_id: uuid.UUID, start_time: datetime, end_time: datetime) -> WaitlistEntry | None`](../../backend/src/reservations/waitlist_service.py#L15)**


  Called right after a slot frees up (cancel/expire). Offers it to the earliest still-WAITING entry for that exact slot, if any.



### `worker.py`

[Zdrojový soubor](../../backend/src/reservations/worker.py)


In-process background worker — no Celery/Redis needed for this scale. One asyncio task, woken every TICK_SECONDS, does all the housekeeping a real reservation engine needs on its own:

- expire PENDING holds nobody confirmed in time - expire PENDING_APPROVAL requests no venue manager decided in time - send a one-time reminder ~2h before a confirmed slot starts - auto-complete reservations whose slot has passed - expire unanswered waitlist offers and cascade to the next person - refund payments of released reservations through the gateway (ADR-010)

A second, faster loop drains the Web Push outbox (ADR-005). Both loops run their synchronous DB/HTTP work in a thread, so a slow push service or a long tick never blocks the event loop that serves API requests.


- **[`def _expire_stale_holds(db) -> None`](../../backend/src/reservations/worker.py#L41)**


  BR-06 / REQ-05: move every PENDING reservation whose hold deadline has passed to EXPIRED via `lifecycle.transition` (rows locked FOR UPDATE SKIP LOCKED), notify the owner, and offer the freed slot to the waitlist.


- **[`def _expire_stale_approvals(db) -> None`](../../backend/src/reservations/worker.py#L76)**


  BR-12 / REQ-10: move every PENDING_APPROVAL request whose approval deadline has passed to EXPIRED (FOR UPDATE SKIP LOCKED), notify the owner, and offer the freed slot to the waitlist.


- **[`def _send_reminders(db) -> None`](../../backend/src/reservations/worker.py#L110)**


  Send the one-time "Upcoming reservation" notification for CONFIRMED or CHECKED_IN reservations starting within REMINDER_LEAD from now, stamping `reminder_sent_at` so it never repeats. The start time in the text is the venue's wall clock (VENUE_TZ), not UTC — known pitfall #1.


- **[`def _auto_complete(db) -> None`](../../backend/src/reservations/worker.py#L141)**


  A slot that's ended either has someone who checked in (COMPLETED) or doesn't (NO_SHOW) — CONFIRMED reservations never checked in are the latter, which also feeds the no-show booking penalty.


- **[`def _expire_waitlist_offers(db) -> None`](../../backend/src/reservations/worker.py#L177)**


  Expire OFFERED waitlist entries whose offer window has passed and pass each slot on to the next WAITING entry (`waitlist_service.offer_next`).


- **[`def tick(session_factory: sessionmaker) -> None`](../../backend/src/reservations/worker.py#L206)**


  Run every housekeeping sub-task once, each in its own session and transaction (committed on success). An exception in one sub-task is logged and rolled back without affecting the others.


- **[`async def run_forever(session_factory: sessionmaker) -> None`](../../backend/src/reservations/worker.py#L220)**


  The main worker loop: run `tick` in a thread every TICK_SECONDS until the task is cancelled (at app shutdown). A failing tick is logged, never fatal.


- **[`async def run_push_dispatcher(session_factory: sessionmaker) -> None`](../../backend/src/reservations/worker.py#L231)**


  The Web Push outbox loop (ADR-005): run `push_delivery.dispatch_once` in a thread every DISPATCH_SECONDS until cancelled; failures are logged, never fatal.



## API (routery)


[`api/__init__.py`](#api__init__py) · [`api/activity.py`](#apiactivitypy) · [`api/admin.py`](#apiadminpy) · [`api/auth.py`](#apiauthpy) · [`api/challenges.py`](#apichallengespy) · [`api/chat.py`](#apichatpy) · [`api/courts.py`](#apicourtspy) · [`api/facility_blocks.py`](#apifacility_blockspy) · [`api/favorites.py`](#apifavoritespy) · [`api/notifications.py`](#apinotificationspy) · [`api/payments.py`](#apipaymentspy) · [`api/push.py`](#apipushpy) · [`api/ratings.py`](#apiratingspy) · [`api/reservations.py`](#apireservationspy) · [`api/reviews.py`](#apireviewspy) · [`api/social.py`](#apisocialpy) · [`api/stats.py`](#apistatspy) · [`api/teams.py`](#apiteamspy) · [`api/venues.py`](#apivenuespy) · [`api/waitlist.py`](#apiwaitlistpy)


### `api/__init__.py`

[Zdrojový soubor](../../backend/src/reservations/api/__init__.py)


FastAPI routers, one module per resource (reservations, courts, auth, payments, ...); each defines `router`, which `main.py` mounts on the app.



### `api/activity.py`

[Zdrojový soubor](../../backend/src/reservations/api/activity.py)


The social activity feed — read side of the `ActivityEvent` rows that `reservations.activity.emit_activity` writes (matches reported, teams joined, players followed, challenges completed).


- **[`def get_activity_feed(limit: int=Query(default=30, ge=1), offset: int=Query(default=0, ge=0), db: Session, current_user: User) -> list[Ac…`](../../backend/src/reservations/api/activity.py#L18)**


  Return recent activity events of the players the caller follows.

  Newest first, paged with `limit` (at least 1, silently capped at 100 — the feed's "load more" keeps growing `limit` and relies on the cap) and `offset` (&gt;= 0); a value below those bounds is rejected with 422. The caller's own events are not included unless they follow themselves (which `follow_player` refuses). Returns an empty list when the caller follows nobody. Each item carries the acting user and the event's free-form `payload` as stored.



### `api/admin.py`

[Zdrojový soubor](../../backend/src/reservations/api/admin.py)


Back-office endpoints for venue managers and admins: dashboard stats, user list and role changes, CSV export, a court-utilization heatmap and the audit log.

Reservation and court figures are scoped to the venues the caller manages (every venue for an admin, ADR-008); user listings are global. The audit log is admin-only (ADR-007).


- **[`def _csv_safe(value: object) -> object`](../../backend/src/reservations/api/admin.py#L58)**


  Prefix a string cell that starts like a formula with an apostrophe, so a spreadsheet opening the export shows it as text instead of running it (OWASP CSV injection). Non-string values pass through unchanged.


- **[`def get_stats(days: int=Query(default=30, ge=1, le=180), db: Session, manager: User) -> AdminStats`](../../backend/src/reservations/api/admin.py#L68)**


  Return the dashboard statistics for the caller's venues (ADR-008).

  Requires a venue manager or admin (403 otherwise). Reservation figures — total, per-status breakdown, no-show rate, bookings created in the last `days` days, the five most-booked courts, and bookings per venue-local start hour — cover only courts of the venues the caller manages (all of them for an admin); `total_courts` is scoped the same way, `total_users` is global.

  The no-show rate is `NO_SHOW / (COMPLETED + NO_SHOW)`, 0 when neither has happened. "Most-booked" and "busiest hours" count only bookings that really took the court: CONFIRMED, CHECKED_IN, COMPLETED and NO_SHOW.


- **[`def list_users(limit: int=Query(default=100, ge=1, le=200), offset: int=Query(default=0, ge=0), db: Session, _manager: User) -> list[User…`](../../backend/src/reservations/api/admin.py#L169)**


  List user accounts, newest first, with their reservation counters.

  Requires a venue manager or admin (403 otherwise). Not venue-scoped — every account is listed, paginated by `limit`/`offset`. Each row carries the user's count of reservations in a blocking state (BR-02, the statuses the BR-07 active limit counts) and their all-time NO_SHOW count, computed with two grouped queries for the whole page.


- **[`def update_user_role(user_id: uuid.UUID, payload: UserRoleUpdate, db: Session, manager: User) -> UserAdminOut`](../../backend/src/reservations/api/admin.py#L222)**


  Change a user's role (PLAYER, VENUE_MANAGER or ADMIN).

  Requires a venue manager or admin. A venue manager may only toggle PLAYER &lt;-&gt; VENUE_MANAGER: granting ADMIN, or changing an existing admin's role, is 403 for anyone but an admin. Nobody can change their own role (409); 404 for an unknown user.

  Any role other than VENUE_MANAGER drops all of the user's venue assignments, so a re-promoted manager regains no venue silently — an admin assigns venues afresh (ADR-008). A non-admin may only demote a manager whose every assignment is at a venue they themselves manage (403 otherwise). Returns the user with fresh reservation counters.


- **[`def export_reservations_csv(status: ReservationStatus | None=Query(default=None), db: Session, manager: User) -> StreamingResponse`](../../backend/src/reservations/api/admin.py#L310)**


  Download the caller's venues' reservations as a CSV file.

  Requires a venue manager or admin (403 otherwise). Rows are scoped to the venues the caller manages (ADR-008), newest start first, optionally limited to one `status` so the file matches the filter shown in the admin UI. Columns: id, court, sport, booked_by, email, start_time, end_time, status, created_at (times as ISO 8601). A text cell starting with = + - @, a tab or a carriage return gets a leading apostrophe so a spreadsheet won't run it as a formula (OWASP CSV injection). Served as an attachment named `reservations.csv`.


- **[`def get_court_utilization(court_id: uuid.UUID, days: int=Query(default=30, ge=1, le=180), db: Session, manager: User) -> CourtUtilization`](../../backend/src/reservations/api/admin.py#L375)**


  Return a weekday × hour occupancy grid for one court over the last `days` days.

  Feeds the admin heatmap, so managers can spot dead and busy hours. Only a manager of the court's venue or an admin (403 otherwise; 404 for an unknown court).

  For each venue-local (weekday, hour) cell, `possible_count` is how many times that hour was open in the window, from the venue's opening hours (ADR-009), and `booked_count` how many reservations occupied it — real bookings (`REAL_BOOKING_STATUSES`, the same set the dashboard's busiest hours use) that started within the window and before now, each counted in every venue-local hour its [start, end) interval touches, so a 90-minute booking or one starting at :30 counts in two hours. The grid spans the earliest opening to the latest closing across the week, so a cell where the venue is closed has `possible_count` 0.


- **[`def list_audit_log(entity_type: str | None=Query(default=None, max_length=50, description='Table name, e.g. courts'), entity_id: uuid.UUI…`](../../backend/src/reservations/api/admin.py#L466)**


  List audit-log entries, newest first (ADR-007).

  Admin-only (403 otherwise): the log spans every venue and every user's account changes. Filter by table name (`entity_type`, e.g. `courts`), entity id, acting user or action (CREATE/UPDATE/DELETE); paginated by `limit`/`offset`. Each entry carries the acting user, the request id, and the changed fields.



### `api/auth.py`

[Zdrojový soubor](../../backend/src/reservations/api/auth.py)


HTTP API for accounts and authentication: `/auth/...`.

Registration and login issue a stateless JWT bearer token (ADR-003; passwords hashed with bcrypt). Both are rate-limited in-process (`rate_limit.py`) against automated abuse. The `/auth/me` endpoints let the signed-in user read and edit their own profile, upload an avatar and issue the token for their personal calendar feed.


- **[`def _client_ip(request: Request) -> str`](../../backend/src/reservations/api/auth.py#L41)**


  The caller's IP address as seen by the server (`"unknown"` if unavailable); used as the per-IP rate-limit key for registration.


- **[`def register(payload: RegisterRequest, request: Request, db: Session) -> TokenResponse`](../../backend/src/reservations/api/auth.py#L49)**


  Create a player account and sign it in immediately (201 with a token and the user).

  Public. Rate-limited per client IP (429 after `_REGISTER_MAX_ATTEMPTS` attempts per hour); 409 if the email is already registered; 422 for an invalid payload. New accounts always get the default `PLAYER` role.


- **[`def login(payload: LoginRequest, request: Request, db: Session) -> TokenResponse`](../../backend/src/reservations/api/auth.py#L83)**


  Exchange email and password for a JWT bearer token and the user.

  Public. 401 for an unknown email or a wrong password (deliberately the same message for both). Rate-limited per email address — 429 after `_LOGIN_MAX_ATTEMPTS` attempts in `_LOGIN_WINDOW_SECONDS` — and the counter is reset by a successful login.


- **[`def me(current_user: User) -> UserOut`](../../backend/src/reservations/api/auth.py#L112)**


  The signed-in user's profile (401 without a valid token).


- **[`def update_me(payload: UserUpdate, db: Session, current_user: User) -> UserOut`](../../backend/src/reservations/api/auth.py#L118)**


  Change the signed-in user's display name; returns the updated profile.


- **[`def upload_avatar(file: UploadFile=File(...), db: Session, current_user: User) -> UserOut`](../../backend/src/reservations/api/auth.py#L131)**


  Upload a new profile picture for the signed-in user. The image is validated and re-compressed by `images.compress_and_store_avatar` (400 for a non-image, an unsupported type, or a file over the size limit); the returned profile carries the new `avatar_url`.


- **[`def issue_calendar_token(db: Session, current_user: User) -> CalendarTokenOut`](../../backend/src/reservations/api/auth.py#L149)**


  (Re)issues the opaque token used to authenticate the personal .ics calendar feed URL — regenerating invalidates any link handed out before.



### `api/challenges.py`

[Zdrojový soubor](../../backend/src/reservations/api/challenges.py)


Seasonal challenges API — managers publish time-boxed goals, players read their progress. The metric computation and award logic live in `reservations.challenges`; this router only lists, creates and reports.


- **[`def list_challenges(db: Session, _current_user: User) -> list[ChallengeOut]`](../../backend/src/reservations/api/challenges.py#L24)**


  List every challenge (newest start first) with how many players completed it.

  Any signed-in user. Not filtered by date window — past and upcoming challenges are included; `completed_count` is the number of `ChallengeCompletion` rows for that challenge.


- **[`def create_challenge(payload: ChallengeCreate, db: Session, current_user: User) -> Challenge`](../../backend/src/reservations/api/challenges.py#L52)**


  Create a new challenge (venue manager or admin only).

  The caller is recorded as `created_by`. Field validation is the `ChallengeCreate` schema's; a non-manager gets 403 from `get_current_manager`. Commits and returns the new challenge.


- **[`def my_challenge_progress(db: Session, current_user: User) -> list[ChallengeProgressOut]`](../../backend/src/reservations/api/challenges.py#L79)**


  Return the caller's progress on every challenge, awarding any newly met.

  Side effect on a read: for each challenge the current progress is computed fresh and `challenges.evaluate_and_award` inserts a `ChallengeCompletion` (plus a CHALLENGE_COMPLETED notification and activity event) the first time progress reaches the target. These are committed before the response is built, so `completed`/`completed_at` reflect awards made by this very call.



### `api/chat.py`

[Zdrojový soubor](../../backend/src/reservations/api/chat.py)


Chat API — direct messages, per-reservation chats and team chats share one `Conversation`/`Message` model (team chats are opened via `api/teams.py`). Messages are created only through REST; the `/ws/chat` WebSocket just pushes new messages, deletions and reactions to connected participants via the in-process `chat_hub` (ADR-004).


- **[`def _last_messages(db: Session, conversation_ids: list[uuid.UUID]) -> dict[uuid.UUID, Message]`](../../backend/src/reservations/api/chat.py#L53)**


  Return the newest message of each given conversation, keyed by conversation id (conversations with no messages are absent). One query for all conversations; the first row per conversation wins.


- **[`def _participants(db: Session, conversation_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[User]]`](../../backend/src/reservations/api/chat.py#L72)**


  Return the participating users of each given conversation, keyed by conversation id, in one query.


- **[`def _attach_reactions(db: Session, messages: list[Message], viewer_id: uuid.UUID) -> list[Message]`](../../backend/src/reservations/api/chat.py#L90)**


  Bulk-query-then-transient-attribute pattern (same as reviews.py's _attach_images) — one query for the whole message list, not one per message. Groups raw MessageReaction rows into per-emoji summaries.


- **[`def list_my_conversations(db: Session, current_user: User) -> list[ConversationOut]`](../../backend/src/reservations/api/chat.py#L123)**


  List every conversation the caller participates in, with last message, participants and the caller's unread count.

  Sorted by most recent activity: the last message's time, or the conversation's creation time when it has no messages yet.


- **[`def open_dm(user_id: uuid.UUID, db: Session, current_user: User) -> ConversationOut`](../../backend/src/reservations/api/chat.py#L174)**


  Open (get or create) the direct-message conversation with another player.

  The DM is unique per pair of users, so repeated calls return the same conversation. Raises 400 for yourself, 404 if the player doesn't exist.


- **[`def open_reservation_chat(reservation_id: uuid.UUID, db: Session, current_user: User) -> ConversationOut`](../../backend/src/reservations/api/chat.py#L200)**


  Open (get or create) the group chat attached to a reservation.

  Only the booker or an invited guest may open it (403 otherwise, 404 if the reservation doesn't exist). Each call re-syncs participants with the reservation's current booker and guests (new guests are added; removed ones are not pruned).


- **[`def list_messages(conversation_id: uuid.UUID, limit: int=50, db: Session, current_user: User) -> list[Message]`](../../backend/src/reservations/api/chat.py#L241)**


  Return up to `limit` (max 200) most recent messages, oldest first, with reaction summaries.

  Participants only (403 otherwise). Side effect: marks the conversation read for the caller by setting `last_read_at` to the database's `now()` and committing.


- **[`async def send_message(conversation_id: uuid.UUID, payload: MessageCreate, db: Session, current_user: User) -> Message`](../../backend/src/reservations/api/chat.py#L297)**


  Post a text message to a conversation and push it to other participants.

  Participants only (403 otherwise); body validation is `MessageCreate`'s. The message is committed first, then broadcast as a `"message"` event over `/ws/chat` to the other participants connected to this process.


- **[`async def send_message_image(conversation_id: uuid.UUID, file: UploadFile=File(...), body: str=Form(default=''), db: Session, current_use…`](../../backend/src/reservations/api/chat.py#L330)**


  Post an image message (multipart: `file`, optional `body` caption).

  Participants only (403). The image is validated, compressed and stored by `images.compress_and_store_chat_attachment` (400 for an unsupported, oversized or invalid image); the caption is stripped and truncated to 1000 characters. Committed, then broadcast like `send_message`.


- **[`async def _broadcast_new_message(db: Session, conversation_id: uuid.UUID, sender_id: uuid.UUID, message: Message) -> None`](../../backend/src/reservations/api/chat.py#L366)**


  Push a just-committed message as a `"message"` WebSocket event to every participant except its sender (only those currently connected receive it).


- **[`async def delete_message(conversation_id: uuid.UUID, message_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/chat.py#L389)**


  Soft-delete one of the caller's own messages.

  The row stays as a tombstone: body and image are cleared and `deleted_at` is set. Other participants get a `"message_deleted"` WebSocket event. Raises 404 if the message isn't in this conversation, 403 if the caller isn't its sender.


- **[`async def react_to_message(conversation_id: uuid.UUID, message_id: uuid.UUID, payload: ReactionToggle, db: Session, current_user: User) -…`](../../backend/src/reservations/api/chat.py#L436)**


  Toggle the caller's emoji reaction on a message.

  Adds the reaction if absent, removes it if present, then broadcasts a `"reaction"` event (with `action` `added`/`removed`) to the other participants and returns the message with updated reaction summaries.

  **Raises:** 403: caller is not a participant.; 404: message not in this conversation.; 409: message was deleted, or a concurrent duplicate toggle hit the; unique constraint ("Try again").; 400: emoji is not in `ALLOWED_REACTION_EMOJI`.


- **[`def _websocket_user(user_id: uuid.UUID) -> User | None`](../../backend/src/reservations/api/chat.py#L510)**


  Load the socket's user in a session that is closed again at once, so the open socket holds no database connection (see `chat_websocket`).


- **[`async def chat_websocket(websocket: WebSocket) -> None`](../../backend/src/reservations/api/chat.py#L518)**


  Real-time push channel for chat (receive-only for the client).

  The client must send `{"type": "auth", "token": "<JWT>"}` as its first frame within 5 seconds (not a query-string token, ADR-004); a missing, invalid or late token, or an unknown user, closes the socket with 1008 (policy violation). After that the socket is registered in `chat_hub` until the client disconnects; incoming frames are ignored.

  The user lookup runs in its own short-lived session that is closed before the socket starts waiting: a socket stays open for as long as the tab does, and a `get_db` dependency would hold its pooled connection (`idle in transaction`) all that time — fifteen open tabs exhausted the pool and stalled every other request (multi-agent browser simulation, 2026-12-07).



### `api/courts.py`

[Zdrojový soubor](../../backend/src/reservations/api/courts.py)


HTTP API for courts: `/courts/...`.

Public browsing (list, trending, detail, day availability, OP-02 availability check, price quote and rate rules) and the venue-manager operations on courts of their own venues (create, edit, images, rate rules; ADR-008, ADR-009). Permanent deletion is admin-only. Ratings and gallery images are attached to the returned courts as transient attributes with one bulk query per list, never one per court.


- **[`def _get_court(db: Session, court_id: uuid.UUID) -> Court`](../../backend/src/reservations/api/courts.py#L82)**


  Load a court by id regardless of its `active` flag (manager endpoints work on inactive courts too); raises 404 if it doesn't exist.


- **[`def _attach_ratings(db: Session, courts: list[Court]) -> list[Court]`](../../backend/src/reservations/api/courts.py#L92)**


  Sets .average_rating/.review_count as transient attributes so CourtOut (from_attributes) can read them — one aggregate query for the whole list.


- **[`def _attach_images(db: Session, courts: list[Court]) -> list[Court]`](../../backend/src/reservations/api/courts.py#L111)**


  Same pattern as `_attach_ratings`: one bulk query for the whole list, transient `.images` attribute read by `CourtOut` (from_attributes).


- **[`def list_courts(sport: SportType | None=None, include_inactive: bool=False, q: str | None=Query(default=None, description='Search court n…`](../../backend/src/reservations/api/courts.py#L131)**


  Search courts, ordered by name and paginated; public.

  Filters: `sport`, free-text `q` (case-insensitive match in name or description), `amenity`. Inactive courts are hidden unless `include_inactive=true`, which requires a venue manager or admin (403 otherwise, including anonymous callers). Each court carries its average rating, review count and gallery images.


- **[`def list_trending_courts(days: int=Query(default=7, ge=1, le=30), limit: int=Query(default=5, ge=1, le=20), db: Session) -> list[Court]`](../../backend/src/reservations/api/courts.py#L177)**


  Most-booked active courts over the last `days` days (by reservations *created* in that window that actually became bookings — confirmed, checked in, completed or no-show), most bookings first; public. Gallery images are not attached.


- **[`def list_recommended_courts(limit: int=Query(default=5, ge=1, le=20), db: Session, current_user: User) -> list[Court]`](../../backend/src/reservations/api/courts.py#L204)**


  Courts of the sport the player books most, that they haven't tried yet — a simple, explainable heuristic rather than anything ML-based. Falls back gracefully (any unplayed court, then just top-rated overall) instead of ever coming back empty once someone's a regular.


- **[`def get_court(court_id: uuid.UUID, db: Session) -> Court`](../../backend/src/reservations/api/courts.py#L256)**


  Detail of one active court with its rating summary and gallery images; public. 404 if missing or inactive.


- **[`def get_court_availability(court_id: uuid.UUID, date: date_type=Query(..., description="Day to check, in the venue's local calendar (YYYY…`](../../backend/src/reservations/api/courts.py#L270)**


  Busy timeline of one court for a venue-local calendar day; public.

  Returns the venue's opening and closing instants for that weekday and every interval inside them that blocks a new booking: reservations in a blocking state (BR-02, `ACTIVE_RESERVATION_STATUSES`) and facility blocks (BR-08), sorted by start. A day without opening hours comes back with `closed=true` and no busy slots. 404 if the court doesn't exist or is inactive, like the court detail and the availability check.


- **[`def check_court_availability(court_id: uuid.UUID, interval: Annotated[AvailabilityCheckQuery, Query()], db: Session) -> AvailabilityVerdict`](../../backend/src/reservations/api/courts.py#L355)**


  OP-02 — is this court free for exactly this interval? Public and read-only; a snapshot, so only Create actually guarantees the slot.

  No authentication. 404 if the court doesn't exist or is inactive; 422 for an invalid slot shape (BR-01, BR-04 — `AvailabilityCheckQuery`) or an interval outside the venue's opening hours. Otherwise returns `available` with `reason` RESERVATION_OVERLAP or FACILITY_BLOCK when taken (REQ-03).


- **[`def _only_venue_of(db: Session, manager: User) -> uuid.UUID`](../../backend/src/reservations/api/courts.py#L385)**


  The venue a court goes to when the request doesn't name one: the manager's single venue, or for an admin the only venue there is.


- **[`def create_court(payload: CourtCreate, db: Session, manager: User) -> Court`](../../backend/src/reservations/api/courts.py#L399)**


  Create a court in a venue the caller manages (ADR-008).

  Venue manager or admin. `venue_id` may be omitted only when the caller manages exactly one venue (an admin: when exactly one venue exists), otherwise 422. 404 if the venue doesn't exist, 403 if the caller doesn't manage it, 409 if a court with the same name already exists. Commits.


- **[`def update_court(court_id: uuid.UUID, payload: CourtUpdate, db: Session, manager: User) -> Court`](../../backend/src/reservations/api/courts.py#L430)**


  Partially update a court (only the fields sent are changed), including `active` to retire or restore it. Manager of the court's venue or admin; 403 otherwise, 404 if the court doesn't exist.


- **[`def upload_court_image(court_id: uuid.UUID, file: UploadFile=File(...), db: Session, manager: User) -> Court`](../../backend/src/reservations/api/courts.py#L450)**


  Replace the court's main (cover) image. The upload is validated and re-compressed by `images.compress_and_store_court_image` (400 if it isn't an acceptable image). Manager of the court's venue or admin; 403 otherwise, 404 if the court doesn't exist.


- **[`def add_court_gallery_image(court_id: uuid.UUID, file: UploadFile=File(...), db: Session, manager: User) -> Court`](../../backend/src/reservations/api/courts.py#L473)**


  Append a photo to the court's gallery (201), returning the court with its updated gallery. Manager of the court's venue or admin (403 otherwise), 404 if the court doesn't exist; 400 once the gallery already has `MAX_GALLERY_IMAGES` photos or if the upload isn't an acceptable image.


- **[`def delete_court_gallery_image(court_id: uuid.UUID, image_id: uuid.UUID, db: Session, manager: User) -> Court`](../../backend/src/reservations/api/courts.py#L507)**


  Remove one gallery photo and return the court with its remaining gallery. Manager of the court's venue or admin (403 otherwise); 404 if the court or the image (on this court) isn't found. The stored file is not deleted.


- **[`def delete_court(court_id: uuid.UUID, db: Session, _admin: User) -> None`](../../backend/src/reservations/api/courts.py#L530)**


  Permanently remove a court — distinct from deactivating one (`active=False`), which is what retires a court that has actually been used. Only ever allowed for a court with no reservation history, so this can't destroy real booking history; the deactivate flag is the tool for that case.

  Locks the court row for the duration of the check + delete: Postgres takes an implicit FOR KEY SHARE lock on the referenced court when a new Reservation is inserted, so this FOR UPDATE blocks a concurrent booking from slipping in between the "no reservations" check and the delete — without it, that race could leave the has_reservations check stale and turn the delete into an unhandled FK-violation 500 instead of a clean 409.


- **[`def _price_rules_out(db: Session, court_id: uuid.UUID) -> list[PriceRuleIn]`](../../backend/src/reservations/api/courts.py#L587)**


  The court's rate rules as API objects (`HH:MM` labels, float price), ordered by weekday then start time.


- **[`def get_price_rules(court_id: uuid.UUID, db: Session) -> list[PriceRuleIn]`](../../backend/src/reservations/api/courts.py#L606)**


  The court's time-of-week rates (ADR-009); outside them its `price_per_hour` applies.


- **[`def replace_price_rules(court_id: uuid.UUID, payload: PriceRulesUpdate, db: Session, manager: User) -> list[PriceRuleIn]`](../../backend/src/reservations/api/courts.py#L616)**


  Replaces every rule of the court. Prices already quoted to existing reservations don't change (`Reservation.price_total`).


- **[`def quote_court_price(court_id: uuid.UUID, interval: Annotated[AvailabilityCheckQuery, Query()], db: Session) -> PriceQuote`](../../backend/src/reservations/api/courts.py#L669)**


  What a booking of exactly this slot would cost right now.



### `api/facility_blocks.py`

[Zdrojový soubor](../../backend/src/reservations/api/facility_blocks.py)


Facility blocks: a venue manager closing a court for an interval (BR-08).

A block makes the court unavailable to new bookings and availability checks, and creating one cancels every overlapping reservation in a blocking state. Blocks can repeat weekly as a series sharing a `series_id`.


- **[`def list_facility_blocks(court_id: uuid.UUID | None=Query(default=None), db: Session) -> list[FacilityBlock]`](../../backend/src/reservations/api/facility_blocks.py#L35)**


  List facility blocks in start-time order, optionally for one court.

  Public (no authentication), like availability; includes past blocks and blocks on inactive courts.


- **[`def _create_one_block(db: Session, court: Court, start_time: datetime, end_time: datetime, reason: str, manager: User, series_id: uuid.UU…`](../../backend/src/reservations/api/facility_blocks.py#L50)**


  Add one facility block and cancel the reservations it overlaps.

  Every reservation on the court in a blocking state (BR-02) that overlaps `[start_time, end_time)` (BR-01) is locked with `SELECT ... FOR UPDATE`, moved to CANCELLED through the lifecycle with the block's reason as the note, and its owner gets a FACILITY_UNAVAILABLE notification. Unlike a player's cancel, nobody on the waitlist is offered the slot — the court genuinely isn't available. Does not commit; the caller does.


- **[`def create_facility_block(payload: FacilityBlockCreate, db: Session, manager: User) -> FacilityBlock`](../../backend/src/reservations/api/facility_blocks.py#L108)**


  Close a court for an interval, optionally every week (BR-08).

  Only a manager of the court's venue or an admin (403 otherwise; 404 for an unknown court). With `weeks` set, that many weekly occurrences are created under one shared `series_id`, each at the same venue-local wall-clock time as the first (so a series keeps its local time across a DST change). Every occurrence cancels the reservations it overlaps and notifies their owners. All occurrences commit together; the response is only the first one.


- **[`def delete_facility_block_series(series_id: uuid.UUID, db: Session, manager: User) -> None`](../../backend/src/reservations/api/facility_blocks.py#L154)**


  Delete every occurrence of a recurring facility block.

  Only a manager of the venue of every court in the series, or an admin (403 otherwise); 404 if no block has that `series_id`. Reservations already cancelled by the blocks stay cancelled.


- **[`def delete_facility_block(block_id: uuid.UUID, db: Session, manager: User) -> None`](../../backend/src/reservations/api/facility_blocks.py#L181)**


  Delete one facility block, reopening the court for that interval.

  Only a manager of the court's venue or an admin (403 otherwise; 404 if unknown). Reservations the block already cancelled stay cancelled.



### `api/favorites.py`

[Zdrojový soubor](../../backend/src/reservations/api/favorites.py)


Favorite courts — a per-user bookmark list over `Court`, mounted under `/favorites`. Adding and removing are idempotent so the frontend's heart toggle can fire without first checking the current state.


- **[`def list_my_favorites(db: Session, current_user: User) -> list[Court]`](../../backend/src/reservations/api/favorites.py#L19)**


  List the caller's favorite courts, most recently favorited first.

  Any signed-in user; returns plain `CourtOut` rows (no favorite metadata).


- **[`def add_favorite(court_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/favorites.py#L35)**


  Mark a court as one of the caller's favorites.

  Idempotent: favoriting an already-favorited court is a silent no-op (204 either way). Raises 404 if the court does not exist or is inactive (same as every other court lookup).


- **[`def remove_favorite(court_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/favorites.py#L60)**


  Remove a court from the caller's favorites.

  Idempotent: removing a court that isn't a favorite (or doesn't exist) still returns 204.



### `api/notifications.py`

[Zdrojový soubor](../../backend/src/reservations/api/notifications.py)


HTTP API for in-app notifications: `/notifications/...`.

Notifications are created by `notifications.notify` inside the business transactions (ADR-005); this router lets a user read them, mark them read, and mute notification types. Every endpoint acts only on the caller's own notifications.


- **[`def get_notification_preferences(current_user: User) -> NotificationPreferencesOut`](../../backend/src/reservations/api/notifications.py#L28)**


  The notification types the caller has muted (muted types are neither stored nor pushed).


- **[`def update_notification_preferences(payload: NotificationPreferencesUpdate, db: Session, current_user: User) -> NotificationPreferencesOut`](../../backend/src/reservations/api/notifications.py#L36)**


  Replace the caller's set of muted notification types (duplicates removed, stored sorted); returns the stored set.


- **[`def list_notifications(db: Session, current_user: User) -> list[Notification]`](../../backend/src/reservations/api/notifications.py#L51)**


  The caller's 100 most recent notifications, newest first, read and unread.


- **[`def unread_count(db: Session, current_user: User) -> dict[str, int]`](../../backend/src/reservations/api/notifications.py#L65)**


  How many of the caller's notifications are unread, as `{"count": n}` — polled by the frontend's notification badge.


- **[`def mark_read(notification_id: uuid.UUID, db: Session, current_user: User) -> Notification`](../../backend/src/reservations/api/notifications.py#L79)**


  Mark one of the caller's notifications as read and return it. Idempotent: an already-read notification keeps its original `read_at`. 404 if it doesn't exist or belongs to someone else.


- **[`def mark_all_read(db: Session, current_user: User) -> dict[str, int]`](../../backend/src/reservations/api/notifications.py#L99)**


  Mark every unread notification of the caller as read; returns `{"updated": n}` with how many changed.



### `api/payments.py`

[Zdrojový soubor](../../backend/src/reservations/api/payments.py)


Paying for a reservation (ADR-010). The logic and the gateway live in payments.py; this router only checks who may do what.


- **[`def pay_for_reservation(reservation_id: uuid.UUID, payload: PaymentCreate, db: Session, current_user: User) -> Payment`](../../backend/src/reservations/api/payments.py#L28)**


  Charge the reservation's quoted price (`price_total`) to its booker. A declined charge answers 402 and leaves a FAILED payment behind.

  Only the booker may pay online (403 otherwise; 404 if the reservation doesn't exist; 409 if its state can't be paid). `decline=true` makes the mock gateway refuse the charge, to try the failure path. `payments.pay_online` commits before and after the gateway call (ADR-010); if the reservation was released while the charge ran, the payment comes back as `REFUND_PENDING` instead of `PAID`.


- **[`def record_cash_payment(reservation_id: uuid.UUID, db: Session, manager: User) -> Payment`](../../backend/src/reservations/api/payments.py#L59)**


  A manager of the court's venue took the price at the desk.

  Venue manager or admin (403 for a player or a manager of another venue); 404 if the reservation doesn't exist, 409 if its state can't be paid at the desk. Locks the reservation row, records a `PAID` cash payment for the reservation's `price_total`, notifies the booker and commits.


- **[`def list_reservation_payments(reservation_id: uuid.UUID, db: Session, current_user: User) -> list[Payment]`](../../backend/src/reservations/api/payments.py#L82)**


  Every payment of one reservation, newest first — for its booker or a manager of the court's venue (403 otherwise, 404 if it doesn't exist).


- **[`def list_payments(status_filter: PaymentStatus | None=Query(default=None, alias='status'), limit: int=Query(default=50, ge=1, le=200), of…`](../../backend/src/reservations/api/payments.py#L105)**


  Newest first, for the venues the caller manages (every venue for an admin) — where a manager finds cash to hand back and failed refunds.


- **[`def _managed_payment(db: Session, manager: User, payment_id: uuid.UUID) -> Payment`](../../backend/src/reservations/api/payments.py#L133)**


  Load and row-lock (`SELECT ... FOR UPDATE`) a payment the caller may act on as a manager of its reservation's venue; 404 if it doesn't exist, 403 if the caller doesn't manage that venue.


- **[`def hand_back_cash(payment_id: uuid.UUID, db: Session, manager: User) -> Payment`](../../backend/src/reservations/api/payments.py#L145)**


  A released reservation's cash was handed back at the desk: marks a `REFUND_PENDING` cash payment as refunded. Manager of the court's venue or admin (403 otherwise); 404 if the payment doesn't exist, 409 if it isn't a cash payment awaiting its refund.


- **[`def retry_failed_refund(payment_id: uuid.UUID, db: Session, manager: User) -> Payment`](../../backend/src/reservations/api/payments.py#L161)**


  Give a refund the gateway kept refusing another round of attempts: a `REFUND_FAILED` payment goes back to `REFUND_PENDING` with its attempt counter reset, for the background worker to retry (ADR-010). Manager of the court's venue or admin (403 otherwise); 404 if the payment doesn't exist, 409 unless it is `REFUND_FAILED`.



### `api/push.py`

[Zdrojový soubor](../../backend/src/reservations/api/push.py)


HTTP API for browser Web Push subscriptions: `/push/...`.

The frontend's service worker subscribes with the server's VAPID public key and registers the subscription here; pushes themselves are queued by `notifications.notify` and sent by `push_delivery.py` (ADR-005).


- **[`def get_public_key() -> VapidPublicKeyOut`](../../backend/src/reservations/api/push.py#L21)**


  The server's VAPID public key, which the browser needs to create a push subscription; public.


- **[`def subscribe(payload: PushSubscriptionCreate, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/push.py#L27)**


  Register the caller's browser push subscription (204).

  Upserts on the subscription endpoint: a browser that re-subscribes reuses its endpoint, so the existing row is updated (and re-assigned to the caller, e.g. after a different user signed in on that browser) instead of duplicated.


- **[`def unsubscribe(endpoint: str=Query(...), db: Session, current_user: User) -> None`](../../backend/src/reservations/api/push.py#L61)**


  Remove the caller's push subscription for the given `endpoint` (204). Idempotent: succeeds even if the subscription no longer exists or belongs to another user, in which case nothing is deleted.



### `api/ratings.py`

[Zdrojový soubor](../../backend/src/reservations/api/ratings.py)


Match results and skill ratings API — reporting the outcome of a completed 1-on-1 booking, which feeds the per-sport Elo rating in `reservations.ratings`, plus the caller's ratings and a per-sport leaderboard.


- **[`def report_match_result(reservation_id: uuid.UUID, payload: MatchResultCreate, db: Session, current_user: User) -> MatchResult`](../../backend/src/reservations/api/ratings.py#L43)**


  Report the winner (or a draw) of a completed 1-on-1 reservation.

  Either participant — the booker or the single guest — may report, once per reservation; `winner_user_id = null` means a draw. Updates both players' Elo ratings for the court's sport, stores the `MatchResult`, notifies the other participant (MATCH_RESULT_REPORTED) and emits a MATCH_RESULT activity event for each player, all in one commit.

  **Raises:** 404: the reservation does not exist.; 409: the reservation is not COMPLETED, does not have exactly two; participants, or already has a reported result (including one; a concurrent request committed first — the unique constraint; on `reservation_id` turns that race into a 409 too).; 403: the caller is neither the booker nor a guest.; 400: `winner_user_id` is not one of the two participants.


- **[`def my_ratings(db: Session, current_user: User) -> list[SkillRating]`](../../backend/src/reservations/api/ratings.py#L167)**


  List the caller's skill ratings — one row per sport they have a rated match in (no row exists for a sport never played).


- **[`def rating_leaderboard(sport: SportType, limit: int=Query(default=20, ge=1, le=100), db: Session, _current_user: User) -> list[RatingLead…`](../../backend/src/reservations/api/ratings.py#L178)**


  Top-rated players for one sport, highest rating first.

  Any signed-in user. `rank` is 1-based position in this result (ties get distinct ranks in database order); `limit` defaults to 20 and must be 1–100 (422 otherwise).



### `api/reservations.py`

[Zdrojový soubor](../../backend/src/reservations/api/reservations.py)


HTTP API for reservations: `/reservations/...`.

Covers the reservation lifecycle operations of the specification (OP-01 Create, OP-03 Confirm, OP-04 Cancel, OP-05 Approve, OP-06 Reject) plus the product features built around a booking: recurring series, check-in, rescheduling, guests, "open game" join requests, calendar (.ics) export and the cost-split calculator. Business rules are enforced here through `booking_validation`, `lifecycle` and the database itself (the `no_overlapping_active_reservations` exclusion constraint, ADR-001); every state change goes through `lifecycle.transition` under a row lock (REQ-07).


- **[`def _attach_payment_status(db: Session, reservations: list[Reservation]) -> list[Reservation]`](../../backend/src/reservations/api/reservations.py#L86)**


  Same transient-attribute pattern as `_attach_guests`: one query for the whole list (ADR-010).


- **[`def _attach_guests(db: Session, reservations: list[Reservation]) -> list[Reservation]`](../../backend/src/reservations/api/reservations.py#L99)**


  Bulk-query-then-transient-attribute pattern (same as reviews.py's `_attach_images`) — one query for the whole admin list, not one per reservation.


- **[`def _guest_count(db: Session, reservation_id: uuid.UUID) -> int`](../../backend/src/reservations/api/reservations.py#L119)**


  Number of guests currently on a reservation (one COUNT query); used for the `MAX_GUESTS_PER_RESERVATION` cap.


- **[`def _get_court_or_404(db: Session, court_id: uuid.UUID) -> Court`](../../backend/src/reservations/api/reservations.py#L131)**


  Load a court that can be booked.

  **Raises:** HTTPException: 404 if the court doesn't exist or is inactive — an; inactive court is treated as absent for booking purposes.


- **[`def create_reservation(payload: ReservationCreate, db: Session, current_user: User) -> Reservation`](../../backend/src/reservations/api/reservations.py#L145)**


  OP-01 Create — hold a court slot for the caller as a `PENDING` reservation.

  Any authenticated user. The slot shape (60/90/120 min, start on :00/:30, BR-04) is validated by the request schema (422); the handler then checks the booking window (BR-05, 409), the venue's opening hours (BR-04, 422), facility blocks (BR-08, 409), the active-reservation limit and the no-show pause (BR-07, 409). The hold expires `HOLD_MINUTES` after creation (BR-06) unless confirmed via `POST /reservations/{id}/confirm`; the price is quoted and frozen now (ADR-009).

  Overlap with another blocking reservation (BR-02) is rejected by the PostgreSQL exclusion constraint at flush time and returned as 409 with a hint to join the waitlist (REQ-02). On success writes a `CREATED` audit event and a "Slot held" notification, then commits. Returns 404 if the court doesn't exist or is inactive.


- **[`def list_my_reservations(limit: int=Query(default=200, ge=1, le=500), offset: int=Query(default=0, ge=0), db: Session, current_user: User…`](../../backend/src/reservations/api/reservations.py#L214)**


  List the caller's own reservations, newest start first, paginated with `limit`/`offset`; each item carries the status of its latest payment.


- **[`def list_all_reservations(status_filter: ReservationStatus | None=Query(default=None, alias='status'), limit: int=Query(default=100, ge=1…`](../../backend/src/reservations/api/reservations.py#L234)**


  Manager view: reservations on the courts the caller manages (every court for an admin, ADR-008), newest start first, optionally filtered by `status`, paginated. Each item also carries its guests and latest payment status. 403 for a plain player.


- **[`def list_shared_reservations(db: Session, current_user: User) -> list[Reservation]`](../../backend/src/reservations/api/reservations.py#L258)**


  Reservations on which the caller is a guest (invited or accepted via a join request), newest start first.


- **[`def list_open_games(db: Session, current_user: User) -> list[OpenGameOut]`](../../backend/src/reservations/api/reservations.py#L272)**


  "Find a partner" browse — upcoming confirmed reservations the booker has opened up for other players to request a guest spot on.


- **[`def list_frequent_teammates(limit: int=Query(default=5, ge=1, le=20), db: Session, current_user: User) -> list[TeammateOut]`](../../backend/src/reservations/api/reservations.py#L303)**


  People who've shown up on the same reservation as you — either you invited them, or they invited you — ranked by how often, to power a quick-invite list.


- **[`def list_my_join_requests(db: Session, current_user: User) -> list[JoinRequest]`](../../backend/src/reservations/api/reservations.py#L340)**


  The caller's own join requests to other players' open games, with their status, newest first.


- **[`def personal_calendar_feed(token: str, db: Session) -> Response`](../../backend/src/reservations/api/reservations.py#L353)**


  A stable, subscribable .ics feed URL — calendar apps can't send a Bearer header, so a long opaque token in the query string stands in for one (see POST /auth/me/calendar-token).


- **[`def create_reservation_series(payload: ReservationSeriesCreate, db: Session, current_user: User) -> ReservationSeriesOut`](../../backend/src/reservations/api/reservations.py#L382)**


  Book the same weekly slot for `weeks` consecutive weeks as `PENDING` holds.

  Any authenticated user. The first occurrence is checked against the booking window (BR-05, 409) and opening hours (BR-04, 422) up front; the no-show pause and active limit (BR-07) reject the request outright (409) only if the caller is already blocked or at the cap.

  Every occurrence is at the same venue-local wall-clock time as the first (weeks are added in Europe/Prague, so a series keeps its local time across a DST change). Each week is then created in its own savepoint, so a week that falls outside opening hours, conflicts (facility block, overlap via the exclusion constraint) or would push the caller past the BR-07 active limit is skipped and reported in `failed_weeks` instead of failing the whole series. If no week could be booked the request fails with 409 and nothing is stored. Otherwise writes a `CREATED` event per occurrence, one summary notification, and commits. Every occurrence is a normal PENDING hold that must be confirmed individually. 404 if the court doesn't exist or is inactive.


- **[`def _get_owned_reservation(db: Session, current_user: User, reservation_id: uuid.UUID, *, lock: bool=False) -> Reservation`](../../backend/src/reservations/api/reservations.py#L515)**


  Load a reservation the caller may act on: its owner, or a manager of the court's venue (an admin manages every venue).

  **Args:** lock: take a row lock (`SELECT ... FOR UPDATE`) — required before any; state change so concurrent transitions on the same reservation are; serialised (REQ-07, `lifecycle.transition`'s contract); without; it a late Confirm could overwrite a just-committed Cancel.

  **Raises:** HTTPException: 404 if the reservation doesn't exist, 403 if the caller; is neither its owner nor a manager of its venue.


- **[`def get_reservation_history(reservation_id: uuid.UUID, db: Session, current_user: User) -> list[ReservationEvent]`](../../backend/src/reservations/api/reservations.py#L546)**


  Audit trail of one reservation: every recorded event (created, state transitions, time changes) in chronological order. Owner or a manager of the court's venue; 403 otherwise, 404 if the reservation doesn't exist.


- **[`def confirm_reservation(reservation_id: uuid.UUID, db: Session, current_user: User) -> Reservation`](../../backend/src/reservations/api/reservations.py#L565)**


  OP-03 Confirm — the player's confirmation of a `PENDING` hold.

  Owner or a manager of the court's venue (403 otherwise, 404 if missing). On a normal court the reservation becomes `CONFIRMED` and the owner is notified. On an approval-required court (BR-11) Confirm is a submission: the reservation becomes `PENDING_APPROVAL` with an approval deadline (BR-12); the owner gets an "Approval requested" notification and the managers of the court's venue and every admin an "Approval needed" one (`approval_service.submit_for_approval`).

  The row is locked first (REQ-07). The lifecycle guards return 409 when the hold has expired (BR-06), the court is inactive, or the reservation isn't `PENDING` (REQ-04). Commits on success.


- **[`def approve_reservation(reservation_id: uuid.UUID, db: Session, manager: User) -> Reservation`](../../backend/src/reservations/api/reservations.py#L618)**


  OP-05 Approve — a venue manager accepts a `PENDING_APPROVAL` request.

  Venue manager or admin only (403 for a player, and 403 for a manager of a different venue — BR-10); 404 if the reservation doesn't exist. The lifecycle returns 409 unless the reservation is `PENDING_APPROVAL`, its approval deadline hasn't passed (BR-12) and the court is active (REQ-08). The row is locked first (REQ-07). On success the reservation becomes `CONFIRMED` — the only way to get there on an approval-required court (BR-11) — the audit event is written and the player is notified.


- **[`def reject_reservation(reservation_id: uuid.UUID, db: Session, manager: User) -> Reservation`](../../backend/src/reservations/api/reservations.py#L658)**


  OP-06 Reject — a venue manager declines a `PENDING_APPROVAL` request; the slot is released.

  Venue manager or admin only (403 for a player, and 403 for a manager of a different venue — BR-10); 404 if the reservation doesn't exist. The lifecycle returns 409 unless the reservation is `PENDING_APPROVAL` and its approval deadline hasn't passed (REQ-09). The row is locked first (REQ-07). On success the reservation becomes `REJECTED`, any payment is queued for refund (ADR-010), the player is notified and the freed slot is offered to the first waitlisted player.


- **[`def check_in_reservation(reservation_id: uuid.UUID, db: Session, current_user: User) -> Reservation`](../../backend/src/reservations/api/reservations.py#L704)**


  Mark a `CONFIRMED` reservation as `CHECKED_IN` (the player has arrived).

  Owner or a manager of the court's venue (403 otherwise, 404 if missing). 409 from the lifecycle if the reservation isn't `CONFIRMED`. Locks the row first so a concurrent Cancel can't interleave (REQ-07); writes the audit event and commits.


- **[`def cancel_reservation(reservation_id: uuid.UUID, db: Session, current_user: User) -> Reservation`](../../backend/src/reservations/api/reservations.py#L724)**


  OP-04 Cancel — withdraw a `PENDING` hold, a `PENDING_APPROVAL` request or a `CONFIRMED` booking.

  Owner or a manager of the court's venue (403 otherwise, 404 if missing). BR-03 applies: only those three states and strictly before the start (409 otherwise); a player — but not a manager of the venue or an admin — can cancel a `CONFIRMED` booking only before `start − CANCEL_CUTOFF` (409 after). The row is locked first (REQ-07). The transition writes an audit event and queues a refund of any payment (ADR-010); the owner is notified and the freed slot is offered to the first waitlisted player. Commits on success.


- **[`def reschedule_reservation(reservation_id: uuid.UUID, payload: ReservationReschedule, db: Session, current_user: User) -> Reservation`](../../backend/src/reservations/api/reservations.py#L779)**


  Move a `PENDING` or `CONFIRMED` reservation to a different time on the same court.

  Owner or a manager of the court's venue (403 otherwise, 404 if missing). Returns 409 when the reservation is in any other state, when it is a `CONFIRMED` booking on an approval-required court (BR-11 — the approval was for the old slot), or when BR-03 forbids giving up the old slot (already started, or a player past the cancellation cutoff), so moving can't be used to dodge the cutoff. The new slot must pass the slot-shape (schema, 422), booking-window (BR-05, 409), opening-hours (BR-04, 422) and facility-block (BR-08, 409) checks; an overlap with another reservation is caught by the exclusion constraint at commit and returned as 409.

  The price is re-quoted for the new slot, a `TIME_CHANGED` audit event and a notification are written, and the old slot is offered to the waitlist. The status (and a PENDING hold's deadline) is unchanged.


- **[`def list_guests(reservation_id: uuid.UUID, db: Session, current_user: User) -> list[ReservationGuest]`](../../backend/src/reservations/api/reservations.py#L882)**


  Guests on a reservation in invitation order. Owner or a manager of the court's venue; 403 otherwise, 404 if missing.


- **[`def invite_guest(reservation_id: uuid.UUID, payload: GuestInvite, db: Session, current_user: User) -> ReservationGuest`](../../backend/src/reservations/api/reservations.py#L902)**


  Add a registered user (by `user_id` or `email`) as a guest on a reservation.

  Owner or a manager of the court's venue (403 otherwise, 404 if missing). 409 if the reservation is no longer `PENDING`, `CONFIRMED` or `CHECKED_IN`, if it already has `MAX_GUESTS_PER_RESERVATION` guests, if the invitee is the booker, or if they are already invited (unique constraint); 404 if no account matches. Notifies the invitee, re-evaluates the inviter's achievements, and commits.


- **[`def remove_guest(reservation_id: uuid.UUID, user_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/reservations.py#L979)**


  Remove a guest from a reservation (204). Owner or a manager of the court's venue (403 otherwise); 404 if the reservation or the guest isn't found.


- **[`def set_open_to_join(reservation_id: uuid.UUID, payload: ReservationOpenUpdate, db: Session, current_user: User) -> Reservation`](../../backend/src/reservations/api/reservations.py#L1001)**


  Open or close a `CONFIRMED` reservation for "find a partner" join requests.

  Owner or a manager of the court's venue (403 otherwise, 404 if missing); 409 unless the reservation is `CONFIRMED`. The note is kept only while the game is open. Opening it also records an `OPENED_GAME` activity-feed event. Commits.


- **[`def list_join_requests(reservation_id: uuid.UUID, db: Session, current_user: User) -> list[JoinRequest]`](../../backend/src/reservations/api/reservations.py#L1039)**


  Join requests received for a reservation, oldest first. Owner or a manager of the court's venue; 403 otherwise, 404 if missing.


- **[`def request_to_join(reservation_id: uuid.UUID, payload: JoinRequestCreate, db: Session, current_user: User) -> JoinRequest`](../../backend/src/reservations/api/reservations.py#L1059)**


  Ask to join another player's open game as a guest.

  Any authenticated user except the booker. 404 if the reservation doesn't exist; 409 if it isn't `CONFIRMED` and open to join, if the caller is the host or already a guest, if the game is full, or if the caller already sent a request (unique constraint). Creates a `PENDING` join request, notifies the booker, and commits.


- **[`def accept_join_request(reservation_id: uuid.UUID, request_id: uuid.UUID, db: Session, current_user: User) -> ReservationGuest`](../../backend/src/reservations/api/reservations.py#L1128)**


  Accept a pending join request: the requester becomes a guest.

  Owner or a manager of the court's venue (403 otherwise). 404 if the reservation or the request (on this reservation) isn't found; 409 if the request was already answered, the reservation is no longer `CONFIRMED` and open to join (the same condition as sending a request), it already has `MAX_GUESTS_PER_RESERVATION` guests, or the requester is already a guest. Marks the request `ACCEPTED`, notifies the requester, re-evaluates their achievements, and commits.


- **[`def decline_join_request(reservation_id: uuid.UUID, request_id: uuid.UUID, db: Session, current_user: User) -> JoinRequest`](../../backend/src/reservations/api/reservations.py#L1197)**


  Decline a pending join request and notify the requester.

  Owner or a manager of the court's venue (403 otherwise). 404 if the reservation or the request (on this reservation) isn't found; 409 if the request was already answered.


- **[`def download_reservation_ics(reservation_id: uuid.UUID, db: Session, current_user: User) -> Response`](../../backend/src/reservations/api/reservations.py#L1232)**


  Download one reservation as an .ics calendar file (attachment). Owner or a manager of the court's venue; 403 otherwise, 404 if missing.


- **[`def split_reservation_cost(reservation_id: uuid.UUID, db: Session, current_user: User) -> ReservationSplit`](../../backend/src/reservations/api/reservations.py#L1249)**


  A calculator only — nothing is charged. Splits the reservation's `price_total` (the price frozen when it was booked, ADR-009) evenly across the booker and their guests.

  Owner or a manager of the court's venue (403 otherwise, 404 if missing). `total_cost` and `per_person` are null when the reservation has no stored price.



### `api/reviews.py`

[Zdrojový soubor](../../backend/src/reservations/api/reviews.py)


Court reviews API — players review courts after a completed visit, attach photos, vote reviews helpful and comment on them; venue managers reply to reviews of their own courts (venue scope, ADR-008 / BR-10).

Helpful counts, image lists and comment counts are not columns: the `_attach_*` helpers set them as transient attributes in bulk queries before a `Review` is serialized as `ReviewOut`.


- **[`def _attach_helpful_votes(db: Session, reviews: list[Review], current_user: User | None) -> list[Review]`](../../backend/src/reservations/api/reviews.py#L50)**


  Set `helpful_count` and `voted_helpful_by_me` on each review.

  Two bulk queries for the whole list; `voted_helpful_by_me` is always False for an anonymous viewer (`current_user is None`).


- **[`def _attach_comment_counts(db: Session, reviews: list[Review]) -> list[Review]`](../../backend/src/reservations/api/reviews.py#L82)**


  Set the transient `comment_count` on each review in one grouped query.


- **[`def _attach_images(db: Session, reviews: list[Review]) -> list[Review]`](../../backend/src/reservations/api/reviews.py#L99)**


  Same bulk-query-then-transient-attribute pattern as courts.py's `_attach_images` — one query for the whole page, not one per review.


- **[`def create_review(payload: ReviewCreate, db: Session, current_user: User) -> Review`](../../backend/src/reservations/api/reviews.py#L119)**


  Review the court of one of the caller's completed reservations.

  Only the booker may review (403), only a COMPLETED reservation (409), and only once per reservation — a second attempt hits the unique constraint and returns 409. Raises 404 if the reservation doesn't exist. Rating/comment validation is `ReviewCreate`'s.


- **[`def list_court_reviews(court_id: uuid.UUID, db: Session, current_user: User | None) -> list[Review]`](../../backend/src/reservations/api/reviews.py#L160)**


  List a court's reviews, newest first, with photos, helpful votes and comment counts.

  Public: works without a token; when signed in, `voted_helpful_by_me` reflects the caller. An unknown court simply returns an empty list.


- **[`def list_my_reviews(db: Session, current_user: User) -> list[Review]`](../../backend/src/reservations/api/reviews.py#L182)**


  List the reviews the caller has written, newest first, fully decorated like `list_court_reviews`.


- **[`def toggle_review_helpful(review_id: uuid.UUID, db: Session, current_user: User) -> Review`](../../backend/src/reservations/api/reviews.py#L199)**


  Toggle the caller's "helpful" vote on a review and return the updated review. Raises 404 if the review doesn't exist. Voting on your own review is not prevented.


- **[`def delete_review(review_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/reviews.py#L228)**


  Delete one of the caller's own reviews together with its photos' rows, helpful votes and comments (explicit child deletes, since the models have no cascading relationship). Raises 404 / 403 (not the author). Stored image files are not removed from disk.


- **[`def reply_to_review(review_id: uuid.UUID, payload: ReviewReplyCreate, db: Session, current_user: User) -> Review`](../../backend/src/reservations/api/reviews.py#L264)**


  Set or replace the venue's public reply to a review.

  Venue manager or admin only (403 from `get_current_manager`), and the manager must manage the review's court's venue (403 from `require_court_manager`, ADR-008). Stamps `manager_reply_at`. Raises 404 if the review doesn't exist.


- **[`def delete_review_reply(review_id: uuid.UUID, db: Session, current_user: User) -> Review`](../../backend/src/reservations/api/reviews.py#L290)**


  Remove the venue's reply from a review. Same access rules and errors as `reply_to_review`.


- **[`def add_review_image(review_id: uuid.UUID, file: UploadFile=File(...), db: Session, current_user: User) -> Review`](../../backend/src/reservations/api/reviews.py#L315)**


  Attach a photo to one of the caller's own reviews (multipart `file`).

  At most `MAX_REVIEW_IMAGES` photos per review (400 beyond that). The image is validated, compressed and stored by `images.compress_and_store_review_image` (400 for a bad image) and appended at the next position. Raises 404 / 403 (not the author).


- **[`def delete_review_image(review_id: uuid.UUID, image_id: uuid.UUID, db: Session, current_user: User) -> Review`](../../backend/src/reservations/api/reviews.py#L355)**


  Remove one photo from one of the caller's own reviews and return the updated review. Raises 404 if the review or the photo (within that review) doesn't exist, 403 if the caller isn't the author.


- **[`def list_review_comments(review_id: uuid.UUID, db: Session, _current_user: User) -> list[ReviewComment]`](../../backend/src/reservations/api/reviews.py#L382)**


  List a review's comments, oldest first. Any signed-in user; 404 if the review doesn't exist.


- **[`def add_review_comment(review_id: uuid.UUID, payload: ReviewCommentCreate, db: Session, current_user: User) -> ReviewComment`](../../backend/src/reservations/api/reviews.py#L406)**


  Add a comment to a review as the caller. Any signed-in user; 404 if the review doesn't exist; body validation is `ReviewCommentCreate`'s.


- **[`def delete_review_comment(review_id: uuid.UUID, comment_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/reviews.py#L430)**


  Delete a review comment — its author or an admin only (403 otherwise). Raises 404 if the comment doesn't exist or belongs to another review.



### `api/social.py`

[Zdrojový soubor](../../backend/src/reservations/api/social.py)


Player-facing social API under `/users` — player search/directory, public profiles with stats, editing one's own profile, and following.

Privacy rule used throughout: a profile's bio, stats and follower lists are visible only to the player themself, an admin, or anyone when the profile is public (`User.profile_public`).


- **[`def search_players(q: str='', limit: int=Query(default=20, ge=1, le=50), offset: int=Query(default=0, ge=0), db: Session, current_user: U…`](../../backend/src/reservations/api/social.py#L48)**


  Search players by name, or browse the public-player directory.

  With fewer than 2 characters in `q`, returns public profiles (excluding the caller) alphabetically, paged by `limit`/`offset`. Otherwise matches public profiles whose name contains `q` (case-insensitive; `%` and `_` match literally), plus any user — public or private — whose email equals `q` exactly, so the invite-by-email flow keeps working, paged the same way. The caller is never included.


- **[`def _follow_count(db: Session, column, user_id: uuid.UUID) -> int`](../../backend/src/reservations/api/social.py#L107)**


  Count `PlayerFollow` rows where `column` equals `user_id` — pass `PlayerFollow.followee_id` for followers, `follower_id` for following.


- **[`def _recent_matches(db: Session, user_id: uuid.UUID) -> list[RecentMatchOut]`](../../backend/src/reservations/api/social.py#L118)**


  Last few COMPLETED reservations this player was part of, as booker or guest (a `ReservationGuest` row). Opponent/result are only filled in for a 1-on-1 reservation with a reported MatchResult — same scope as ratings.py.


- **[`def _profile_stats(db: Session, user_id: uuid.UUID) -> PlayerProfileStats`](../../backend/src/reservations/api/social.py#L175)**


  Build the stats block of a player profile: activity counters from `achievements.player_stats`, earned achievements (in catalog order, with when each was earned), per-sport skill ratings and recent matches.


- **[`def get_player_profile(user_id: uuid.UUID, db: Session, current_user: User) -> PlayerProfileOut`](../../backend/src/reservations/api/social.py#L214)**


  Return a player's profile as seen by the caller.

  Always includes the user summary, follower/following counts and whether the caller follows them. `bio` and `stats` are `null` unless the profile is visible (own profile, public profile, or caller is an admin). Raises 404 if the user does not exist.


- **[`def update_my_profile(payload: ProfileUpdate, db: Session, current_user: User) -> PlayerProfileOut`](../../backend/src/reservations/api/social.py#L256)**


  Update the caller's own bio and/or profile visibility.

  Fields left out (or `null`) are unchanged; an empty bio string clears the bio. Commits and returns the refreshed own profile.


- **[`def follow_player(user_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/social.py#L274)**


  Follow another player.

  Idempotent: following someone already followed is a silent 204. On a new follow, notifies the followee (NEW_FOLLOWER) and emits a FOLLOWED_PLAYER activity event for the caller. Raises 400 when following yourself, 404 when the player does not exist.


- **[`def unfollow_player(user_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/social.py#L316)**


  Stop following a player. Idempotent — 204 even if not following.


- **[`def _require_visible_profile(db: Session, user_id: uuid.UUID, current_user: User) -> User`](../../backend/src/reservations/api/social.py#L332)**


  Same visibility rule get_player_profile applies to bio/stats — a private profile's follower/following *list* is at least as sensitive as those, so it needs the same gate rather than being open to anyone signed in.


- **[`def list_followers(user_id: uuid.UUID, db: Session, current_user: User) -> list[FollowerOut]`](../../backend/src/reservations/api/social.py#L349)**


  List who follows the given player, most recent follow first.

  Subject to the profile-visibility rule: 404 if the player does not exist, 403 if their profile is private and the caller is neither them nor an admin.


- **[`def list_following(user_id: uuid.UUID, db: Session, current_user: User) -> list[FollowerOut]`](../../backend/src/reservations/api/social.py#L373)**


  List whom the given player follows, most recent follow first.

  Same visibility rule and errors as `list_followers` (404 / 403).



### `api/stats.py`

[Zdrojový soubor](../../backend/src/reservations/api/stats.py)


HTTP API for achievements and player statistics: `/achievements`, `/stats/...`.

The achievement definitions and the stats computation live in `achievements.py`; this router only exposes them. Statistics count `COMPLETED` reservations only.


- **[`def list_achievement_catalog() -> list[AchievementOut]`](../../backend/src/reservations/api/stats.py#L24)**


  Every achievement that can be earned (key, title, description, icon); public, without per-user progress.


- **[`def list_my_achievements(db: Session, current_user: User) -> list[AchievementOut]`](../../backend/src/reservations/api/stats.py#L33)**


  The full achievement catalog with `earned_at` set on the ones the caller has unlocked (null otherwise).

  Side effect: re-evaluates the caller's achievements first and commits any newly earned ones (which also notifies them), so a GET can create rows.


- **[`def get_my_stats(db: Session, current_user: User) -> PlayerStats`](../../backend/src/reservations/api/stats.py#L65)**


  The caller's player statistics: completed reservations, hours played (rounded to 0.1 h), distinct courts and sports played, current weekly streak, and unlocked/total achievement counts.


- **[`def get_leaderboard(limit: int=20, db: Session, _current_user: User) -> list[LeaderboardEntry]`](../../backend/src/reservations/api/stats.py#L104)**


  Players ranked by number of `COMPLETED` reservations (top `limit`, default 20), with their total hours played. Any authenticated user. Ranks are numbered 1..n over the returned rows, without gaps.



### `api/teams.py`

[Zdrojový soubor](../../backend/src/reservations/api/teams.py)


Teams API under `/teams` — creating teams, managing the roster and roles, public discovery with join requests, and each team's chat.

Team roles: OWNER (everything, incl. delete, visibility, roles), CAPTAIN (add/remove plain members, handle join requests, edit details/avatar), MEMBER (read the team and its chat). Every roster change re-syncs the team conversation's participants via `chat.get_or_create_team_conversation`.


- **[`def _to_out(db: Session, team: Team, viewer_id: uuid.UUID) -> TeamOut`](../../backend/src/reservations/api/teams.py#L51)**


  Build the full `TeamOut` for a team: members (with user summaries, in join order) and `my_role` — the viewer's role, defaulting to MEMBER when the viewer isn't on the roster.


- **[`def _get_membership(db: Session, team_id: uuid.UUID, user_id: uuid.UUID) -> TeamMember | None`](../../backend/src/reservations/api/teams.py#L86)**


  Return the user's `TeamMember` row in the team, or None.


- **[`def _require_member(db: Session, team_id: uuid.UUID, user_id: uuid.UUID) -> TeamMember`](../../backend/src/reservations/api/teams.py#L97)**


  Return the user's membership in the team, raising 403 if they aren't a member.


- **[`def _can_manage(role: TeamRole) -> bool`](../../backend/src/reservations/api/teams.py#L106)**


  Owner or captain — can add/remove non-owner members and handle join requests. Deleting the team, changing public/private, and promoting/ demoting a captain stay owner-only (checked separately, not here).


- **[`def _require_manager(db: Session, team_id: uuid.UUID, user_id: uuid.UUID) -> TeamMember`](../../backend/src/reservations/api/teams.py#L113)**


  Return the user's membership, raising 403 unless they are a member with OWNER or CAPTAIN role (see `_can_manage`).


- **[`def _get_team_or_404(db: Session, team_id: uuid.UUID) -> Team`](../../backend/src/reservations/api/teams.py#L124)**


  Load a team by id, raising 404 if it doesn't exist.


- **[`def create_team(payload: TeamCreate, db: Session, current_user: User) -> TeamOut`](../../backend/src/reservations/api/teams.py#L133)**


  Create a team with the caller as its OWNER and set up its chat.

  Team names are unique (409 if taken). Creates the team, the owner's membership and the team conversation in one commit.


- **[`def list_my_teams(db: Session, current_user: User) -> list[TeamOut]`](../../backend/src/reservations/api/teams.py#L164)**


  List every team the caller belongs to (any role), newest team first, each with its full roster.


- **[`def discover_teams(q: str='', sport: SportType | None=None, limit: int=Query(default=20, ge=1, le=50), offset: int=Query(default=0, ge=0)…`](../../backend/src/reservations/api/teams.py#L185)**


  Public teams the caller isn't already in — the browsable counterpart to /teams/mine, same "public unless opted out" shape as GET /users/search browsing public player profiles. `q` is a case-insensitive substring of the team name (LIKE wildcards in it are matched literally).


- **[`def list_my_join_requests(db: Session, current_user: User) -> list[TeamJoinRequest]`](../../backend/src/reservations/api/teams.py#L237)**


  Every pending request the caller has out, across all teams — lets the discover grid show "Requested" instead of letting them queue up a second request for the same team after a page reload.


- **[`def get_team(team_id: uuid.UUID, db: Session, current_user: User) -> TeamOut`](../../backend/src/reservations/api/teams.py#L253)**


  Return a team with its roster. Members only: 404 if the team doesn't exist, 403 if the caller isn't on it.


- **[`def update_team(team_id: uuid.UUID, payload: TeamUpdate, db: Session, current_user: User) -> TeamOut`](../../backend/src/reservations/api/teams.py#L266)**


  Partially update a team's details (only fields sent are changed).

  Owner or captain (403 otherwise); changing `is_public` is owner-only (403). A new name must not belong to another team (409). Raises 404 if the team doesn't exist.


- **[`def upload_team_avatar(team_id: uuid.UUID, file: UploadFile=File(...), db: Session, current_user: User) -> TeamOut`](../../backend/src/reservations/api/teams.py#L298)**


  Upload a new team avatar (multipart `file`) — owner or captain only.

  The image is validated, compressed and stored by `images.compress_and_store_team_avatar` (400 for a bad image); the previous file is not deleted. Raises 404 / 403.


- **[`def get_team_chat(team_id: uuid.UUID, db: Session, current_user: User) -> ConversationOut`](../../backend/src/reservations/api/teams.py#L319)**


  Open (get or create) the team's group conversation, re-syncing its participants to the current roster. Members only (404 / 403).


- **[`def add_team_member(team_id: uuid.UUID, payload: TeamMemberAdd, db: Session, current_user: User) -> TeamOut`](../../backend/src/reservations/api/teams.py#L340)**


  Add a player to the team directly, by `user_id` or by exact `email`.

  Owner or captain only (403). Raises 404 if the team or the player doesn't exist. Adding an existing member is a no-op; a new member gets the MEMBER role, joins the team chat, is notified (TEAM_MEMBER_ADDED) and gets a JOINED_TEAM activity event.


- **[`def set_member_role(team_id: uuid.UUID, user_id: uuid.UUID, payload: TeamMemberRoleUpdate, db: Session, current_user: User) -> TeamOut`](../../backend/src/reservations/api/teams.py#L381)**


  Promote a member to CAPTAIN or demote a captain back to MEMBER.

  Owner only (403). Raises 400 for any other target role (ownership can't be granted here), 404 if the target isn't a member, 409 if the target is the owner.


- **[`def remove_team_member(team_id: uuid.UUID, user_id: uuid.UUID, db: Session, current_user: User) -> TeamOut`](../../backend/src/reservations/api/teams.py#L419)**


  Remove a member from the team, or leave it yourself.

  Anyone may remove themselves; otherwise the owner may remove anyone and a captain only plain members (403). The last remaining owner can never be removed (409 — delete the team instead). Raises 404 if the team or the target membership doesn't exist. The team chat is re-synced, so the removed player loses access to it immediately.


- **[`def request_to_join(team_id: uuid.UUID, db: Session, current_user: User) -> TeamJoinRequest`](../../backend/src/reservations/api/teams.py#L480)**


  Ask to join a public team; notifies its owner and captains.

  Raises 404 if the team doesn't exist, 403 if it isn't public, 409 if the caller is already a member or already has a PENDING request for this team. Requests are unique per team and user, so a previously decided (DECLINED, or ACCEPTED and since removed from the team) request row is reset to PENDING and reused rather than blocking the player forever.


- **[`def list_join_requests(team_id: uuid.UUID, db: Session, current_user: User) -> list[TeamJoinRequest]`](../../backend/src/reservations/api/teams.py#L543)**


  List the team's pending join requests, oldest first — owner or captain only (404 / 403).


- **[`def _get_pending_join_request(db: Session, team_id: uuid.UUID, request_id: uuid.UUID) -> TeamJoinRequest`](../../backend/src/reservations/api/teams.py#L563)**


  Load a join request of this team that is still PENDING.

  Raises 404 if it doesn't exist or belongs to another team, 409 if it has already been accepted or declined.


- **[`def accept_join_request(team_id: uuid.UUID, request_id: uuid.UUID, db: Session, current_user: User) -> TeamOut`](../../backend/src/reservations/api/teams.py#L581)**


  Accept a pending join request — owner or captain only.

  Marks the request ACCEPTED, adds the requester as MEMBER (if not already on the team) and to the team chat, notifies them (TEAM_JOIN_REQUEST_ACCEPTED) and emits a JOINED_TEAM activity event. Raises 404 / 403 / 409 (request already decided).


- **[`def decline_join_request(team_id: uuid.UUID, request_id: uuid.UUID, db: Session, current_user: User) -> TeamJoinRequest`](../../backend/src/reservations/api/teams.py#L628)**


  Decline a pending join request — owner or captain only.

  The request row is kept with status DECLINED and the requester is notified (TEAM_JOIN_REQUEST_DECLINED). Raises 404 / 403 / 409 (already decided).


- **[`def cancel_join_request(team_id: uuid.UUID, request_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/teams.py#L659)**


  Withdraw the caller's own pending join request (hard delete).

  Raises 404 if the request doesn't exist in this team, 409 if it was already decided, 403 if it belongs to someone else.


- **[`def delete_team(team_id: uuid.UUID, db: Session, current_user: User) -> None`](../../backend/src/reservations/api/teams.py#L681)**


  Permanently delete a team — owner only (403 otherwise, 404 if missing).

  Deletes, in dependency order, the reactions on the team chat's messages, the messages and participants and the conversation itself, all join requests, all memberships, then the team, in one commit.



### `api/venues.py`

[Zdrojový soubor](../../backend/src/reservations/api/venues.py)


Venues and their manager assignments (ADR-008).

Creating a venue and (un)assigning managers is admin-only; a venue's own managers may edit its details and see who else manages it.


- **[`def _get_venue(db: Session, venue_id: uuid.UUID) -> Venue`](../../backend/src/reservations/api/venues.py#L41)**


  Load a venue by id (active or not), or raise 404 if it doesn't exist.


- **[`def _with_court_counts(db: Session, venues: list[Venue]) -> list[VenueOut]`](../../backend/src/reservations/api/venues.py#L49)**


  Serialize venues as `VenueOut`, filling in `court_count`.

  Counts only active courts, in one grouped query for the whole list rather than one query per venue; a venue with no active court gets 0.


- **[`def _managers(db: Session, venue_id: uuid.UUID) -> list[VenueManager]`](../../backend/src/reservations/api/venues.py#L71)**


  The venue's manager assignments, oldest first.

  Each assignment's `User` is eager-loaded, as `VenueManagerOut` nests it.


- **[`def list_venues(include_inactive: bool=False, db: Session, current_user: User | None) -> list[VenueOut]`](../../backend/src/reservations/api/venues.py#L86)**


  List venues by name, each with its number of active courts.

  Public: anonymous callers and players see active venues only. `include_inactive=true` also returns deactivated venues and is admin-only — anyone else gets 403.


- **[`def list_my_venues(db: Session, manager: User) -> list[VenueOut]`](../../backend/src/reservations/api/venues.py#L108)**


  List the venues the caller manages (ADR-008) — every venue for an admin.

  Unlike `GET /venues`, includes inactive venues the caller manages. Requires a venue manager or admin (403 otherwise).


- **[`def get_venue(venue_id: uuid.UUID, db: Session) -> VenueOut`](../../backend/src/reservations/api/venues.py#L125)**


  Return one venue with its active-court count.

  Public, and does not filter on `active`: a deactivated venue is still returned. 404 if the id doesn't exist.


- **[`def create_venue(payload: VenueCreate, db: Session, _admin: User) -> VenueOut`](../../backend/src/reservations/api/venues.py#L135)**


  Create a venue (admin only, ADR-008).

  The venue starts with default opening hours of 07:00–22:00 on every weekday (ADR-009) until its managers set real ones via `PUT /venues/{id}/opening-hours`. Venue names are unique: 409 if the name is taken. 403 for a non-admin.


- **[`def update_venue(venue_id: uuid.UUID, payload: VenueUpdate, db: Session, manager: User) -> VenueOut`](../../backend/src/reservations/api/venues.py#L162)**


  Partially update a venue's name, address, description or `active` flag.

  Only a manager of this venue or an admin (403 otherwise; 404 for an unknown venue). Only fields present in the body change. Renaming to a name another venue already has is 409.


- **[`def list_venue_managers(venue_id: uuid.UUID, db: Session, manager: User) -> list[VenueManager]`](../../backend/src/reservations/api/venues.py#L190)**


  List who manages this venue, oldest assignment first.

  Visible to the venue's own managers and to admins (403 otherwise; 404 for an unknown venue).


- **[`def assign_venue_manager(venue_id: uuid.UUID, user_id: uuid.UUID, db: Session, _admin: User) -> list[VenueManager]`](../../backend/src/reservations/api/venues.py#L206)**


  Assign a venue manager to a venue (admin only, ADR-008). Idempotent.

  The user must already hold the VENUE_MANAGER role (granted through `PATCH /admin/users/{id}/role`) — assigning doesn't promote, so any other role is 409. 404 for an unknown venue or user. Returns the venue's full manager list after the change.


- **[`def unassign_venue_manager(venue_id: uuid.UUID, user_id: uuid.UUID, db: Session, _admin: User) -> None`](../../backend/src/reservations/api/venues.py#L239)**


  Remove a manager's assignment to a venue (admin only).

  The user keeps the VENUE_MANAGER role — only the link to this venue is deleted. 404 if that user isn't assigned to this venue.


- **[`def _opening_hours_out(db: Session, venue_id: uuid.UUID) -> list[OpeningHoursDay]`](../../backend/src/reservations/api/venues.py#L263)**


  The venue's open weekdays as `OpeningHoursDay` rows, Monday first.

  Stored minutes are rendered back as venue-local "HH:MM" labels.


- **[`def get_opening_hours(venue_id: uuid.UUID, db: Session) -> list[OpeningHoursDay]`](../../backend/src/reservations/api/venues.py#L281)**


  Return the venue's weekly opening hours (ADR-009, BR-04).

  Public. Only open weekdays are listed; a weekday not in the list is closed. Times are venue-local (Europe/Prague) "HH:MM". 404 for an unknown venue.


- **[`def replace_opening_hours(venue_id: uuid.UUID, payload: OpeningHoursUpdate, db: Session, manager: User) -> list[OpeningHoursDay]`](../../backend/src/reservations/api/venues.py#L294)**


  Replace the venue's whole weekly opening hours (ADR-009, BR-04).

  Only a manager of this venue or an admin (403 otherwise; 404 for an unknown venue). A weekday left out of `days` becomes closed. Rows are updated in place rather than deleted and recreated, so the audit log (ADR-007) records only the days that actually changed.

  Applies to bookings made from now on — existing reservations outside the new hours are kept, the same grandfathering as a court switched to approval-required (D-19).



### `api/waitlist.py`

[Zdrojový soubor](../../backend/src/reservations/api/waitlist.py)


Waitlist for a taken slot: join, list, accept an offer, cancel.

A player waits for one exact court + start + end. When that slot frees up (cancel, rejection, expiry) `waitlist_service.offer_next` offers it to the earliest WAITING entry for a limited time; accepting books it through the same lifecycle as a normal booking (BR-07 limits, BR-09 transitions, BR-11 approval).


- **[`def _get_active_court(db: Session, court_id: uuid.UUID) -> Court`](../../backend/src/reservations/api/waitlist.py#L49)**


  Load a bookable court; 404 if it doesn't exist or is inactive.


- **[`def _get_owned_entry(db: Session, current_user: User, entry_id: uuid.UUID) -> WaitlistEntry`](../../backend/src/reservations/api/waitlist.py#L57)**


  Load a waitlist entry belonging to the caller.

  Raises 404 if it doesn't exist, 403 if it belongs to someone else.


- **[`def join_waitlist(payload: WaitlistJoin, db: Session, current_user: User) -> WaitlistEntry`](../../backend/src/reservations/api/waitlist.py#L73)**


  Join the waitlist for a slot that is currently taken.

  Requires authentication. The slot is matched exactly: a reservation in a blocking state (BR-02) must exist with this court, start and end, otherwise the slot is free and the request is 400 ("book it directly"). 404 for an unknown or inactive court; 409 if the caller already has a WAITING or OFFERED entry for the same slot. Creates a WAITING entry and sends the caller a WAITLIST_JOINED notification.


- **[`def list_my_waitlist(db: Session, current_user: User) -> list[WaitlistEntry]`](../../backend/src/reservations/api/waitlist.py#L137)**


  List the caller's waitlist entries in every status, newest first.


- **[`def accept_waitlist_offer(entry_id: uuid.UUID, db: Session, current_user: User) -> Reservation`](../../backend/src/reservations/api/waitlist.py#L150)**


  Accept a waitlist offer, booking the offered slot for the caller.

  Only the entry's owner (403 otherwise; 404 if unknown). The entry must be OFFERED and its offer not yet expired (409 otherwise). Accepting is booking, so the same checks as Create apply in the same order: the booking window (BR-05, 409 — e.g. the slot has started or is inside the lead time), the venue's opening hours (BR-04, 422), facility blocks added since the offer (BR-08, 409), the active-reservation limit and the no-show pause (BR-07, 409). A refusal leaves the offer OFFERED.

  The new reservation is created as a PENDING hold priced at today's rates (ADR-009) and then moved through the lifecycle like a Confirm: to PENDING_APPROVAL on an approval-required court (BR-11 — managers are asked to decide), otherwise to CONFIRMED with a confirmation notification. If someone booked the slot directly in the meantime, the exclusion constraint (ADR-001) rejects the insert and the answer is 409 with nothing changed. On success the entry becomes ACCEPTED and a CREATED event is recorded.


- **[`def cancel_waitlist_entry(entry_id: uuid.UUID, db: Session, current_user: User) -> WaitlistEntry`](../../backend/src/reservations/api/waitlist.py#L242)**


  Leave the waitlist for a slot.

  Only the entry's owner (403 otherwise; 404 if unknown). An entry already ACCEPTED, CANCELLED or EXPIRED is 409. If the entry held a live offer, the slot is offered straight to the next WAITING player (`waitlist_service.offer_next`).



## Modely (tabulky)


[`models/__init__.py`](#models__init__py) · [`models/achievement.py`](#modelsachievementpy) · [`models/activity_event.py`](#modelsactivity_eventpy) · [`models/audit_log.py`](#modelsaudit_logpy) · [`models/challenge.py`](#modelschallengepy) · [`models/challenge_completion.py`](#modelschallenge_completionpy) · [`models/conversation.py`](#modelsconversationpy) · [`models/conversation_participant.py`](#modelsconversation_participantpy) · [`models/court.py`](#modelscourtpy) · [`models/court_image.py`](#modelscourt_imagepy) · [`models/facility_block.py`](#modelsfacility_blockpy) · [`models/favorite.py`](#modelsfavoritepy) · [`models/join_request.py`](#modelsjoin_requestpy) · [`models/match_result.py`](#modelsmatch_resultpy) · [`models/message.py`](#modelsmessagepy) · [`models/message_reaction.py`](#modelsmessage_reactionpy) · [`models/notification.py`](#modelsnotificationpy) · [`models/opening_hours.py`](#modelsopening_hourspy) · [`models/payment.py`](#modelspaymentpy) · [`models/player_follow.py`](#modelsplayer_followpy) · [`models/price_rule.py`](#modelsprice_rulepy) · [`models/push_delivery.py`](#modelspush_deliverypy) · [`models/push_subscription.py`](#modelspush_subscriptionpy) · [`models/reservation.py`](#modelsreservationpy) · [`models/reservation_event.py`](#modelsreservation_eventpy) · [`models/reservation_guest.py`](#modelsreservation_guestpy) · [`models/reservation_series.py`](#modelsreservation_seriespy) · [`models/review.py`](#modelsreviewpy) · [`models/review_comment.py`](#modelsreview_commentpy) · [`models/review_image.py`](#modelsreview_imagepy) · [`models/review_vote.py`](#modelsreview_votepy) · [`models/skill_rating.py`](#modelsskill_ratingpy) · [`models/team.py`](#modelsteampy) · [`models/team_join_request.py`](#modelsteam_join_requestpy) · [`models/team_member.py`](#modelsteam_memberpy) · [`models/user.py`](#modelsuserpy) · [`models/venue.py`](#modelsvenuepy) · [`models/waitlist.py`](#modelswaitlistpy)


### `models/__init__.py`

[Zdrojový soubor](../../backend/src/reservations/models/__init__.py)


ORM model package: re-exports every SQLAlchemy model, enum and status set.

Importing this package registers every table on `db.Base.metadata`, which is what Alembic's `env.py` and the migration tests compare the migrations against (ADR-006). Import models from here (`from reservations.models import ...`).



### `models/achievement.py`

[Zdrojový soubor](../../backend/src/reservations/models/achievement.py)


`UserAchievement` — the record of which achievements a user has unlocked.


- **[`class UserAchievement(Base)`](../../backend/src/reservations/models/achievement.py#L12)**


  One row per achievement a user has unlocked. The catalog of possible achievements lives in code (reservations.achievements) — this table only records who has earned which key and when.



### `models/activity_event.py`

[Zdrojový soubor](../../backend/src/reservations/models/activity_event.py)


`ActivityEvent` — the append-only source of the social activity feed.


- **[`class ActivityEvent(Base)`](../../backend/src/reservations/models/activity_event.py#L12)**


  One row per feed-worthy thing a user did — followed someone, joined a team, completed a match, unlocked an achievement or a challenge, opened a game up to join. `type` is a plain string, deliberately not a Postgres enum, so a new event type is a pure code change, never another manual drop/recreate/reseed migration cycle. `payload` holds whatever that type needs to render (ids + display names) — an append-only table populated at the point of action (see activity.emit_activity), not a live union query across five differently-shaped tables at read time.



### `models/audit_log.py`

[Zdrojový soubor](../../backend/src/reservations/models/audit_log.py)


`AuditLog` and `AuditAction` — the generic who-changed-what log (ADR-007).


- **[`class AuditAction(enum.StrEnum)`](../../backend/src/reservations/models/audit_log.py#L16)**


  What happened to the audited entity in the flush that wrote the row.


- **[`class AuditLog(Base)`](../../backend/src/reservations/models/audit_log.py#L24)**


  One row per audited entity changed in a flush (ADR-007), written by `audit.py` in the same transaction as the change — so it exists exactly when the change was committed. Append-only; nothing updates or deletes it.



### `models/challenge.py`

[Zdrojový soubor](../../backend/src/reservations/models/challenge.py)


`Challenge` and `ChallengeMetric` — manager-authored, time-boxed player goals.


- **[`class ChallengeMetric(enum.StrEnum)`](../../backend/src/reservations/models/challenge.py#L14)**


  What a `Challenge` counts towards its `target` (reservations completed, distinct courts played, guests invited, reviews written).


- **[`class Challenge(Base)`](../../backend/src/reservations/models/challenge.py#L24)**


  A time-boxed goal, e.g. "play 10 sessions this autumn" — mirrors achievements.py's catalog/check shape, but admin/manager-authored via the API instead of hardcoded in code, so a manager can run a new seasonal push without a redeploy.



### `models/challenge_completion.py`

[Zdrojový soubor](../../backend/src/reservations/models/challenge_completion.py)


`ChallengeCompletion` — which user completed which `Challenge`, and when.


- **[`class ChallengeCompletion(Base)`](../../backend/src/reservations/models/challenge_completion.py#L12)**


  One row per challenge a user has completed — the exact UserAchievement shape (the catalog/definition lives elsewhere, this table only records who completed what and when).



### `models/conversation.py`

[Zdrojový soubor](../../backend/src/reservations/models/conversation.py)


`Conversation` and `ConversationKind` — a chat thread (ADR-004).


- **[`class ConversationKind(enum.StrEnum)`](../../backend/src/reservations/models/conversation.py#L13)**


  Which of the three chat thread types a `Conversation` is: a direct message between two users, a reservation's thread, or a team's thread.


- **[`class Conversation(Base)`](../../backend/src/reservations/models/conversation.py#L22)**


  A chat thread (ADR-004). Exactly one of the kind-specific keys is set: `dm_key` for DM, `reservation_id` for RESERVATION, `team_id` for TEAM — each is unique, so there is at most one thread per user pair, per reservation and per team. Who may read/post is decided by `ConversationParticipant` rows, not by this table.



### `models/conversation_participant.py`

[Zdrojový soubor](../../backend/src/reservations/models/conversation_participant.py)


`ConversationParticipant` — chat membership and read position.


- **[`class ConversationParticipant(Base)`](../../backend/src/reservations/models/conversation_participant.py#L12)**


  Who's in a conversation, and how far they've read it. The single source of truth for chat authorization (does a row exist for this user+conversation?) across all three Conversation kinds.



### `models/court.py`

[Zdrojový soubor](../../backend/src/reservations/models/court.py)


`Court`, `SportType` and `Amenity` — the bookable resource of the system.


- **[`class SportType(enum.StrEnum)`](../../backend/src/reservations/models/court.py#L14)**


  The sports the system books courts for; also reused by `Challenge`, `Team` and `SkillRating` (one shared Postgres enum `sport_type`).


- **[`class Amenity(enum.StrEnum)`](../../backend/src/reservations/models/court.py#L23)**


  Allowed values for `Court.amenities` (stored as plain strings in an array).


- **[`class Court(Base)`](../../backend/src/reservations/models/court.py#L36)**


  A bookable court — the Resource of the specification. Belongs to one `Venue` (ADR-008), whose opening hours bound its slots (BR-04). `name` is unique system-wide. An inactive court (`active=False`) cannot be booked or confirmed (REQ-01, REQ-04); `requires_approval` switches the Confirm outcome to PENDING_APPROVAL (BR-11). `price_per_hour` is the base rate that `CourtPriceRule` rows override per time window (ADR-009).



### `models/court_image.py`

[Zdrojový soubor](../../backend/src/reservations/models/court_image.py)


`CourtImage` — extra gallery photos of a court.


- **[`class CourtImage(Base)`](../../backend/src/reservations/models/court_image.py#L12)**


  An additional gallery photo for a court — distinct from `Court.image_url`, which stays the single cover photo shown on cards/search results.



### `models/facility_block.py`

[Zdrojový soubor](../../backend/src/reservations/models/facility_block.py)


`FacilityBlock` — a window in which a court cannot be booked (BR-08).


- **[`class FacilityBlock(Base)`](../../backend/src/reservations/models/facility_block.py#L14)**


  A manager-declared window where a court can't be booked (maintenance, a private event, ...) — BR-08. Created by a venue manager of the court's venue or an admin. New reservations in the window are rejected; existing ones that now overlap it get cancelled with a notification.



### `models/favorite.py`

[Zdrojový soubor](../../backend/src/reservations/models/favorite.py)


`Favorite` — a court a user has bookmarked.


- **[`class Favorite(Base)`](../../backend/src/reservations/models/favorite.py#L13)**


  A user's bookmark of a court; unique per (user, court), so favouriting twice is impossible at the database level.



### `models/join_request.py`

[Zdrojový soubor](../../backend/src/reservations/models/join_request.py)


`JoinRequest` and `JoinRequestStatus` — "find a partner" requests for a guest spot.


- **[`class JoinRequestStatus(enum.StrEnum)`](../../backend/src/reservations/models/join_request.py#L14)**


  Lifecycle of a `JoinRequest`: PENDING until the booker accepts or declines it, or the requester cancels it.


- **[`class JoinRequest(Base)`](../../backend/src/reservations/models/join_request.py#L24)**


  A request from another player to fill an open guest spot on someone else's reservation ("find a partner"). Accepting one creates the usual ReservationGuest row, so the rest of the app never has to know requests exist.



### `models/match_result.py`

[Zdrojový soubor](../../backend/src/reservations/models/match_result.py)


`MatchResult` — the reported outcome of a 1-on-1 reservation (feeds `SkillRating`).


- **[`class MatchResult(Base)`](../../backend/src/reservations/models/match_result.py#L12)**


  One result per reservation, reported by either participant. Only meaningful for a 1-on-1 reservation (booker + exactly one guest) — see ratings.py for why a looser group booking has no well-defined winner.



### `models/message.py`

[Zdrojový soubor](../../backend/src/reservations/models/message.py)


`Message` — one chat message in a `Conversation` (ADR-004).


- **[`class Message(Base)`](../../backend/src/reservations/models/message.py#L13)**


  One message in a `Conversation`, sent by a participant. Text, an image, or both; deleting soft-deletes it (`deleted_at` set, content cleared) so the thread keeps a tombstone in place.



### `models/message_reaction.py`

[Zdrojový soubor](../../backend/src/reservations/models/message_reaction.py)


`MessageReaction` and the fixed `ALLOWED_REACTION_EMOJI` palette for chat reactions.


- **[`class MessageReaction(Base)`](../../backend/src/reservations/models/message_reaction.py#L17)**


  One (message, user, emoji) reaction. Toggled, not incremented — the same user reacting with the same emoji twice removes it (see api/chat.py's react_to_message).



### `models/notification.py`

[Zdrojový soubor](../../backend/src/reservations/models/notification.py)


`Notification` and `NotificationType` — the in-app notification inbox.


- **[`class NotificationType(enum.StrEnum)`](../../backend/src/reservations/models/notification.py#L13)**


  Every kind of in-app notification `notify()` can create. A user can mute individual types via `User.muted_notification_types`.


- **[`class Notification(Base)`](../../backend/src/reservations/models/notification.py#L44)**


  Purely internal, in-app notifications — no email/SMS delivery.



### `models/opening_hours.py`

[Zdrojový soubor](../../backend/src/reservations/models/opening_hours.py)


`VenueOpeningHours` — per-venue, per-weekday opening hours (BR-04, ADR-009).


- **[`class VenueOpeningHours(Base)`](../../backend/src/reservations/models/opening_hours.py#L11)**


  One venue's opening hours for one weekday (ADR-009), in venue-local wall-clock minutes since midnight — 1440 is "midnight, end of the day". No row for a weekday means the venue is closed that day.



### `models/payment.py`

[Zdrojový soubor](../../backend/src/reservations/models/payment.py)


`Payment`, `PaymentStatus`, `PaymentMethod` and `LIVE_PAYMENT_STATUSES` (ADR-010).


- **[`class PaymentStatus(enum.StrEnum)`](../../backend/src/reservations/models/payment.py#L26)**


  Lifecycle of a `Payment` (ADR-010). PENDING, PAID and REFUND_PENDING are "live" (see `LIVE_PAYMENT_STATUSES`); FAILED, REFUNDED and REFUND_FAILED are final.


- **[`class PaymentMethod(enum.StrEnum)`](../../backend/src/reservations/models/payment.py#L41)**


  How a `Payment` was taken: online through the gateway or cash at the desk.


- **[`class Payment(Base)`](../../backend/src/reservations/models/payment.py#L56)**


  One payment attempt for a reservation (ADR-010).

  The partial unique index `payment_one_live_per_reservation` lets a reservation have at most one live payment (PENDING, PAID or REFUND_PENDING) at a time — a failed or refunded attempt may be followed by a new one, but the reservation can never be charged twice. `payment_amount_positive` rejects a zero or negative amount. Online refunds are made against `provider_ref` by the worker, which counts `refund_attempts` before giving up with REFUND_FAILED.



### `models/player_follow.py`

[Zdrojový soubor](../../backend/src/reservations/models/player_follow.py)


`PlayerFollow` — a one-directional "follow this player" edge.


- **[`class PlayerFollow(Base)`](../../backend/src/reservations/models/player_follow.py#L12)**


  One-directional "I follow this player" relationship — no accept/ decline handshake, matching how ReservationGuest invites already work in this codebase.



### `models/price_rule.py`

[Zdrojový soubor](../../backend/src/reservations/models/price_rule.py)


`CourtPriceRule` — time-of-day court rates per weekday (ADR-009).


- **[`class CourtPriceRule(Base)`](../../backend/src/reservations/models/price_rule.py#L19)**


  An hourly rate for one court on one weekday between two venue-local times (ADR-009). Where no rule applies, the court's `price_per_hour` is the rate. Two rules of one court can't overlap — enforced by the database, the same way ADR-001 keeps reservations apart.



### `models/push_delivery.py`

[Zdrojový soubor](../../backend/src/reservations/models/push_delivery.py)


`PushDelivery` and `PushDeliveryStatus` — the Web Push outbox (ADR-005).


- **[`class PushDeliveryStatus(enum.StrEnum)`](../../backend/src/reservations/models/push_delivery.py#L13)**


  State of one queued Web Push in the outbox.


- **[`class PushDelivery(Base)`](../../backend/src/reservations/models/push_delivery.py#L21)**


  Transactional outbox for Web Push (ADR-005). `notify()` adds a row in the same transaction as the business change it reports, so a push exists iff that change committed; `push_delivery.py` sends it afterwards, outside any reservation row lock, and retries transient failures.



### `models/push_subscription.py`

[Zdrojový soubor](../../backend/src/reservations/models/push_subscription.py)


`PushSubscription` — a browser/device registered for Web Push (ADR-005).


- **[`class PushSubscription(Base)`](../../backend/src/reservations/models/push_subscription.py#L12)**


  One browser/device's Web Push subscription for a user. A user can have several (one per browser/device they enabled notifications on); `endpoint` is unique across all users, mirroring the Push API's own identity for a subscription.



### `models/reservation.py`

[Zdrojový soubor](../../backend/src/reservations/models/reservation.py)


`Reservation`, `ReservationStatus`, `ACTIVE_RESERVATION_STATUSES` and `REAL_BOOKING_STATUSES`.

The core aggregate of the system. Its table carries the PostgreSQL exclusion constraint `no_overlapping_active_reservations` that enforces BR-02 (no two blocking reservations of one court overlap) under concurrency (ADR-001, REQ-02). Status changes go only through `lifecycle.transition()` (BR-09).


- **[`class ReservationStatus(enum.StrEnum)`](../../backend/src/reservations/models/reservation.py#L33)**


  The reservation lifecycle states (BR-09). PENDING, PENDING_APPROVAL, CONFIRMED and CHECKED_IN block the court (`ACTIVE_RESERVATION_STATUSES`); CANCELLED, EXPIRED, REJECTED, COMPLETED and NO_SHOW are absorbing.


- **[`class Reservation(Base)`](../../backend/src/reservations/models/reservation.py#L71)**


  One player's booking of one court for a half-open interval [start_time, end_time) (BR-01). `user_id` is the owner.

  Database constraints:

  - `no_overlapping_active_reservations` — GiST exclusion constraint: no two reservations of one court in a blocking status may have overlapping `tstzrange(start, end, '[)')`. This is the enforcement of BR-02 and the reason concurrent creates cannot double-book (ADR-001, REQ-02); its status list must equal `ACTIVE_RESERVATION_STATUSES`. - `reservation_time_order` — `end_time > start_time` (BR-01). - `reservation_pending_approval_has_deadline` — a PENDING_APPROVAL row always has `approval_expires_at` (BR-12, risk R-07).

  `hold_expires_at` is the BR-06 hold deadline and `approval_expires_at` the BR-12 approval deadline; `lifecycle.transition()` clears the hold on entering CONFIRMED/PENDING_APPROVAL and the approval deadline on leaving PENDING_APPROVAL.



### `models/reservation_event.py`

[Zdrojový soubor](../../backend/src/reservations/models/reservation_event.py)


`ReservationEvent` and `ReservationEventType` — a reservation's own history trail.


- **[`class ReservationEventType(enum.StrEnum)`](../../backend/src/reservations/models/reservation_event.py#L14)**


  What a `ReservationEvent` records: creation, each lifecycle transition (one value per target status; SUBMITTED for the move to PENDING_APPROVAL), or a TIME_CHANGED reschedule.


- **[`class ReservationEvent(Base)`](../../backend/src/reservations/models/reservation_event.py#L31)**


  Append-only audit trail — one row per status transition or edit, so a reservation's full history can be reconstructed and shown to the user.



### `models/reservation_guest.py`

[Zdrojový soubor](../../backend/src/reservations/models/reservation_guest.py)


`ReservationGuest` — a player added onto someone else's reservation.


- **[`class ReservationGuest(Base)`](../../backend/src/reservations/models/reservation_guest.py#L13)**


  A player invited onto someone else's reservation — team sports like volleyball need more than one booker on the slot.



### `models/reservation_series.py`

[Zdrojový soubor](../../backend/src/reservations/models/reservation_series.py)


`ReservationSeries` — a weekly-recurring booking request.


- **[`class ReservationSeries(Base)`](../../backend/src/reservations/models/reservation_series.py#L14)**


  A weekly-recurring booking request. Each occurrence is a normal Reservation row (series_id pointing back here) so the rest of the app (availability, cancellation, waitlist...) never needs to know series exist.



### `models/review.py`

[Zdrojový soubor](../../backend/src/reservations/models/review.py)


`Review` — a player's 1–5 star rating of a court after a reservation.


- **[`class Review(Base)`](../../backend/src/reservations/models/review.py#L21)**


  One review per completed reservation — you can only rate a court you actually played on, and only once per visit.



### `models/review_comment.py`

[Zdrojový soubor](../../backend/src/reservations/models/review_comment.py)


`ReviewComment` — a discussion reply under a `Review`.


- **[`class ReviewComment(Base)`](../../backend/src/reservations/models/review_comment.py#L13)**


  A reply to someone else's review — open discussion, unlike the review itself (which only the court's actual visitor can write). "Helpful" reactions already exist as ReviewVote; this is the separate "say something back" half of item 12, not a second reaction system.



### `models/review_image.py`

[Zdrojový soubor](../../backend/src/reservations/models/review_image.py)


`ReviewImage` — a photo attached to a `Review`.


- **[`class ReviewImage(Base)`](../../backend/src/reservations/models/review_image.py#L12)**


  A photo attached to a review by its author — same shape as `CourtImage`, one table per gallery-style concept rather than a shared generic one.



### `models/review_vote.py`

[Zdrojový soubor](../../backend/src/reservations/models/review_vote.py)


`ReviewVote` — a "this review was helpful" vote.


- **[`class ReviewVote(Base)`](../../backend/src/reservations/models/review_vote.py#L12)**


  A "this review was helpful" vote — one per user per review, toggled on/off, used to sort reviews by usefulness instead of just recency.



### `models/skill_rating.py`

[Zdrojový soubor](../../backend/src/reservations/models/skill_rating.py)


`SkillRating` — a user's Elo-style rating in one sport.


- **[`class SkillRating(Base)`](../../backend/src/reservations/models/skill_rating.py#L12)**


  One Elo-style rating per user per sport — created lazily (default 1000) the first time a match result touches that sport for that user.



### `models/team.py`

[Zdrojový soubor](../../backend/src/reservations/models/team.py)


`Team` and `TeamRole` — player teams and the roles within them.


- **[`class TeamRole(enum.StrEnum)`](../../backend/src/reservations/models/team.py#L14)**


  A member's role within a `Team`: OWNER (full control), CAPTAIN (manages members and join requests) or MEMBER.


- **[`class Team(Base)`](../../backend/src/reservations/models/team.py#L26)**


  A named group of players with its own chat thread. `name` is unique; `is_public` decides whether other players can discover it and request to join. Membership lives in `TeamMember`.



### `models/team_join_request.py`

[Zdrojový soubor](../../backend/src/reservations/models/team_join_request.py)


`TeamJoinRequest` and `TeamJoinRequestStatus` — requests to join a public team.


- **[`class TeamJoinRequestStatus(enum.StrEnum)`](../../backend/src/reservations/models/team_join_request.py#L14)**


  Lifecycle of a `TeamJoinRequest`: PENDING until an owner/captain accepts or declines it, or the requester cancels it.


- **[`class TeamJoinRequest(Base)`](../../backend/src/reservations/models/team_join_request.py#L24)**


  A request from a player to join a public team — same shape as JoinRequest (models/join_request.py), which does the equivalent for an open reservation slot. Accepting one creates the usual TeamMember row, so the rest of the app never has to know requests exist.



### `models/team_member.py`

[Zdrojový soubor](../../backend/src/reservations/models/team_member.py)


`TeamMember` — a user's membership (and role) in a `Team`.


- **[`class TeamMember(Base)`](../../backend/src/reservations/models/team_member.py#L14)**


  A user's membership in a team with their `TeamRole`; unique per (team, user), so a user is in a team at most once.



### `models/user.py`

[Zdrojový soubor](../../backend/src/reservations/models/user.py)


`User` and `UserRole` — accounts, roles and per-user preferences.


- **[`class UserRole(enum.StrEnum)`](../../backend/src/reservations/models/user.py#L14)**


  System-wide role used for authorization (BR-10): PLAYER, VENUE_MANAGER (scoped to assigned venues, ADR-008) or ADMIN.


- **[`class User(Base)`](../../backend/src/reservations/models/user.py#L26)**


  A registered account. `email` is unique and is the login name; `password_hash` is a bcrypt hash (never logged or returned). `role` drives authorization (BR-10) and the BR-07 active-reservation limit.



### `models/venue.py`

[Zdrojový soubor](../../backend/src/reservations/models/venue.py)


`Venue` and `VenueManager` — facilities owning courts and their managers (ADR-008).


- **[`class Venue(Base)`](../../backend/src/reservations/models/venue.py#L13)**


  A sports facility that owns courts (ADR-008). A venue manager can manage only the venues they're assigned to; an admin manages all.


- **[`class VenueManager(Base)`](../../backend/src/reservations/models/venue.py#L29)**


  Assigns a VENUE_MANAGER user to one venue. Only admins create these.



### `models/waitlist.py`

[Zdrojový soubor](../../backend/src/reservations/models/waitlist.py)


`WaitlistEntry` and `WaitlistStatus` — queueing for a slot that is currently taken.


- **[`class WaitlistStatus(enum.StrEnum)`](../../backend/src/reservations/models/waitlist.py#L15)**


  Lifecycle of a `WaitlistEntry`: WAITING in the queue, OFFERED a time-boxed hold on the freed slot, then ACCEPTED, EXPIRED (offer lapsed) or CANCELLED.


- **[`class WaitlistEntry(Base)`](../../backend/src/reservations/models/waitlist.py#L27)**


  A user queued for one exact court+slot that was full when they asked. First-in-line gets a time-boxed offer when the slot frees up.



## Schémata (Pydantic, tvar JSON)


[`schemas/__init__.py`](#schemas__init__py) · [`schemas/achievement.py`](#schemasachievementpy) · [`schemas/activity.py`](#schemasactivitypy) · [`schemas/admin.py`](#schemasadminpy) · [`schemas/auth.py`](#schemasauthpy) · [`schemas/availability.py`](#schemasavailabilitypy) · [`schemas/challenge.py`](#schemaschallengepy) · [`schemas/chat.py`](#schemaschatpy) · [`schemas/court.py`](#schemascourtpy) · [`schemas/facility_block.py`](#schemasfacility_blockpy) · [`schemas/favorite.py`](#schemasfavoritepy) · [`schemas/join_request.py`](#schemasjoin_requestpy) · [`schemas/notification.py`](#schemasnotificationpy) · [`schemas/payment.py`](#schemaspaymentpy) · [`schemas/push.py`](#schemaspushpy) · [`schemas/rating.py`](#schemasratingpy) · [`schemas/reservation.py`](#schemasreservationpy) · [`schemas/reservation_guest.py`](#schemasreservation_guestpy) · [`schemas/review.py`](#schemasreviewpy) · [`schemas/social.py`](#schemassocialpy) · [`schemas/stats.py`](#schemasstatspy) · [`schemas/team.py`](#schemasteampy) · [`schemas/time_of_day.py`](#schemastime_of_daypy) · [`schemas/venue.py`](#schemasvenuepy) · [`schemas/waitlist.py`](#schemaswaitlistpy)


### `schemas/__init__.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/__init__.py)


Pydantic request/response schemas for the HTTP API, one module per feature area.

`*Create`/`*Update` classes validate request bodies (shape and per-field limits only — business rules live in the services, BR-xx); `*Out` classes are response models, most built straight from ORM rows via `from_attributes`.



### `schemas/achievement.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/achievement.py)


Response schema for achievements (badges defined in `achievements.py`).


- **[`class AchievementOut(BaseModel)`](../../backend/src/reservations/schemas/achievement.py#L8)**


  One achievement as shown to a player, locked or unlocked.

  `key` identifies the definition in `achievements.py`; `earned_at` is when the caller unlocked it, or None when they haven't (and on the public catalogue, which isn't per-player).


  - [`def unlocked(self) -> bool`](../../backend/src/reservations/schemas/achievement.py#L24)


    True once the achievement has been earned (`earned_at` is set); serialized as a field.



### `schemas/activity.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/activity.py)


Response schema for the activity feed (`GET /activity/feed`).


- **[`class ActivityEventOut(BaseModel)`](../../backend/src/reservations/schemas/activity.py#L11)**


  One activity-feed item: who did what, and when.

  `type` is a free-form event name chosen by the emitting module (see `activity.py` and `models/activity_event.py`); `payload` holds that event's details as given to `emit_activity`.



### `schemas/admin.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/admin.py)


Request/response schemas for the back-office endpoints in `api/admin.py`.


- **[`class UserAdminOut(UserOut)`](../../backend/src/reservations/schemas/admin.py#L14)**


  A user as listed in the admin user table.

  Adds the account's creation time, its count of reservations in a blocking state (BR-02 — what the BR-07 active limit counts) and its all-time NO_SHOW count.


- **[`class UserRoleUpdate(BaseModel)`](../../backend/src/reservations/schemas/admin.py#L27)**


  Body of `PATCH /admin/users/{id}/role` — the new role.

  Who may grant which role is decided in the route handler, not here.


- **[`class CourtPopularity(BaseModel)`](../../backend/src/reservations/schemas/admin.py#L36)**


  One entry of the dashboard's most-booked courts: the court and how many real bookings it has had.


- **[`class HourlyDemand(BaseModel)`](../../backend/src/reservations/schemas/admin.py#L44)**


  Number of real bookings starting in one venue-local hour of the day (0–23).


- **[`class AdminStats(BaseModel)`](../../backend/src/reservations/schemas/admin.py#L51)**


  Dashboard figures returned by `GET /admin/stats`.

  Reservation and court figures are scoped to the caller's venues (ADR-008); `total_users` is global. `status_breakdown` maps each status name to its count; `reservations_in_window` counts bookings created in the last `window_days` days; `no_show_rate` is NO_SHOW / (COMPLETED + NO_SHOW), rounded to 3 places.


- **[`class AuditLogOut(BaseModel)`](../../backend/src/reservations/schemas/admin.py#L72)**


  One audit-log entry (ADR-007): who changed which row, how, and what changed.

  `entity_type` is the table name; `actor` is None for changes by the background worker, the seed, or an anonymous request (registration); `changes` holds the recorded field values written by `audit.py`.



### `schemas/auth.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/auth.py)


Request/response schemas for registration, login and the caller's own account.


- **[`class RegisterRequest(BaseModel)`](../../backend/src/reservations/schemas/auth.py#L11)**


  Body of `POST /auth/register`.

  The password cap mirrors bcrypt's 72-byte input limit (ADR-003): at most 72 characters *and* 72 UTF-8 bytes, so non-ASCII passwords get a 422 instead of a bcrypt error; the email must be well-formed.


  - [`def _password_fits_bcrypt(cls, value: str) -> str`](../../backend/src/reservations/schemas/auth.py#L25)


    Reject a password longer than BCRYPT_MAX_BYTES once UTF-8 encoded.


- **[`class LoginRequest(BaseModel)`](../../backend/src/reservations/schemas/auth.py#L34)**


  Body of `POST /auth/login` — email and password, checked against the stored bcrypt hash.


- **[`class UserOut(BaseModel)`](../../backend/src/reservations/schemas/auth.py#L42)**


  Public representation of a user account — never includes the password hash.

  Nested in most responses that name a person (booker, sender, reviewer…).


- **[`class UserUpdate(BaseModel)`](../../backend/src/reservations/schemas/auth.py#L57)**


  Body of `PATCH /auth/me` — the caller's new display name.


- **[`class TokenResponse(BaseModel)`](../../backend/src/reservations/schemas/auth.py#L63)**


  Successful login/registration: a JWT bearer token (ADR-003) and the user.

  The client sends `access_token` as `Authorization: Bearer <token>`.


- **[`class CalendarTokenOut(BaseModel)`](../../backend/src/reservations/schemas/auth.py#L74)**


  A freshly issued personal calendar-feed token.

  Used in the URL of the caller's `calendar.ics` subscription; issuing a new one replaces (and so revokes) the previous token.



### `schemas/availability.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/availability.py)


Response and query schemas for court availability: the day view (outside the spec baseline) and the OP-02 interval check (REQ-03).


- **[`class BusySlot(BaseModel)`](../../backend/src/reservations/schemas/availability.py#L14)**


  One interval on a day's availability grid during which the court is taken.

  `source` says why: a reservation in a blocking state (BR-02, with its `status`) or a facility block (BR-08, with the manager's `reason`).


- **[`class CourtAvailability(BaseModel)`](../../backend/src/reservations/schemas/availability.py#L31)**


  A court's availability for one venue-local day (`GET /courts/{id}/availability`).

  `opens_at`/`closes_at` are that weekday's opening hours from the venue (ADR-009, BR-04); `closed` is True when the venue is closed that day. `busy` lists the taken intervals; everything else inside the opening hours is free.


- **[`class AvailabilityCheckQuery(BaseModel)`](../../backend/src/reservations/schemas/availability.py#L50)**


  Query string of GET /courts/{id}/availability/check — the interval must be a valid slot (BR-01, BR-04).


  - [`def validate_interval(self) -> 'AvailabilityCheckQuery'`](../../backend/src/reservations/schemas/availability.py#L58)


    Reject an interval that isn't a valid slot shape (BR-01, BR-04).

    Raises ValueError, answered as 422, via `validate_slot_shape`; opening hours are checked later against the venue.


- **[`class AvailabilityVerdict(BaseModel)`](../../backend/src/reservations/schemas/availability.py#L68)**


  Answer to "is this exact interval free?" (OP-02, REQ-03).

  `reason` is set only when `available` is False and names the cause: an overlapping blocking reservation or a facility block. A verdict changes no state.



### `schemas/challenge.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/challenge.py)


Request/response schemas for time-boxed player challenges.


- **[`class ChallengeCreate(BaseModel)`](../../backend/src/reservations/schemas/challenge.py#L11)**


  Body of `POST /challenges` (venue manager or admin).

  `metric` is what counts towards the goal, `target` how many are needed, and `sport_type` optionally restricts it to one sport. The window must end after it starts.


  - [`def _check_window(self) -> 'ChallengeCreate'`](../../backend/src/reservations/schemas/challenge.py#L28)


    Reject a challenge whose `ends_at` is not after `starts_at` (422).


- **[`class ChallengeOut(BaseModel)`](../../backend/src/reservations/schemas/challenge.py#L35)**


  A challenge as listed to every player, with how many players have completed it so far.


- **[`class ChallengeProgressOut(ChallengeOut)`](../../backend/src/reservations/schemas/challenge.py#L57)**


  A challenge plus the caller's own progress (`GET /challenges/mine`).

  `progress` is the caller's current count for the metric, `completed` and `completed_at` whether and when they reached the target.



### `schemas/chat.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/chat.py)


Request/response schemas for chat conversations, messages and reactions (ADR-004).


- **[`class MessageCreate(BaseModel)`](../../backend/src/reservations/schemas/chat.py#L12)**


  Body of a new chat message: 1–1000 characters of text.


- **[`class ReactionToggle(BaseModel)`](../../backend/src/reservations/schemas/chat.py#L18)**


  Body of the reaction toggle: the emoji to add or remove on a message.

  Only the emoji in `ALLOWED_REACTION_EMOJI` are accepted; that check is in the route handler.


- **[`class MessageReactionSummary(BaseModel)`](../../backend/src/reservations/schemas/chat.py#L29)**


  One emoji's reactions on a message: how many, and whether the caller is among them.


- **[`class MessageOut(BaseModel)`](../../backend/src/reservations/schemas/chat.py#L38)**


  One chat message as delivered over REST and the WebSocket.

  `deleted_at` marks a soft-deleted message (its content is cleared); `image_url` is set for an image attachment; `reactions` is aggregated per emoji.


- **[`class ConversationOut(BaseModel)`](../../backend/src/reservations/schemas/chat.py#L60)**


  A conversation in the caller's inbox — DM, reservation chat or team chat.

  Carries its participants, the newest message (None for an empty conversation) and how many messages the caller hasn't read yet.



### `schemas/court.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/court.py)


Request/response schemas for courts, their gallery images and pricing (ADR-008, ADR-009).


- **[`class CourtImageOut(BaseModel)`](../../backend/src/reservations/schemas/court.py#L13)**


  One gallery photo of a court; `position` orders the gallery.


- **[`class CourtOut(BaseModel)`](../../backend/src/reservations/schemas/court.py#L23)**


  A court as shown to players and managers.

  `requires_approval` marks an approval-required court (BR-11). `price_per_hour` is the base rate used outside every price rule; None when the court publishes no price. `active` False means the court can't be booked or confirmed (the "court active" guard of BR-09).


- **[`class CourtCreate(BaseModel)`](../../backend/src/reservations/schemas/court.py#L55)**


  Body of `POST /courts` (venue manager or admin).

  `venue_id` may be omitted only when the caller's choice is unambiguous — see the field comment (ADR-008).


- **[`class CourtUpdate(BaseModel)`](../../backend/src/reservations/schemas/court.py#L75)**


  Body of `PATCH /courts/{id}` — every field optional; only fields sent change.

  Switching `requires_approval` on is grandfathered: it affects only future Confirms (BR-11, D-19).


- **[`class PriceRuleIn(BaseModel)`](../../backend/src/reservations/schemas/court.py#L93)**


  An hourly rate for one weekday between two venue-local times; outside every rule the court's `price_per_hour` applies.


  - [`def starts_before_it_ends(self) -> 'PriceRuleIn'`](../../backend/src/reservations/schemas/court.py#L105)


    Reject a rule whose `starts_at` is not before its `ends_at` (422).


- **[`class PriceRulesUpdate(BaseModel)`](../../backend/src/reservations/schemas/court.py#L112)**


  Body of `PUT /courts/{id}/price-rules` — the court's complete new rule set, replacing the old one (ADR-009).


- **[`class PriceQuote(BaseModel)`](../../backend/src/reservations/schemas/court.py#L119)**


  The price of one interval on a court (`GET /courts/{id}/quote`).

  Computed from the court's price rules and base rate as of now (ADR-009).



### `schemas/facility_block.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/facility_block.py)


Request/response schemas for facility blocks (BR-08).


- **[`class FacilityBlockCreate(BaseModel)`](../../backend/src/reservations/schemas/facility_block.py#L11)**


  Body of `POST /facility-blocks` — close a court for an interval (BR-08).

  Both times must carry a UTC offset (BR-01) and the interval must be non-empty. `weeks` (2–26) repeats the block weekly; leave it out for a one-off block.


  - [`def start_time_must_be_aware(cls, value: datetime) -> datetime`](../../backend/src/reservations/schemas/facility_block.py#L29)


    Reject a `start_time` without a UTC offset (BR-01), answered as 422.


  - [`def end_time_after_start(cls, end_time: datetime, info) -> datetime`](../../backend/src/reservations/schemas/facility_block.py#L37)


    Reject an `end_time` without a UTC offset or not after `start_time` (BR-01), answered as 422.

    The ordering check is skipped when `start_time` itself failed validation.


- **[`class FacilityBlockOut(BaseModel)`](../../backend/src/reservations/schemas/facility_block.py#L51)**


  A facility block as listed to everyone.

  `series_id` is shared by every occurrence of a weekly block and is None for a one-off block.



### `schemas/favorite.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/favorite.py)


Response schema for a favourite court.


- **[`class FavoriteOut(BaseModel)`](../../backend/src/reservations/schemas/favorite.py#L8)**


  A court the caller has marked as a favourite.

  Currently unused: `GET /favorites/mine` returns plain `CourtOut` items.



### `schemas/join_request.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/join_request.py)


Request/response schemas for requests to join another player's open game.


- **[`class JoinRequestCreate(BaseModel)`](../../backend/src/reservations/schemas/join_request.py#L12)**


  Body of a request to join a reservation that is open to join, with an optional short note to the booker.


- **[`class JoinRequestOut(BaseModel)`](../../backend/src/reservations/schemas/join_request.py#L19)**


  A join request as the reservation's booker sees it: who asked, with what note, and its status.


- **[`class JoinRequestReservationOut(JoinRequestOut)`](../../backend/src/reservations/schemas/join_request.py#L32)**


  Same as JoinRequestOut, plus which reservation it's for — used on the requester's own "my join requests" listing.



### `schemas/notification.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/notification.py)


Response and request schemas for in-app notifications and their preferences.


- **[`class NotificationOut(BaseModel)`](../../backend/src/reservations/schemas/notification.py#L11)**


  One in-app notification; `read_at` is None until the user marks it read.


- **[`class NotificationPreferencesOut(BaseModel)`](../../backend/src/reservations/schemas/notification.py#L24)**


  The notification types the user has muted; `notify` creates no notification (and no push) of those types.


- **[`class NotificationPreferencesUpdate(BaseModel)`](../../backend/src/reservations/schemas/notification.py#L31)**


  Body of `PUT /notifications/preferences` — the complete new list of muted types, replacing the old one.



### `schemas/payment.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/payment.py)


Request/response schemas for reservation payments and refunds (ADR-010).


- **[`class PaymentCreate(BaseModel)`](../../backend/src/reservations/schemas/payment.py#L13)**


  Body of an online payment for a reservation (ADR-010).

  The amount isn't sent: the reservation's quoted `price_total` is charged.


- **[`class PaymentOut(BaseModel)`](../../backend/src/reservations/schemas/payment.py#L24)**


  One payment of a reservation, online or cash (ADR-010).

  `status` follows the payment's own lifecycle (PENDING, PAID, FAILED, the refund states); `failure_reason` is set for a declined charge; `paid_at` and `refunded_at` record when money moved.


- **[`class PaymentReservationOut(BaseModel)`](../../backend/src/reservations/schemas/payment.py#L47)**


  Just enough of the reservation to recognise it in a payments list.


- **[`class PaymentAdminOut(PaymentOut)`](../../backend/src/reservations/schemas/payment.py#L60)**


  A payment as listed to venue managers: the payment, its reservation, and how many automatic refund attempts the worker has made so far.



### `schemas/push.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/push.py)


Request/response schemas for Web Push subscriptions (ADR-005).


- **[`class PushSubscriptionCreate(BaseModel)`](../../backend/src/reservations/schemas/push.py#L6)**


  Matches the shape of a browser PushSubscription's own .toJSON(), flattened — the frontend reads `endpoint`/`keys.p256dh`/`keys.auth` straight off that object.


- **[`class VapidPublicKeyOut(BaseModel)`](../../backend/src/reservations/schemas/push.py#L16)**


  The server's VAPID public key, which the browser needs to create a push subscription.



### `schemas/rating.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/rating.py)


Request/response schemas for match results and per-sport Elo skill ratings (`ratings.py`).


- **[`class MatchResultCreate(BaseModel)`](../../backend/src/reservations/schemas/rating.py#L13)**


  Body of a match-result report for a 1-on-1 reservation.

  `winner_user_id` is the booker or the single guest; None records a draw.


- **[`class MatchResultOut(BaseModel)`](../../backend/src/reservations/schemas/rating.py#L23)**


  A reported match result: which reservation, who reported it, and the winner (None for a draw).


- **[`class SkillRatingOut(BaseModel)`](../../backend/src/reservations/schemas/rating.py#L36)**


  A player's Elo rating in one sport and how many rated matches it is based on.


- **[`class RatingLeaderboardEntry(BaseModel)`](../../backend/src/reservations/schemas/rating.py#L46)**


  One row of a sport's rating leaderboard, highest rating first.

  `rank` is the 1-based position in that order.



### `schemas/reservation.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/reservation.py)


Request/response schemas for reservations, plus the slot-shape check shared by every endpoint that accepts an interval (BR-01, BR-04).


- **[`def validate_slot_shape(start_time: datetime, end_time: datetime) -> None`](../../backend/src/reservations/schemas/reservation.py#L32)**


  Check that `[start_time, end_time)` is a bookable slot shape (BR-01, BR-04).

  Both ends must carry a UTC offset, the interval must be non-empty and last one of `ALLOWED_DURATIONS_MINUTES` (60, 90 or 120 minutes), and it must start on :00 or :30 in venue-local time (Europe/Prague — known pitfall #1). Shared by new bookings, reschedules, recurring-series occurrences and the availability check. Opening hours need the court's venue, so they're checked against the database in `booking_validation.check_within_opening_hours`.

  **Raises:** ValueError: on the first violated rule; inside a schema validator; Pydantic turns it into a 422.


- **[`class ReservationCreate(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L61)**


  Body of `POST /reservations` (OP-01 Create) — court and interval.

  Only the slot shape is validated here (BR-01, BR-04); the booking window, opening hours, per-user limits and overlap are checked by the service.


  - [`def start_time_must_be_aware(cls, value: datetime) -> datetime`](../../backend/src/reservations/schemas/reservation.py#L74)


    Reject a `start_time` without a UTC offset (BR-01), answered as 422.


  - [`def validate_slot(cls, end_time: datetime, info: ValidationInfo) -> datetime`](../../backend/src/reservations/schemas/reservation.py#L82)


    Validate the whole interval's shape once `end_time` is known (BR-01, BR-04).

    Skipped when `start_time` itself failed validation.


- **[`class ReservationOpenUpdate(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L94)**


  Body of `PATCH /reservations/{id}/open` — whether other players may ask to join this game, and an optional note shown to them.


- **[`class ReservationReschedule(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L103)**


  Body of `PATCH /reservations/{id}/reschedule` — the new interval.

  Validated for slot shape like a new booking (BR-01, BR-04).


  - [`def start_time_must_be_aware(cls, value: datetime) -> datetime`](../../backend/src/reservations/schemas/reservation.py#L114)


    Reject a `start_time` without a UTC offset (BR-01), answered as 422.


  - [`def validate_slot(cls, end_time: datetime, info: ValidationInfo) -> datetime`](../../backend/src/reservations/schemas/reservation.py#L122)


    Validate the whole interval's shape once `end_time` is known (BR-01, BR-04).

    Skipped when `start_time` itself failed validation.


- **[`class ReservationSeriesCreate(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L134)**


  Body of `POST /reservations/series` — the same slot every week for `weeks` (2–26) weeks, starting with the given interval.


  - [`def start_time_must_be_aware(cls, value: datetime) -> datetime`](../../backend/src/reservations/schemas/reservation.py#L146)


    Reject a `start_time` without a UTC offset (BR-01), answered as 422.


  - [`def validate_slot(cls, end_time: datetime, info: ValidationInfo) -> datetime`](../../backend/src/reservations/schemas/reservation.py#L154)


    Validate the first occurrence's shape once `end_time` is known.

    Same checks as a single booking (BR-01, BR-04); the other weeks repeat this interval.

    Skipped when `start_time` itself failed validation.


- **[`class ReservationOut(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L169)**


  A reservation as its owner sees it.

  `hold_expires_at` is set while it is a PENDING hold (BR-06), `approval_expires_at` while it is PENDING_APPROVAL (BR-12); `series_id` links the occurrences of a weekly series.


- **[`class ReservationAdminOut(ReservationOut)`](../../backend/src/reservations/schemas/reservation.py#L197)**


  Same as ReservationOut, plus who booked it — for venue-manager views only.


- **[`class OpenGameOut(ReservationOut)`](../../backend/src/reservations/schemas/reservation.py#L204)**


  A reservation browsed via GET /reservations/open — includes the booker (so you know who you'd be playing with) and remaining capacity.


- **[`class ReservationSplitParticipant(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L212)**


  One participant's even share of a reservation's quoted price.


- **[`class ReservationSplit(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L219)**


  A cost-split calculation for a reservation — nothing is charged.

  Divides the price quoted at booking time (`price_total`, ADR-009) evenly between the booker and their guests; `total_cost` and `per_person` are None when the court published no price.


- **[`class ReservationEventOut(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L235)**


  One entry of a reservation's history (`GET /reservations/{id}/history`).

  `actor` is the user who caused it, None for the system (e.g. hold or approval expiry).


- **[`class ReservationSeriesOut(BaseModel)`](../../backend/src/reservations/schemas/reservation.py#L252)**


  Result of booking a weekly series.

  `booked` holds the occurrences that were created; `failed_weeks` lists the 1-based week numbers that couldn't be booked (e.g. the slot was taken), so a series can succeed partially.



### `schemas/reservation_guest.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/reservation_guest.py)


Request/response schemas for guests the booker adds to a reservation.


- **[`class GuestInvite(BaseModel)`](../../backend/src/reservations/schemas/reservation_guest.py#L11)**


  Body of `POST /reservations/{id}/guests` — whom to add.

  Exactly one of `email` or `user_id` must be given.


  - [`def exactly_one_target(self) -> 'GuestInvite'`](../../backend/src/reservations/schemas/reservation_guest.py#L24)


    Reject a body that gives both or neither of `email` and `user_id` (422).


- **[`class ReservationGuestOut(BaseModel)`](../../backend/src/reservations/schemas/reservation_guest.py#L31)**


  A guest on a reservation and when they were added.



### `schemas/review.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/review.py)


Request/response schemas for court reviews, manager replies, photos and comments.


- **[`class ReviewCreate(BaseModel)`](../../backend/src/reservations/schemas/review.py#L11)**


  Body of `POST /reviews` — a 1–5 star rating of a court, tied to one of the caller's own COMPLETED reservations, with an optional comment.


- **[`class ReviewReplyCreate(BaseModel)`](../../backend/src/reservations/schemas/review.py#L21)**


  Body of a venue manager's public reply to a review.


- **[`class ReviewImageOut(BaseModel)`](../../backend/src/reservations/schemas/review.py#L27)**


  One photo attached to a review.


- **[`class ReviewCommentCreate(BaseModel)`](../../backend/src/reservations/schemas/review.py#L36)**


  Body of a comment on a review: 1–500 characters.


- **[`class ReviewCommentOut(BaseModel)`](../../backend/src/reservations/schemas/review.py#L42)**


  One comment on a review: author, text and when it was posted.


- **[`class ReviewOut(BaseModel)`](../../backend/src/reservations/schemas/review.py#L53)**


  A review of a court, with the author and any manager reply.

  `helpful_count`, `voted_helpful_by_me`, `images` and `comment_count` are filled in by the list endpoints; elsewhere they keep their defaults.



### `schemas/social.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/social.py)


Response and request schemas for player search, profiles and follows.


- **[`class PlayerSearchResult(BaseModel)`](../../backend/src/reservations/schemas/social.py#L15)**


  A player as found by `GET /users/search` — just enough to show and pick them.


- **[`class RecentMatchOut(BaseModel)`](../../backend/src/reservations/schemas/social.py#L23)**


  One recently completed reservation on a player's profile, with the opponent and result when it was a 1-on-1 game.


- **[`class PlayerProfileStats(BaseModel)`](../../backend/src/reservations/schemas/social.py#L38)**


  The statistics part of a player profile: play counts, weekly streak, achievements, ratings and recent matches.


- **[`class PlayerProfileOut(BaseModel)`](../../backend/src/reservations/schemas/social.py#L51)**


  A player's profile as the caller may see it (`GET /users/{id}/profile`).

  `stats` and the bio are withheld (None) when the profile is private and the caller is neither its owner nor an admin; name, avatar and follow counts are always shown.


- **[`class FollowerOut(BaseModel)`](../../backend/src/reservations/schemas/social.py#L72)**


  A user in a followers/following list and when the follow started.


- **[`class ProfileUpdate(BaseModel)`](../../backend/src/reservations/schemas/social.py#L79)**


  Body of `PUT /users/me/profile` — the caller's bio and whether their profile is public.



### `schemas/stats.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/stats.py)


Response schemas for player statistics, leaderboards and court utilization.


- **[`class PlayerStats(BaseModel)`](../../backend/src/reservations/schemas/stats.py#L10)**


  The caller's own play statistics (`GET /stats/me`), counted over COMPLETED reservations, plus how many achievements they have unlocked out of all.


- **[`class LeaderboardEntry(BaseModel)`](../../backend/src/reservations/schemas/stats.py#L24)**


  One row of the activity leaderboard, ranked by number of COMPLETED reservations; `rank` starts at 1.


- **[`class TeammateOut(BaseModel)`](../../backend/src/reservations/schemas/stats.py#L34)**


  A player the caller often plays with, and how many games they have shared.


- **[`class CourtUtilizationCell(BaseModel)`](../../backend/src/reservations/schemas/stats.py#L41)**


  One weekday × venue-local hour cell of a court's utilization heatmap.

  `possible_count` is how many times that hour was open in the analysed window, `booked_count` how many reservation-hours fell in it.


  - [`def occupancy(self) -> float`](../../backend/src/reservations/schemas/stats.py#L55)


    Booked share of the possible slots, rounded to 3 places; 0 when the hour was never open.


- **[`class CourtUtilization(BaseModel)`](../../backend/src/reservations/schemas/stats.py#L65)**


  A court's utilization heatmap over the last `days_analyzed` days.

  Returned by `GET /admin/courts/{id}/utilization`.



### `schemas/team.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/team.py)


Request/response schemas for teams, their members and join requests.


- **[`class TeamCreate(BaseModel)`](../../backend/src/reservations/schemas/team.py#L12)**


  Body of `POST /teams` — the caller becomes the team's OWNER.


- **[`class TeamUpdate(BaseModel)`](../../backend/src/reservations/schemas/team.py#L20)**


  All fields optional (PATCH semantics, like CourtUpdate) — owner/ captain can edit name/sport/description, but is_public is owner-only, enforced in the route handler rather than here since it depends on the caller's role, not the payload shape.


- **[`class TeamMemberAdd(BaseModel)`](../../backend/src/reservations/schemas/team.py#L32)**


  Body of `POST /teams/{id}/members` — whom to add.

  Exactly one of `user_id` or `email` must be given.


  - [`def exactly_one_target(self) -> 'TeamMemberAdd'`](../../backend/src/reservations/schemas/team.py#L46)


    Reject a body that gives both or neither of `email` and `user_id` (422).


- **[`class TeamMemberRoleUpdate(BaseModel)`](../../backend/src/reservations/schemas/team.py#L53)**


  Body of the member-role change — the new role for a non-owner member.


- **[`class TeamMemberOut(BaseModel)`](../../backend/src/reservations/schemas/team.py#L62)**


  One team member: the user, their role in the team and when they joined.


- **[`class TeamOut(BaseModel)`](../../backend/src/reservations/schemas/team.py#L70)**


  A team as seen by one of its members, with the full roster.

  `my_role` is the caller's own role in the team.


- **[`class TeamSummaryOut(BaseModel)`](../../backend/src/reservations/schemas/team.py#L88)**


  The lightweight shape for GET /teams/discover — no roster, so browsing public teams doesn't expose their membership to a non-member the way TeamOut would.


- **[`class TeamJoinRequestOut(BaseModel)`](../../backend/src/reservations/schemas/team.py#L101)**


  A player's request to join a public team, and its status.



### `schemas/time_of_day.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/time_of_day.py)


Venue-local wall-clock times as "HH:MM" on the API, minutes in the database (ADR-009). Only :00 and :30 — slots start on the half hour (BR-04), so an opening time or a rate boundary in between could never be used.


- **[`def to_minute(value: str) -> int`](../../backend/src/reservations/schemas/time_of_day.py#L13)**


  Convert an "HH:MM" label to minutes since midnight ("24:00" -&gt; 1440).


- **[`def minute_label(minute: int) -> str`](../../backend/src/reservations/schemas/time_of_day.py#L19)**


  Render minutes since midnight as an "HH:MM" label; the inverse of `to_minute`.


- **[`def _check(value: str) -> str`](../../backend/src/reservations/schemas/time_of_day.py#L24)**


  `TimeOfDay`'s validator: accept only HH:MM on :00 or :30, from 00:00 to 24:00.

  Raises ValueError (a 422 in a request body) otherwise.



### `schemas/venue.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/venue.py)


Request/response schemas for venues, their managers and opening hours (ADR-008, ADR-009).


- **[`class VenueOut(BaseModel)`](../../backend/src/reservations/schemas/venue.py#L13)**


  A venue with its number of active courts; `active` False hides it from the public list.


- **[`class VenueCreate(BaseModel)`](../../backend/src/reservations/schemas/venue.py#L28)**


  Body of `POST /venues` (admin only); the name must be unique.


- **[`class VenueUpdate(BaseModel)`](../../backend/src/reservations/schemas/venue.py#L36)**


  Body of `PATCH /venues/{id}` — every field optional; only fields sent change.


- **[`class VenueManagerOut(BaseModel)`](../../backend/src/reservations/schemas/venue.py#L45)**


  A user assigned to manage a venue, and when the assignment was made.


- **[`class OpeningHoursDay(BaseModel)`](../../backend/src/reservations/schemas/venue.py#L54)**


  One open weekday. A weekday missing from the list is closed.


  - [`def opens_before_it_closes(self) -> 'OpeningHoursDay'`](../../backend/src/reservations/schemas/venue.py#L62)


    Reject a day whose `opens_at` is not before its `closes_at` (422).


- **[`class OpeningHoursUpdate(BaseModel)`](../../backend/src/reservations/schemas/venue.py#L69)**


  Body of `PUT /venues/{id}/opening-hours` — the whole new week (BR-04).

  At most one entry per weekday; a weekday left out is closed.


  - [`def one_entry_per_weekday(self) -> 'OpeningHoursUpdate'`](../../backend/src/reservations/schemas/venue.py#L78)


    Reject a week that lists the same weekday twice (422).



### `schemas/waitlist.py`

[Zdrojový soubor](../../backend/src/reservations/schemas/waitlist.py)


Request/response schemas for the slot waitlist.


- **[`class WaitlistJoin(BaseModel)`](../../backend/src/reservations/schemas/waitlist.py#L13)**


  Body of `POST /waitlist` — the exact taken slot to wait for.

  Matched exactly against court, start and end, so the interval must be a bookable slot shape like any reservation's (BR-01, BR-04; 422 otherwise).


  - [`def start_time_must_be_aware(cls, value: datetime) -> datetime`](../../backend/src/reservations/schemas/waitlist.py#L26)


    Reject a `start_time` without a UTC offset (BR-01), answered as 422.


  - [`def validate_slot(cls, end_time: datetime, info: ValidationInfo) -> datetime`](../../backend/src/reservations/schemas/waitlist.py#L34)


    Validate the whole interval's shape once `end_time` is known (BR-01, BR-04).

    Skipped when `start_time` itself failed validation.


- **[`class WaitlistEntryOut(BaseModel)`](../../backend/src/reservations/schemas/waitlist.py#L46)**


  A waitlist entry as its owner sees it.

  `offer_expires_at` is set while the entry is OFFERED: the deadline to accept before the slot goes to the next player.



## Migrace (prostředí Alembicu)


[`migrations/env.py`](#migrationsenvpy)


### `migrations/env.py`

[Zdrojový soubor](../../backend/src/reservations/migrations/env.py)


Alembic environment (ADR-006).

Runs either from the CLI (`uv run alembic ...`, URL from DATABASE_URL) or programmatically from `db.migrate()`, which hands over an open connection in `config.attributes["connection"]` so tests and the seed migrate exactly the engine they were given.


- **[`def _run(connection: Connection) -> None`](../../backend/src/reservations/migrations/env.py#L26)**


  Run the pending migrations on `connection` in one transaction.

  `compare_type`/`compare_server_default` make autogenerate (and the model-vs-migration drift test) notice column type and default changes.


- **[`def run_migrations_offline() -> None`](../../backend/src/reservations/migrations/env.py#L42)**


  Emit the migrations as SQL (`alembic upgrade --sql`) without connecting, using `settings.database_url` only to pick the dialect.


- **[`def run_migrations_online() -> None`](../../backend/src/reservations/migrations/env.py#L55)**


  Apply the migrations against a live database.

  Reuses the connection `db.migrate()` put in `config.attributes` when present (tests, seed); otherwise opens its own engine from the app settings and disposes it afterwards (the plain `alembic` CLI).

