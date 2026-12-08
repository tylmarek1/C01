# C01 Engineering Spike

**Variant:** A — Persistence · **Date:** 2026-09-14 · **Branch:** `c01-spike`

Question / unknown:
Can we save a Reservation to a real PostgreSQL database and load it back unchanged, including time-zone-aware slot times, the state enum and references to Court and User?
And can the database itself enforce the common rule, "CONFIRMED reservations of the same court must not overlap", even when many players confirm the same slot at the same time (our Q future pressure)? Or do we need application-level locking?

What we did:
- Modelled `Court`, `User` and `Reservation` in SQLAlchemy 2 (`backend/src/reservations/models/`), with states `DRAFT / CONFIRMED / CANCELLED` stored as a PostgreSQL enum and `start_time`/`end_time` as `timestamptz`.
- Added a PostgreSQL exclusion constraint (needs the `btree_gist` extension). It rejects two CONFIRMED rows for the same court whose half-open ranges `[start, end)` overlap.
- Started a real PostgreSQL 16 with `docker compose up -d --wait db` and ran `uv run pytest -v -s`. The tests are in `backend/tests/test_persistence_spike.py`:
  1. `test_reservation_roundtrip`: saves a CONFIRMED reservation for 18:00–19:30 Europe/Prague and reads it back in a new session. It checks id, court/user FK, status, and that the times are tz-aware and the same instant.
  2. `test_db_rejects_overlapping_confirmed`: 18:00–19:30 CONFIRMED, then 19:00–20:00 CONFIRMED on the same court must fail. An overlapping DRAFT and a back-to-back CONFIRMED (19:30–21:00) must be accepted.
  3. `test_concurrent_confirmations_only_one_wins`: 10 threads, each with its own DB connection, commit a CONFIRMED 18:00–19:00 on the same court at the same moment (synchronised with a `threading.Barrier`).

Observed result:
```
tests/test_health.py::test_health PASSED
tests/test_persistence_spike.py::test_reservation_roundtrip PASSED
tests/test_persistence_spike.py::test_db_rejects_overlapping_confirmed PASSED
tests/test_persistence_spike.py::test_concurrent_confirmations_only_one_wins
concurrent outcomes: ['ExclusionViolation' x9, 'ok' x1]
PASSED
======================== 4 passed, 2 warnings in 2.54s =========================
```
Constraint as created in the database (`pg_get_constraintdef`, PostgreSQL 16.15):
```
no_overlapping_confirmed_reservations | EXCLUDE USING gist (court_id WITH =, tstzrange(start_time, end_time, '[)'::text) WITH &&) WHERE ((status = 'CONFIRMED'::reservation_status))
reservation_time_order                | CHECK ((end_time > start_time))
```
- The round trip works. Times come back tz-aware (as UTC from PostgreSQL) and equal to the stored instant, so we must compare instants and not wall-clock strings.
- The overlapping CONFIRMED insert fails with `psycopg.errors.ExclusionViolation` (wrapped in SQLAlchemy `IntegrityError`). Overlapping DRAFT and back-to-back slots are accepted.
- Under 10 concurrent confirmations exactly **1 succeeded and 9 were rejected** by the database. No overlap got through, without any application-level locking.
- The 2 warnings are third-party deprecation notices (starlette/anyio in `TestClient`), unrelated to the spike.

Decision / what changes because of the result:
- **The common overlap rule is enforced in PostgreSQL by the exclusion constraint** (ADR-001). Application code may still pre-check availability for nicer error messages, but that check is never the only guard.
- The confirm endpoint (C02+) will catch `IntegrityError` with `ExclusionViolation` and map it to **HTTP 409 Conflict** ("slot already taken").
- We stay on **PostgreSQL for tests** (docker compose) and do not use SQLite, because SQLite has no exclusion constraints or `tstzrange`.
- Times are stored as `timestamptz` and handled as tz-aware `datetime` everywhere. The domain slot rule (07:00–22:00, :00/:30) will be evaluated in venue local time `Europe/Prague`.
- Next open point: the schema is created with `create_all`, so we need migrations (Alembic) before the first schema change. That ties into Release/Operation.

---

## Evidence C02: specifikace → běžící aplikace (specification → running application)

**Environment of the runs below:** PostgreSQL **16.15** (Homebrew, private cluster on port 55432 — Docker is not installed on the machine that produced this evidence, so `docker compose up -d db` was not used; the version is the one ADR-001 names), Python 3.12, `uv` 0.12.17, real background worker (not a test double). Every number below was produced in this session; nothing is copied from an earlier run.

### Přijatá baseline (accepted baseline)
| Baseline | Document | Status |
|---|---|---|
| **v0.1** — Create, Check Availability, Confirm, Cancel | [`specification-v0.1.md`](specification-v0.1.md) (frozen) | **Prepared for team approval** — the approval tick-boxes in its §11 are for the team; nothing here claims they were ticked |
| **v0.2** — v0.1 + approval process (Approve, Reject, expiry) | [`specification.md`](specification.md) *(Correction 2026-12-08: `specification.md` is now v0.4; v0.2 is frozen as [`specification-v0.2.md`](specification-v0.2.md).)* | Prepared for team approval, same rule |

Both went through the nine-question acceptance review (§6 of each), the consistency review (§7), and carry an explicit decision register (D-01…D-20), assumptions (A-01…A-06) and unknowns.

### Předvedené základní operace (operations demonstrated)
All four operations run against the live API, each with a success case and a negative/boundary case (v0.1 run, executed again on top of the v0.2 code to prove nothing regressed — 20 of 20 checks as expected; a first run of the same script on the v0.1 code gave the same result):

```
# day under test: 2026-09-26 (Europe/Prague), court: Badminton Court 2

## OP-02 Check Availability (before anything is booked)
OK VE-02.x   expected 200      got 200 {'available': True, 'reason': None}

## OP-01 Create Reservation
OK VE-01.1   expected 201      got 201 {'id': '…', 'status': 'PENDING', 'hold_expires_at': '…'}
OK VE-01.7   expected 409      got 409  detail='This slot is currently held or booked by someone else — …'
OK VE-01.7b  expected 201      got 201 {'status': 'PENDING'}
OK VE-01.2   expected 422      got 422  detail='Value error, end_time must be after start_time'
OK VE-01.4   expected 401      got 401  detail='Not authenticated'
OK VE-01.5   expected 422      got 422  detail='Value error, reservation must lie within opening hours 07:00-22:00'

## OP-02 Check Availability (after the hold)
OK VE-02.2   expected 200      got 200 {'available': False, 'reason': 'RESERVATION_OVERLAP'}
OK VE-02.1   expected 200      got 200 {'available': True, 'reason': None}
OK VE-02.6   expected 422      got 422  detail='Value error, reservation must be 60, 90 or 120 minutes long'
OK VE-02.6b  expected 404      got 404  detail='Court not found'

## OP-03 Confirm Reservation
OK VE-03.5   expected 403      got 403  detail='Not your reservation'
OK VE-03.1   expected 200      got 200 {'status': 'CONFIRMED', 'hold_expires_at': None}
OK VE-03.2   expected 409      got 409  detail='Cannot move a CONFIRMED reservation to CONFIRMED'
OK VE-03.3   expected 409      got 409  detail='This hold has expired — book the slot again'
   status of the expired hold right after the rejected confirm: PENDING  (blocked: True)
   after 16s the server's own worker swept it -> EXPIRED; interval available again: True

## OP-04 Cancel Reservation
OK VE-04.1   expected 200      got 200 {'status': 'CANCELLED'}
   interval free again after cancel: True
OK VE-04.5   expected 409      got 409  detail='Cannot cancel a CANCELLED reservation'
OK VE-04.6   expected 403      got 403  detail='Not your reservation'
OK VE-04.2   expected 200      got 200 {'status': 'CANCELLED'}
OK VE-04.3   expected 409      got 409  detail='This reservation has already started and can no longer be cancelled'
   the started reservation is still: CONFIRMED
```

### Skutečně provedené příklady ověření (verification examples actually run)
| Where | What | Result |
|---|---|---|
| `backend/tests/test_spec_baseline.py` | every VE-01…VE-04 of v0.1 (43 test cases, incl. 8-way concurrent Create, 20× Confirm‖Cancel race, boundary tests with an injected clock) | 43 passed |
| `backend/tests/test_approval_api.py` | every VE of the v0.2 additions (approve, reject, expiry, delay, no-bypass, races, drift guards; 37 test cases) | 37 passed |
| whole backend suite | the 96 pre-existing tests + the two files above | **176 passed** (real PostgreSQL 16.15) |
| mutation check | seven guards deliberately broken in a scratch copy (BR-11 guard, approval-decision flag, blocking-state set, waitlist bypass, row lock, reschedule guard, reschedule lock) | each broken guard made the intended test(s) fail |
| frontend | `npm run build` (`tsc -b` + Vite) and `npm run lint` | build passes; lint shows only warnings that were there before. **The UI was not exercised in a browser in this session.** |

The v0.2 flows were also run live, including the real worker expiring an undecided request (the request that was *not* past its deadline stayed `PENDING_APPROVAL` through the same cycles — the "delay" case):

```
# day under test: 2026-09-27 (Europe/Prague); approval-required court = Tennis Court 2, normal court = Badminton Court 2

## Normal court is unchanged (v0.1 behaviour)
OK VE-03.8b  expected 200  got 200 {'status': 'CONFIRMED'}

## OP-03 Confirm on an approval-required court = submission
OK VE-03.8   expected 200  got 200 {'status': 'PENDING_APPROVAL', 'hold_expires_at': None, 'approval_expires_at': '+24 h'}
   slot still blocked: True; another player asking for it: OK VE-01.7   expected 409  got 409  detail='This slot is currently held or booked by someone else — …'
   manager notifications now include 'Approval needed': True
OK VE-03.10  expected 409  got 409  detail="Only a venue manager's decision can do that"

## OP-05 Approve
OK VE-05.2   expected 403  got 403  detail='Venue manager access required'
OK VE-05.1   expected 200  got 200 {'status': 'CONFIRMED', 'approval_expires_at': None}
   slot after approval still blocked: True
OK VE-05.3   expected 409  got 409  detail='Cannot move a CONFIRMED reservation to CONFIRMED'
OK VE-05.7   expected 409  got 409  detail='This court requires approval — cancel this reservation and request the new time instead'

## OP-06 Reject
OK VE-06.2   expected 403  got 403  detail='Venue manager access required'
OK VE-06.1   expected 200  got 200 {'status': 'REJECTED'}
   slot released: True; player notified: True
OK VE-06.3   expected 409  got 409  detail='Cannot move a REJECTED reservation to REJECTED'
OK VE-06.5   expected 201  got 201 {'status': 'PENDING'}

## Cancel a request (OP-04)
OK VE-04.8   expected 200  got 200 {'status': 'CANCELLED'}
   slot released: True
OK VE-05.3b  expected 409  got 409  detail='Cannot move a CANCELLED reservation to CONFIRMED'

## Delay and expiry (REQ-10) — the server's own worker does the expiring
OK VE-05.4   expected 409  got 409  detail='This approval request has expired'
   right after: expiring request is still PENDING_APPROVAL (blocking: True)
   after 30s the worker swept it -> EXPIRED; slot released: True
   VE-07.2 the undecided request is untouched by the same cycles: PENDING_APPROVAL (blocking: True)
OK VE-07.1   expected 409  got 409  detail='Cannot move a EXPIRED reservation to CONFIRMED'
   audit trail of the expired request: ['CREATED', 'SUBMITTED', 'EXPIRED (Approval request expired undecided)']
```

### Nalezený nesoulad a způsob vyřešení (mismatches found, and which source was wrong)
The rule of the assignment — do not assume "the code is wrong" — was applied per mismatch. The tests of `test_spec_baseline.py` were written from the specification **before** the code was touched; **20 of 43 failed on the unmodified app** (13 because the availability verdict endpoint did not exist, 2 because the boundary logic could not be exercised with a clock, 5 because of genuine behaviour defects).

| # | Mismatch | Wrong source | Resolution |
|---|---|---|---|
| 1 | Project Frame / ADR-001 / the assignment's reference example: a non-blocking `DRAFT`, only `CONFIRMED` excluded. The app (deliberately) blocks with a 5-minute `PENDING` hold. | **Documents** — not the code | Decision D-01 written into the specification; ADR-001 amended; Project Frame and READMEs updated. No code change. Reference REQ-03/04 ("Confirm fails on overlap") rewritten: with D-01 Confirm cannot fail that way. |
| 2 | No interval verdict for Check Availability (only a day list of busy slots, ignoring facility blocks) | **Implementation gap** | `GET /courts/{id}/availability/check` added (VE-02.x). The day view remains a UI read model; its facility-block gap is recorded as G-01, not fixed here. |
| 3 | Confirm accepted a hold past its deadline (200 instead of 409) — VE-03.3 | **Implementation** | Guard in `lifecycle.py`. |
| 4 | Confirm accepted a deactivated court — VE-03.4 | **Implementation** | Same guard. |
| 5 | Cancel had no time boundary and allowed `CHECKED_IN`; the docs never defined a policy — VE-04.3 | **Specification was silent** → policy chosen (D-03), then implementation and UI aligned | `check_cancellable` (strictly before start; `PENDING`/`PENDING_APPROVAL`/`CONFIRMED`); the UI hides Cancel otherwise. |
| 6 | A naive `end_time` crashed with **HTTP 500** (`TypeError`), spec says 422 — VE-01.2b | **Implementation** | Validation in `validate_slot_shape`. |
| 7 | Concurrent Confirm and Cancel both returned 200 and the reservation ended `CONFIRMED` — a cancelled booking came back to life (lost update) — VE-03.6 | **Implementation** | Row lock (`SELECT … FOR UPDATE`) in the state-changing endpoints; the worker sweep skips locked rows. |
| 8 | v0.2, found by tracing every path to `CONFIRMED`: waitlist acceptance created `CONFIRMED` directly and reschedule moved an approved booking — both would bypass approval | **Design gap of the change**, found before implementing | BR-11 / REQ-11; guard inside the state machine; waitlist accept becomes `PENDING_APPROVAL`; reschedule refused for approved bookings (VE-05.7, VE-08.1, VE-08.2). |
| 9 | v0.2: the transition table alone would let the owner turn their own `PENDING_APPROVAL` into `CONFIRMED` via the ordinary Confirm endpoint | **Design gap**, closed while designing (a decision flag only Approve/Reject pass); not something a test found first | VE-03.10 verifies it. |
| 10 | v0.2: the calendar export silently mapped unknown statuses to `CONFIRMED`, so a request awaiting approval would have appeared as confirmed in the player's calendar | **Implementation** (found by sweeping every place that lists states) | Status map extended; test added. |
| 11 | Independent code review of the branch: the new approval notifications formatted the start time in the *server's* time zone instead of the venue's (known pitfall #1), and `reschedule` did not take the row lock the other state-changing endpoints do | **Implementation** (my own new code) | Notifications use `Europe/Prague`; reschedule locks the row (VE-05.7b, mutation-checked). Not changed, only noted: older notification texts use the same server-zone formatting, and waitlist acceptance does not check that the court is still active (both pre-date this work). |

### Shrnutí dopadu změny (change impact)
The change touched: BR-02/03/07/09/10 (extended), new BR-11/BR-12; REQ-04/06/07 changed, REQ-08…REQ-11 new; two new operations (Approve, Reject) for the *existing* Venue Manager actor; two new states (`PENDING_APPROVAL`, `REJECTED`); `EXPIRED` reused. Untouched: Create and Availability (their text), BR-01/04/05/06/08. New data: `courts.requires_approval`, `reservations.approval_expires_at`, three enum values ×2 → the dev database needs the drop/create/seed cycle. Full analysis, written before the specification: [`change-c02-impact.md`](change-c02-impact.md).

### Zbývající předpoklad / neznámá (remaining assumptions / unknowns)
- **Team approval of both baselines is still to be given** (tick-boxes in §11 of each specification).
  - *Update 2026-10-12:* given. The team approved v0.1, v0.2 and v0.3; see §11 of each specification.
- A-01 hold 5 min, A-05 approval window 24 h — product values without an external source, to be confirmed with the venue. A-06 no separation of duties.
- U-01 e-mail / external notification (Project Frame boundary) is not implemented; U-03 rejection reason text; U-04 re-approval instead of refusing to move an approved booking.
- G-01: the day-view availability ignores facility blocks (outside the baseline).
- Not verified: the UI in a browser; a run on the `docker compose` PostgreSQL (see the environment note).

### Architektonické drivery přenesené do C03 (architectural drivers carried into C03)
Details and code evidence in [`change-c02-impact.md`](change-c02-impact.md) §3. In short: **AD-1** a long-lived persisted time-bounded process (in-process 30 s polling worker, single-instance assumption); **AD-2** "which states block a court" is defined in four places (constraint, status tuple, availability, limits) — now only guarded by a drift test; **AD-3** row-level serialisation is load-bearing and lives in routers, not in one place; **AD-4** several doors to `CONFIRMED` (confirm, approve, waitlist accept); **AD-5** notifying a person who must act (in-app only, no delivery guarantees); **AD-6** authorisation beyond two roles.

### Commit / tag aplikace
Branch `feat/c02-spec-and-approval-flow` (merge commits keep these SHAs reachable). No tags — the repository has no tagging process (`versioning` skill); the SHAs identify the states:

| State | Commit |
|---|---|
| Baseline v0.1 specification | `4bb0239` |
| App conforming to v0.1 (5 fixes + verdict endpoint + 43 spec tests) | `76c99ba` |
| Change impact analysis (before any v0.2 edit) | `b5f1438` |
| Specification v0.2 | `b417cde` |
| App for v0.2 (backend + approval tests) | `a5345b5` |
| Frontend, docs and this evidence | the following commits of the same branch / pull request |

**Reproduce:**
```bash
docker compose up -d --wait db                      # or any PostgreSQL 16 with btree_gist
cd backend && uv sync
uv run pytest -v                                    # wipes the database it points at (see backend/CLAUDE.md)
uv run python -m reservations.seed                  # after the drop/create cycle for the new columns
uv run fastapi dev src/reservations/main.py         # Swagger at /docs; demo logins are printed by the seed
```
*(Correction 2026-12-08: since then the tests use their own `<db>_test` database (`backend/tests/conftest.py`, `_test_database_url`); the dev database is not wiped.)*

## C03 — Architecture Evidence

**Date:** 2026-10-05 · **Assignment:** `docs/course/C03.md` · **Full write-up:** `docs/architecture-and-decisions.md` § "C03 Part A" and § "C03 — Architecture"

Baseline: v0.2 (`docs/specification.md`). Scenario: OP-03 Confirm Reservation.

Part A: § "C03 Part A — AS-IS trace" (merged in PR #70). Runtime probe: while `notify()` was sending a Web Push during Confirm, a second DB session got `LockNotAvailable` on the reservation row and still saw `PENDING`, yet the API returned `200 CONFIRMED`. So the push was sent under the row lock, before commit.

Drivers: DR-1 lock scope / REQ-07 (AD-3); DR-2 notification after a business change, failure and retry (AD-5); DR-3 a single lifecycle decision owner (BR-09/11, AD-4); DR-4 long-lived approval state and time-driven transitions (BR-06/12, AD-1).

Decision question: where should the Web Push integration be isolated, and when (relative to the business transaction and its row lock) should a notification be delivered — what does a slow or failing push service mean for Confirm?

Alternatives: A — send after commit, synchronously, inside the request (no new state, no retry). B — transactional outbox (`push_deliveries`) + background dispatcher with retry.

Scenario walkthrough: Confirm on an approval-required court with a hanging push service and a concurrent Cancel (E3). Both alternatives keep state, BR-02/BR-11 and the in-app notification correct. A makes the Confirm response wait N managers × devices × 5 s and loses pushes on a crash or outage. B returns immediately and delivers at least once.

ADR: ADR-005 — chose B (`docs/architecture-and-decisions.md`).

Views (all Mermaid, all rendered with `@mermaid-js/mermaid-cli` without errors):
- domain class: C1
- context: G1
- static architecture: G2
- state ownership: G3 (table over the v0.2 statechart)
- runtime/deployment: G4
- design sequence: H1
- focused design class: H2

Cross-view issues found/resolved (I):
- R7/R8 (record vs. deliver a notification) had one owner → split into Inbox & Outbox and Push Delivery Integration.
- The dispatch loop had first been placed in the integration element → moved to the Scheduler (`worker.py` owns time-driven work).
- AS-IS `tick()` blocked the event loop → both loops now use `asyncio.to_thread`.
- R2: the API was defined as a requester and the Lifecycle as the decision owner (no code change; the guard is already authoritative).
- **Open:** waitlist accept creates `CONFIRMED`/`PENDING_APPROVAL` rows without going through the Lifecycle (`api/waitlist.py:115-122`). It is outside OP-03 and outside baseline §9, so it was not changed.

AS-IS → TO-BE delta (J): CHANGE for the push call site, the vendor SDK location, push failure handling and background loop execution. KEEP for the Confirm decision ownership, BR-02 (ADR-001) and the in-app row in the transaction. VERIFY for row-lock usage (passed) and "only Lifecycle changes status" (failed for waitlist accept, out of slice).

Implementation changes (`65aad78`):
- `models/push_delivery.py`: new outbox table.
- `notifications.py`: `notify()` only queues.
- `push_delivery.py`: dispatcher with retry/backoff; the only `pywebpush` import.
- `worker.py` / `main.py`: 5 s dispatch loop; both loops run via `asyncio.to_thread`.
- Tests: rewritten push tests plus `tests/test_architecture.py`.

Behaviour verification (PostgreSQL 16):
- `pytest tests/test_spec_baseline.py -k ve_03` → 9 passed (VE-03.1–03.7)
- `tests/test_approval_api.py` → 38 passed (VE-03.8–03.10, VE-05…)
- `-k "ve_03_6 or ve_01_9"` → 2 passed (concurrency)
- `tests/test_push_api.py` → 10 passed, including the commit-before-push boundary test and the retry → `FAILED` test
- full suite `uv run pytest` → **305 passed**
- Running app: Confirm `200 CONFIRMED` in 12 ms; within ~5 s the dispatcher attempted both queued pushes, recorded the (fake-key) error and scheduled a retry.

Architecture conformance rule + result: "only `push_delivery.py` may import `pywebpush`" — `backend/tests/test_architecture.py` (AST scan) → 2 passed. A mutation check (adding the import to `notifications.py`) made it fail as expected, and the change was reverted.

Remaining uncertainty / risk:
- Waitlist accept bypasses the Lifecycle (AD-4).
- Delivery is at least once (duplicate pushes are possible).
- `FAILED` deliveries are only visible in the database, and the outbox has no retention.
- Push latency is up to ~5 s.
- Single-process assumption for both loops (AD-1, ADR-004).
- The Part A spec gaps (mute, `ADMIN` as manager) are still open for the spec owners.
- C02 team sign-off of v0.2 is still open.
  - *Update 2026-10-12:* closed. The team approved v0.1, v0.2 and v0.3 (§11 of each specification).

Commit/tag: implementation `65aad78` and docs `38ef1a7` (branch `feat/c03-notification-outbox`), merged to `main` in PR #71 as merge commit `da3158d`. Tag **`c03-architecture`** points to `da3158d`.

### Follow-up 2026-10-08 — waitlist accept through the Lifecycle

This follow-up closes the first "Remaining uncertainty / risk" item above
("Waitlist accept bypasses the Lifecycle"). The rationale is in
`docs/architecture-and-decisions.md`, "Amendment (2026-10-08)".

- **Change:** `accept_waitlist_offer` creates a `PENDING` hold. It then
  calls `transition(…, CONFIRMED)` or `submit_for_approval`.
- **Behaviour verification:**
  - `test_accepted_offer_is_confirmed_through_the_lifecycle`: events are
    `CREATED` then `CONFIRMED`, and no hold deadline is left behind.
  - `test_offer_on_a_court_deactivated_meanwhile_cannot_be_accepted`:
    returns 409 and the offer stays `OFFERED`.
  - VE-08.1 (`PENDING_APPROVAL`, events `CREATED` then `SUBMITTED`) still
    passes.
  - Full suite: `uv run pytest` → **309 passed** (PostgreSQL 16).
- **Mutation check:** I put the old `api/waitlist.py` back temporarily.
  - The deactivated-court test failed, because the old code returned 200
    `CONFIRMED`.
  - The new architecture rule failed with
    `['api/waitlist.py:116 Reservation(status=...) not PENDING']`.
  - I then restored the fixed file.
- **Architecture conformance rule + result:** "only `lifecycle.transition()`
  changes a reservation's status".
  - Check: `backend/tests/test_architecture.py`
    `test_only_the_lifecycle_changes_reservation_status`, an AST scan,
    plus a self-test that the scan really detects a bypass.
  - Result: 4 passed.

## C05 DD Verification Evidence

**Date:** 2026-10-12 · **Assignment:** `docs/course/C05.md` · **Design:** `docs/architecture-and-decisions.md` § "C05 Detailed Design"

Unit: the Reservation Lifecycle (C03 G2, R2), `backend/src/reservations/lifecycle.py`.
Tests: `backend/tests/test_lifecycle.py`. Each test name starts with its DD id.

### Tests derived from DD

| DD element / decision | What must hold? | Test level | Test case |
|---|---|---|---|
| **DD-T1** interface contract: edge check before guards; `ALLOWED_TRANSITIONS` = BR-09 | For all 9 × 9 `(from, to)` pairs, an edge outside BR-09 is `ILLEGAL_TRANSITION` whatever the guards say, and an edge inside it never is. Absorbing states have no edges. Every `GUARDS` row is an allowed edge. | unit | `test_dd_t1_the_edge_table_is_checked_before_any_guard` (81 cases), `test_dd_t1_absorbing_states_and_the_guard_table_agree_with_br_09` |
| **DD-T2** algorithm branch: decision table for leaving a `PENDING` hold | All 8 combinations of hold lapsed × court active × requires approval give the tabled reason, with guard order hold → court → flag. From a live hold on an active court exactly one target is reachable. | unit | `test_dd_t2_confirm_decision_table` (8 cases) |
| **DD-T3** algorithm branch: `lapsed(d, now) = d < now` (BR-06, BR-12) | At `now = deadline` the hold/request is alive (act: yes, expire: `*_NOT_EXPIRED`). One microsecond later it is dead (act: `*_EXPIRED`, expire: yes). | unit | `test_dd_t3_a_deadline_is_alive_at_its_own_instant_and_dead_one_tick_later` (hold, approval) |
| **DD-T4** state transition guards out of `PENDING_APPROVAL` (BR-11, BR-12) | No decision → `DECISION_REQUIRED`, checked first. An expired request cannot be approved. An inactive court cannot be approved onto, but a request on it can still be rejected. *(Added 2026-11-02, C06 F1:)* a decision on a live `PENDING` hold → `NOT_AWAITING_APPROVAL`. | unit | `test_dd_t4_only_a_live_manager_decision_ends_an_approval_request` |
| **DD-T5** failure behaviour: `check_cancellable` (BR-03) | For every state: `PENDING`/`PENDING_APPROVAL`/`CONFIRMED` pass 1 µs before start and fail `ALREADY_STARTED` at start. Every other state fails `NOT_CANCELLABLE`. | unit | `test_dd_t5_cancel_policy_by_state_and_time` (9 cases) |
| **DD-T6** failure contract: `TransitionRejected` | It is an `HTTPException` with 409, it carries `reason`, and its `detail` is the wording the API already returned. | unit | `test_dd_t6_a_rejection_is_a_409_with_a_reason_and_the_api_wording` |
| **DD-T7** command postconditions, all-or-nothing | A refused `transition()` changes nothing and adds no event. A successful one sets the status, clears the right deadline and adds exactly one event of the mapped type with actor and note. | component (real session, PostgreSQL) | `test_dd_t7_transition_postconditions_and_all_or_nothing` |
| **DD-T8** collaboration Approval Workflow → Lifecycle | `submit_for_approval` on a court that doesn't require approval is refused by the Lifecycle's guard (`APPROVAL_NOT_REQUIRED`), with no deadline and no notifications. | component | `test_dd_t8_approval_workflow_cannot_submit_on_a_court_without_approval` |
| **DD-T9** concurrency precondition: the caller holds the row lock | Check-in racing Cancel on one `CONFIRMED` reservation, 20 rounds: exactly one gets 200 and the other 409, and the final state and the single event match the winner. | integration (HTTP, threads, PostgreSQL row locks) | `test_dd_t9_check_in_racing_cancel_has_exactly_one_winner` |

**DD-T2**
- **Selected level:** unit.
- **Why this level:** the decision is a pure function of three reservation and court attributes plus the clock (DD: `check_transition` has no side effects). A database would add nothing but setup time, and the whole table runs in milliseconds. The tests run on unsaved `Reservation`/`Court` objects with a fixed `now`. They pass with the test database URL pointed at a closed port, which shows they need no database.
- **What design decision does it verify?** The guard table `GUARDS` for the two `PENDING` exits and its order (hold → court → approval flag). Also that the new `PENDING → PENDING_APPROVAL` guard makes the two targets mutually exclusive (DR-3).

**DD-T7**
- **Selected level:** component.
- **Why this level:** the command's postconditions are about what it puts in the session (the event row, the deadline columns) and what a failing call leaves *out* of it. That needs a real `Session` and the real models. It still calls `transition()` directly instead of going through HTTP, so the API's own checks do not mask the unit.
- **What design decision does it verify?** "Check first, then mutate": a `TransitionRejected` is raised before any write. Also the effect rules: entering `PENDING_APPROVAL` clears the hold, and entering `CONFIRMED` clears the approval deadline, with one mapped event.

**DD-T9**
- **Selected level:** integration.
- **Why this level:** the property depends on PostgreSQL row locks and two real transactions interleaving. A unit test cannot show a missing lock.
- **What design decision does it verify?** That locking is the *caller's* precondition (the Lifecycle does not lock), and that every requester meets it.

### Unit/component tests executed

PostgreSQL 16, `cd backend`:

- `uv run pytest tests/test_lifecycle.py -k "t1 or t2 or t3 or t4 or t5 or t6"` → **103 passed in 0.69 s**.
- The same command with `TEST_DATABASE_URL=postgresql+psycopg://nobody:x@127.0.0.1:1/nowhere_test` (no database reachable) → **103 passed**.
- `uv run pytest tests/test_lifecycle.py tests/test_audit_log_api.py tests/test_payments_api.py tests/test_architecture.py` → **136 passed**. This includes DD-T7…T9 and the C03 architecture rules.
- **Mutation check for DD-T9:** I removed `lock=True` from `check_in_reservation` again and ran the test three times. It failed all three times in round 0, with `{'cancel': 200, 'check_in': 200}`. I then restored the lock.
- Full suite: `uv run pytest` → **487 passed** in 8 min 10 s.

### Design ↔ implementation mismatch

Planned DD vs. the code at the start (`main` at `49a7143`):

| DD decision | Implemented? (before) | Evidence | Action |
|---|---|---|---|
| Edge table = BR-09; edge check before guards | YES | `ALLOWED_TRANSITIONS`, unchanged; DD-T1 | keep |
| Guards as one ordered table, row for row BR-09's guard column | PARTLY: an `if` chain (`_check_guards`) covering 4 of the 6 guarded edges | old `lifecycle.py:87-142` | update code (`GUARDS`) |
| The Lifecycle guards the expiry edges (`deadline < now`) | **NO**: only the Scheduler's `WHERE … < now` query ensured it. `transition(…, EXPIRED)` on a live hold passed; two existing tests did exactly that | first full run after the change: those 2 failed, 485 passed | update code; both tests now ask for what is due (`test_audit_log_api.py` with a lapsed hold, `test_payments_api.py` at the worker's instant after the hold) |
| `PENDING → PENDING_APPROVAL` requires an approval court (BR-09 table) | **NO**: only the requesters' `if court.requires_approval` ensured it | DD-T8 | update code (`_approval_needed`) |
| A refusal carries a reason code | NO: `HTTPException(409, text)` | DD-T6 | update code (`Rejection`, `TransitionRejected`) |
| Decision instant injectable | PARTLY: `check_cancellable` had `now`, `_check_guards` read the wall clock | DD-T3 | update code; the worker passes its sweep instant |
| Refusal before any mutation; one event per change | YES | DD-T7 | keep (now tested directly) |
| Every requester holds the row lock (`transition()` precondition) | **PARTLY: check-in did not lock** | DD-T9 mutation run above | update code (`lock=True`, one line) |
| Approval deadline value owned by the Approval Workflow (C03 R5) | YES | `approval_service.submit_for_approval` | keep |
| Failure type independent of FastAPI | not adopted: the draft DD considered a framework-free exception plus a mapping in `main.py` | — | **update DD**: `TransitionRejected` subclasses `HTTPException`, the convention of `rules.py`/`booking_validation.py`; a second error mechanism for one module was not worth it |
| A hold ends when the reservation leaves `PENDING` (BR-06) | PARTLY: the column is cleared on entering `CONFIRMED`/`PENDING_APPROVAL` but kept on `CANCELLED`/`EXPIRED` | — | keep code, documented under "left to code": outside `PENDING` the value is history, not a hold in effect |

*(Correction 2026-12-08: "the convention of `rules.py`/`booking_validation.py`" is inexact. Only `booking_validation.py` raises `HTTPException`; `rules.py` only holds the rule constants, also at tag `c05-detailed-design`. The same wording in the DD row D3 has a correction note; in the `TransitionRejected` docstring in `lifecycle.py` it was corrected on 2026-12-08.)*
*(Correction 2026-12-08, to the note above: the `TransitionRejected` docstring in `lifecycle.py` was **not** corrected; at `v4.2.7` it still names `rules.py`. `v4.2.7` changed only the docstrings of `confirm_reservation`, `check_court_availability` and `lifecycle.transition`.)*

### Resolution

- **Code was wrong, fixed (4):**
  - Two BR-09 guards were enforced only by the requesters (expiry edges, submit on a normal court). The DD's decision that the Lifecycle owns *every* BR-09 guard (C03 DR-3) needed them inside the unit.
  - The check-in route broke `transition()`'s lock precondition, which allowed a real double outcome (the mutation run above).
  - There were no reason codes and no injectable clock.
- **DD was changed, not the code (1):** the error type. Matching the codebase convention outweighed framework independence for a module that only runs inside this one FastAPI process.
- **Docs were wrong (1):** `docs/capability-map.md` (2026-09-22) said every call site followed the lock convention. Check-in did not, and the row has been corrected.
- **No behaviour change for users:** same status codes and `detail` texts; every existing requester already met the two new guards.

### Remaining design risk

- **The lock precondition is still a convention.** A new requester without `lock=True` passes every unit test. Only a race test like DD-T9 catches it. Nothing in `transition()` can cheaply tell whether its own transaction holds the row lock.
- **Entering `PENDING_APPROVAL` and setting its deadline are two steps.** They happen in one transaction (Lifecycle, then Approval Workflow). A future requester that called `transition(…, PENDING_APPROVAL)` directly would leave a request with no deadline. The expiry sweep skips such a request, so it would block the court until a manager decides. Today the only path is `submit_for_approval`.
- **The reason code reaches the API caller only as `detail` text.** `backend/CLAUDE.md` keeps the plain-string error shape until the frontend can parse codes.
- **Check-in has no time window.** It is outside the baseline (§9); adding one is a product decision, not a DD one.
- **The blocking-state set is still defined in several places (AD-2).** Not reopened here.

### Commit/tag

Implementation, tests and design: commit `5b2411e` (branch `feat/c05-detailed-design`). Merged to `main` in [PR #91](https://github.com/tylmarek1/C01/pull/91). Tag **`c05-detailed-design`** points to that merge commit.

### Follow-up 2026-10-19 — DD-T1 checks the code against BR-09, not against itself

- **Found:** DD-T1 claimed "`ALLOWED_TRANSITIONS` = BR-09", but its
  expected values were read from `ALLOWED_TRANSITIONS` itself, so it could
  not catch a difference. There was one: the code allowed
  `CONFIRMED → COMPLETED`, which BR-09 and the §5.2 statechart don't have
  (a slot without a check-in ends `NO_SHOW`; only `CHECKED_IN` completes).
  No code path used the edge; the DD's fulfilment row had copied it.
- **Which source was wrong:** the code (and the DD row copied from it). The
  specification was right and stays unchanged.
- **Change:** the edge is removed from `lifecycle.py`. `backend/tests/test_lifecycle.py`
  now has `BR_09_EDGES` and `BR_09_GUARDED_EDGES`, written down from the
  specification's BR-09 table. DD-T1 uses them as the oracle for all
  9 × 9 pairs and checks `ALLOWED_TRANSITIONS` and `GUARDS` against them.
- **Mutation check:** with the old `lifecycle.py` restored, the new DD-T1
  fails (2 failed: the `CONFIRMED → COMPLETED` pair and the table equality); the
  old DD-T1 had passed on that code. With the fix: 82 passed (`-k t1`).

## C06 Internal Evidence Assessment

**Assignment:** `docs/course/C06.md` (owner part, § 11) and `docs/course/C07-C08.md`
(part "Dnes: C06 assessment findings → ověřené rozhodnutí").
**Assessed by:** team HAH, assessment dated 2026-10-25. **Disposition:** 2026-11-02, owner Adam Vrána for the team.

**Assessed baseline:** tag `v4.1.0` = `4a23dc1` (main, clean tree). Every
finding below was reproduced against that baseline before anything was changed.
**Fix / reporting baseline:** tag `v4.1.1` (this change, PR "fix: close the
two C06 findings"). Links old → new are per finding.

HAH's checklist: B1–B2, R1–R5, A1–A4, D1–D3, D5 = YES; Q1–Q3 = N/A (no C04
assignment, accepted by HAH as N/A); **D4 = PARTLY** (cause: F1). Three
candidates: F1 and F2 verified, F3 rejected by HAH itself.

### Verified findings

**F1 — Approve confirms a mere `PENDING` hold on a normal court**

- **Claim:** OP-05 (Approve) acts only on a `PENDING_APPROVAL` request.
  `docs/specification.md` OP-05 precondition "state = PENDING_APPROVAL",
  REQ-08, VE-05.3 ("approve a PENDING hold … → CONFLICT, state unchanged").
- **Expected:** `POST /reservations/{id}/approve` on a `PENDING` hold → 409, state unchanged, no event, no notification.
- **Observed (HAH):** on a court without `requires_approval` → 200,
  `CONFIRMED`, a `CONFIRMED` event noted "Approved", a "Reservation approved"
  notification. On an approval court `_no_approval_needed` refused it by accident.
- **Verify (ours, on `v4.1.0`):** `test_ve_05_3_approve_from_any_other_state_is_a_conflict`
  parametrised over both court kinds, run with `v4.1.0`'s
  `backend/src/reservations/lifecycle.py`: **1 failed, 5 passed**. The failing
  case is `[False-PENDING]` (normal court, `PENDING`), exactly HAH's case.
  Root cause: `approve_reservation()` passes `approval_decision=True`. The Lifecycle
  checked that flag only on the edges out of `PENDING_APPROVAL`. The `PENDING → CONFIRMED`
  guards (hold alive, court active, no approval needed) all pass on a normal court.
- **Which source was wrong:** the code. The specification (OP-05, VE-05.3) and C03 G3 ("`PENDING → CONFIRMED`
  is requested only by Confirm on a normal court") were right and stay unchanged.
  The VE-05.3 test was too narrow: it used only an approval court, so it
  could not see the gap. HAH's D4 PARTLY says the same about the DD tests.
- **Disposition:** VERIFIED FINDING → **ACCEPTED — change required.**
- **Action:** `check_transition()` now refuses a manager decision on any reservation that is not
  `PENDING_APPROVAL`: `Rejection.NOT_AWAITING_APPROVAL`, 409, before any guard
  and before any write. It lives in the Lifecycle, not only in the route,
  because the Lifecycle owns "may this transition happen" (C03 R2). So no
  future caller that passes `approval_decision=True` can repeat this. DD amendment:
  `docs/architecture-and-decisions.md` § "C05 Detailed Design", *Amendment (2026-11-02)*.
- **Closure evidence:** VE-05.3 now runs on both court kinds (6 cases, all
  passing). DD-T4 has a unit case: a live hold → `CONFIRMED` passes without a decision and is
  `NOT_AWAITING_APPROVAL` with one. DD-T3 no longer passes a decision to
  Confirm, which the new rule correctly refused. Full suite: see "Verification run" below.
  *(Correction 2026-12-08: VE-05.3 asserts the 409 and the unchanged state only. "No event, no
  notification" follows from the refusal before any write (`check_transition` runs first, and
  `approve_reservation` calls `notify` only after `transition` returns; all-or-nothing is DD-T7);
  it is not asserted in VE-05.3.)*

**F2 — the venue-local-time regression test was seasonal**

- **Claim:** BR-04 is checked in Europe/Prague (Known pitfall #1). Evidence claimed: "487 passed" (`docs/project-state.md`, 2026-10-19).
- **Expected:** the regression test checks the rule in any season, and the claimed evidence can be reproduced on the baseline.
- **Observed (HAH, 2026-10-25):** 486 passed, 1 failed:
  `test_create_reservation_uses_venue_local_time_not_utc` sends a fixed
  `05:00Z` and assumes it is 07:00 local (CEST). After the clocks change on
  2026-10-25, today + 3 days is in CET, `05:00Z` is 06:00 local, and the
  app correctly returns 422.
- **Verify (ours, on `v4.1.0`):** the `v4.1.0` test run on 2026-11-02 →
  `assert 422 == 201`. The same test with the clock moved to 2027-06-15
  (`uv run --with time-machine`, test process only) → passes. So the
  product follows BR-04 and the oracle depends on the season.
- **Which source was wrong:** the test, which was the verification evidence. The product and the spec were right.
- **Disposition:** VERIFIED FINDING → **ACCEPTED — change required.**
- **Action:** the test now builds the UTC instants from local 07:00 and 06:00
  Europe/Prague on the day under test. It asserts that 07:00 local, the
  opening, is 201 and 06:00 local is 422. The boundary is now checked from both sides.
  Before, only the accepted side was checked.
- **Closure evidence:** the new test passes with the clock at 2026-11-02
  (CET), 2027-03-26 (the day before CEST starts, so the booked day is in CEST)
  and 2027-06-15 (CEST). Each was run with `time-machine` travel, 1 passed each.

### Rejected candidate

**F3** — an approval request without a deadline. Rejected by HAH itself:
`approval_service.submit_for_approval()` is the only caller of
`transition(…, PENDING_APPROVAL)`, and it sets `approval_expires_at` in the
same transaction. **Owner disposition: ACCEPTED — no immediate change.** We agree with
the rejection. The risk applies to future code only and is already listed in § "C05 DD
Verification Evidence" → "Remaining design risk".

### Owner disposition

| Finding | Disposition | Reason / evidence | Action / no-change | Owner | Status |
|---|---|---|---|---|---|
| F1 | ACCEPTED — change required | reproduced on `v4.1.0`: VE-05.3 `[False-PENDING]` 200 ≠ 409 | Lifecycle refuses a decision outside `PENDING_APPROVAL`; VE-05.3 on both court kinds; DD-T4 case; DD amendment | Adam Vrána | closed in `v4.1.1` |
| F2 | ACCEPTED — change required | reproduced on `v4.1.0`: `422 == 201` in CET, passes in CEST | test derives UTC from local time and checks both sides of the opening | Adam Vrána | closed in `v4.1.1` |
| F3 | ACCEPTED — no immediate change (rejected candidate) | single caller sets the deadline (HAH's own check) | none. The risk stays recorded under C05 "Remaining design risk" | — | no change |

*(Correction 2026-12-08: F3's owner is the disposition owner named at the top of this section, not "—". The future risk F3 describes was later presented as R-03 and registered as R-07 (§ "Follow-up 2026-11-29"), and treated in `v4.2.1` by the check constraint `reservation_pending_approval_has_deadline` (§ "Follow-up 2026-12-05 — R-07 treated").)*

### Actions / justified no-change decisions

- F1, F2: fixed (above). The spec, C03 architecture and C05 DD intent are unchanged. The DD
  gets one amendment that records the new refusal reason.
- `docs/project-state.md` "Latest verification" no longer gives a test count
  without a date and tag. A count is true only for the commit and the day it
  was run, which is what F2 showed.

### Remaining evidence gaps

- The suite still depends on the real clock (`datetime.now()` plus a few
  days). F2's test is now season-proof. The other tests were not run with
  a moved clock in this change, so they are **NOT VERIFIED** beyond the
  dates they actually ran on. Tracked as R-03 in § "Risk Assessment" below.
- The Lifecycle's lock precondition (callers hold `FOR UPDATE`) is still a
  documented contract, not a mechanical check. DD-T9 checks only one race. Tracked as R-04.

### Verification run

`cd backend && uv run pytest -q` on the fix, 2026-11-02, PostgreSQL 16: **490 passed** (4.1.0 had 487; +3 = VE-05.3 on a normal court).

## Risk Assessment

**Assignment:** `docs/course/C07-C08.md` part B. **Date:** 2026-11-02. **Reporting baseline:** `v4.1.1`.
Classification per B3/B4: L × I, 1–2 LOW, 3–4 MEDIUM, 6–9 HIGH. An actual
residual is given only where the treatment has been carried out and its
effect checked. Otherwise it is NOT VERIFIED.

The two C06 findings are **issues/defects, not risks** (they had already happened). Both are closed in `v4.1.1`, see above.
Open issue: **planning gap**, there is no committed CP2 date or scope in
`docs/course/` yet, so slide 03 of the status report has no CP2 plan date.
Owner: team (Adam Vrána), resolved once CP2 is announced.

| | R-01 | R-02 | R-03 | R-04 | R-05 | R-06 |
|---|---|---|---|---|---|---|
| **Category** | People / Resources | Release / Operation | Technical / Quality | Technical / Quality | Scope / Requirements | External dependency |
| **Cause → event → consequence** | Most of the code and docs come from one member (`git shortlog -sn`: 126 of 146 commits by one author) → in the CP1 defence another member can't explain or run a part → the "Engineering Review & Defence" score drops; if that member is away, nobody can change the system | No CI. The 8-minute suite runs only when someone remembers → a regression or a date-dependent failure sits on the tag that is reported as verified → a "Verified" claim is false at the defence (it already happened once: F2) | Tests build dates from the real clock (today + N days, DST, the 14-day booking window) → another test turns red on some future date with no code change → false red, or a red the team learns to ignore | `transition()` needs the caller to hold the row lock, but nothing checks it → a new call site without `FOR UPDATE` lets two transitions on one reservation both succeed → state/audit inconsistency. BR-02 double booking stays impossible, because the DB constraint enforces it | Operation preconditions (OP-0x "Preconditions") are partly enforced by guards that only happen to cover them (F1 was one) → another spec ↔ code gap is found at CP1/CP2 → rework, a lower "Working Solution & Evidence" score | Web Push needs browser push services and VAPID keys → push does not arrive during the demo (network, permission, browser) → the H1 notification step looks broken |
| **Initial L / I → priority** | L=2 (the commit share is a fact; the defence is in a week), I=3 (graded defence of the whole team) → **HIGH (6)** | L=2 (happened once already), I=3 (CP1 "Working Solution & Evidence") → **HIGH (6)** | L=2 (one such test was found), I=2 (fixable, but it costs a release) → **MEDIUM (4)** | L=1 (every current call site locks; it would take new code), I=3 (state invariant) → **MEDIUM (3)** | L=2 (F1 shows the pattern exists), I=2 → **MEDIUM (4)** | L=2, I=1 (the in-app inbox, R7, shows the same notification with no push) → **LOW (2)** |
| **Strategy** | MITIGATE | MITIGATE (+ decision on CI) | MITIGATE | ACCEPT (with monitoring) | MITIGATE | ACCEPT (with contingency) |
| **Treatment & owner / due** | Every member does a clean checkout + `uv run pytest` per README on their own machine, and presents one of the A steps (A1–A5) at a dry run. Owners: Marek Tyl, Josef Glogar, Adam Mikoláš; due 2026-11-09 | Full suite on the reporting tag on defence day, output saved. The team decides whether to add a GitHub Actions job (Postgres service + pytest) before CP2. Owner: Adam Vrána; due 2026-11-09 | F2 fixed and checked in 3 seasons (done). Run the whole suite once with the clock moved (summer, the eve of a DST change). Owner: Adam Vrána; due 2026-11-09 | Review rule: every new `transition(` call site in a diff must show its lock. DD-T9 keeps the race test. Acceptance owner: Adam Vrána | Go through OP-01…OP-06 preconditions against code + VE tests, on both court kinds wherever the court kind changes the path. Owner: Marek Tyl; due 2026-11-09 | Demo uses the in-app notification inbox; push is shown only if it works on the demo machine. Acceptance owner: Adam Vrána |
| **Treatment evidence** | none yet | `v4.1.1` suite run 2026-11-02 (`docs/project-state.md`); the CI decision is open | F2 closure above (3 × 1 passed); the full-suite clock run not done yet | `lifecycle.py` docstring (contract), DD-T9 | F1 closure (OP-05 done); OP-01…04, OP-06 not yet swept | in-app inbox: `notifications.py`, existing tests |
| **Expected residual** | L=1, I=2 → LOW (2) | L=1, I=2 → LOW (2) with CI; L=1, I=3 → MEDIUM (3) without | L=1, I=2 → LOW (2) | L=1, I=3 → MEDIUM (3) (unchanged, accepted) | L=1, I=2 → LOW (2) | L=2, I=1 → LOW (2) |
| **Actual residual** | NOT VERIFIED | NOT VERIFIED (one run is not a control) | NOT VERIFIED (only F2's test is proven season-proof) | MEDIUM (3), accepted | NOT VERIFIED | LOW (2), accepted |
| **Acceptance & contingency** | Adam Vrána accepts after the dry run. If a member can't run it, pair with them before the defence | Adam Vrána. If the defence-day run is red, report it as an open issue in the status report, not as Verified | Adam Vrána. A red date-dependent test is fixed like F2 (derive from local time), never skipped | Adam Vrána; contingency: DB constraint still guarantees BR-02 | Adam Vrána; a gap found is fixed or listed as an open issue | Adam Vrána; contingency: show the outbox row and the delivery state instead |
| **Monitoring / trigger** | Trigger: a member can't run the suite or answer a walkthrough question | Trigger: any merge to `main` without a recorded suite run; the defence-day run is red | Trigger: a failing test whose diff is empty; a DST change date in the window (2027-03-28) | Trigger: a diff adds a `transition(` call site or changes `_get_owned_reservation` | Trigger: a VE test that runs on one court kind only, for an operation whose path depends on it | Trigger: push delivery state `FAILED` in the dry run |

### Follow-up 2026-11-02 — risk treatments carried out (reporting baseline `v4.1.2`)

Treatments that could be done without the other team members, run the same day.
Initial ratings stay as recorded above. Only the residuals change, and only where there is evidence.

**R-05: precondition sweep (OP-01…OP-06), done.** Each `docs/specification.md` "Preconditions" clause was mapped to where the code enforces it and to its VE test:

| Operation | Clause → enforcement → test | Court-kind dependent? | Gap found |
|---|---|---|---|
| OP-01 Create | auth (`get_current_user`, VE-01.4); court exists/active (`_get_court_or_404`, VE-01.3); interval/shape (schema, VE-01.2/01.2b/01.5); window (`check_within_booking_window`, VE-01.6); hours (`check_within_opening_hours`, VE-01.11/01.12); facility block (`check_facility_available`, VE-02.5); limits (`check_active_reservation_limit`, VE-01.8/01.10) | no | none |
| OP-02 Availability | court active, interval shape (VE-02.6, VE-02.8) | no | none |
| OP-03 Confirm | `state = PENDING`, hold alive, court active (Lifecycle edge + `GUARDS`, VE-03.2/03.3/03.4); owner or manager (`_get_owned_reservation`, VE-03.5) | **yes**: a normal court goes `PENDING → CONFIRMED`, an approval court goes `PENDING → PENDING_APPROVAL` with its own guard row | VE-03.2/03.3/03.4 ran only on a normal court |
| OP-04 Cancel | state set + `now < start` (`check_cancellable`, VE-04.3/04.4/04.5, DD-T5); owner or manager (VE-04.6) | no, the same check on both | none |
| OP-05 Approve | `state = PENDING_APPROVAL` (F1 fix, VE-05.3 both kinds); deadline (VE-05.4); court active (VE-05.4b); venue manager (VE-05.2/05.9/05.10) | yes | closed by F1 |
| OP-06 Reject | `state = PENDING_APPROVAL` (edge table, VE-06.3); deadline (VE-06.4); venue manager (VE-06.2/06.6) | yes, a different path on a normal court | VE-06.3 ran only on an approval court |

Action: VE-03.2, VE-03.3, VE-03.4 and VE-06.3 are now parametrised over both court
kinds. Result: **16 passed**. All four preconditions already held on the
other court kind, so **no new defect**: only the evidence was incomplete.

**R-02: CI added, done.** `.github/workflows/ci.yml` runs the backend suite
against a PostgreSQL 16 service, plus the frontend `npm ci && npm run build && npm run lint`, on
every PR, push to `main` and `v*` tag. First run, PR #96
(GitHub Actions run 41367706826): **backend success, frontend success**. The
runner's clock is in UTC, not Europe/Prague, so CI also checks the suite
under a different local offset (pitfall #1).

**R-03: full suite with a moved clock, partly done.** `uv run --with
time-machine` with the clock at 2027-06-15 (CEST, test process only):
**495 passed, 3 failed**: `test_admin_stats_window_days_changes_the_recent_count`,
`test_reviews_written_metric`, `test_trending_courts_ranks_by_recent_bookings`.
All three compare `created_at` with a "last N days" window. `created_at` is
set by PostgreSQL (`server_default=func.now()`, the real 2026 clock), and
the window comes from Python's `datetime.now()`, which was moved to 2027. So
the failures come from the method: only one of the two clocks was moved.
They are not seasonal defects. All three pass on the real clock (490 passed today) and in CI. Every
booking-rule test (windows, opening hours, holds, deadlines) passed under the summer clock.
Remaining gap: those three "recent window" tests can't be checked with this
method. They would need the DB clock moved too.

| Risk | Treatment status | Actual residual |
|---|---|---|
| R-01 People | not done. It needs each member's own clean run and dry run | **NOT VERIFIED** (still HIGH 6 until done) |
| R-02 Release | CI added and green on its first run | **L=1, I=2 → LOW (2)**: one green run is evidence that the control works. Re-check on every red run |
| R-03 Tech/time | suite under a summer clock: 495/498, the 3 others explained above | **L=1, I=2 → LOW (2)** for the booking rules; the 3 "recent window" tests NOT VERIFIED by this method |
| R-04 Tech/locks | accepted | MEDIUM (3), unchanged |
| R-05 Scope | sweep done, 4 tests widened, no new defect | **L=1, I=2 → LOW (2)** |
| R-06 External | accepted | LOW (2), unchanged |

The decision requested in the first draft of the status report ("add CI before
CP2?") was taken: **yes, added** (Adam Vrána for the team, 2026-11-02).

**Schedule correction (2026-11-02):** the CP1 defence (A + C) is on the
exercise right after C07, not a week later. So R-01's treatment (each member's own clean run + dry run)
cannot finish before the defence. It moves to **2026-11-16** (owner Marek
Tyl) and stays **NOT VERIFIED, HIGH (6)** at the defence. The status
report says so and stays AMBER. A step of part A that its speaker hasn't
verified is presented by Adam Vrána. The other treatments and residuals above are unchanged.

### Follow-up 2026-11-29 — what the CP1 defence actually showed, and one register

**Source.** Three files the team members presented at the CP1 defence (handed to
Marek Tyl afterwards, read 2026-11-29): the filled six-slide status report
(`SWI_C08_Project_Status_NEW_CLEAN.pptx`, report date 2026-11-01, owner Adam
Vrána), a four-slide deck "CP1 Technical Review & Project Status" (C06 findings
F1 and F2) and a risk-register export (`risk-register-C07-C08.md`, R-01…R-04).
None of them is in the repository. The teacher did not grade the defences; CP1
is graded at the end of the semester (stated by Marek Tyl, 2026-11-29). The
defence date itself is not recorded.

#### Nalezený nesoulad (presented material ↔ this repository)

| What | Presented | Repository | Which source was wrong |
|---|---|---|---|
| Reporting baseline | `4a23dc1` = `v4.1.0`, 2026-11-01 | `v4.1.2` (§ above, `docs/project-state.md`) | The repo's claim that A and C were presented from `v4.1.2` is wrong for what was shown. The material predates `v4.1.1` (PR #95, merged 2026-11-02 00:20 UTC) |
| F1, F2 | "VERIFIED / čeká na opravu" | closed in `v4.1.1` (§ "C06 Internal Evidence Assessment") | Neither: true on `v4.1.0`, outdated a day later. F3 (rejected candidate) is missing from the deck |
| Tests | "486 úspěšnými testy" | 486 passed **and 1 failed** on `v4.1.0` (F2) | The slide left out the failure |
| Risk register | R-01…R-04 (below) | R-01…R-06 (§ "Risk Assessment") | Two registers for one project; merged below |
| CP2 date | 2026-12-24 as a "committed plan" (slide 03) | planning gap: no CP2 date in `docs/course/` | Unconfirmed: no source for the date. Stays a planning gap until the course states it |
| Slide 02 | "občas schválí PENDING", "občasné selhání testu" | F1 failed on every Approve of a normal court's `PENDING`; F2 failed on every winter date | The slide understated both as intermittent |

#### The presented register, checked against `v4.1.2` and merged into § "Risk Assessment"

| Presented | Checked | Where it goes |
|---|---|---|
| R-01 "Approve nekontroluje výchozí stav" (L2 I3 HIGH 6) | This is defect F1, an **issue**, not a risk (B1). Closed in `v4.1.1`: the guard sits in `lifecycle.transition()` (`approval_decision` → `NOT_AWAITING_APPROVAL`), which is the register's own contingency, not the planned API check | issue F1, closed. The residual risk (more spec ↔ code gaps) is R-05 |
| R-02 "test spoléhá na pevný UTC posun" (L3 I2 HIGH 6) | Defect F2, an **issue**. Closed in `v4.1.1`: `test_create_reservation_uses_venue_local_time_not_utc` derives the UTC instants from 07:00 Europe/Prague of the day under test | issue F2, closed. The residual risk (other date-dependent tests) is R-03 |
| R-03 "`transition()` do `PENDING_APPROVAL` bez `submit_for_approval()` → žádost bez deadline" (L1 I3 "LOW (3)", ACCEPT, "Verified") | Score: L1 × I3 = 3 is **MEDIUM** under B4, not LOW. "Verified" is overstated: `test_only_the_lifecycle_changes_reservation_status` checks that only the Lifecycle writes `status`, and DD-T8 checks submission on a court without approval; neither checks that a request gets a deadline. Today there is exactly one call site (`approval_service.py:52`), and the worker skips rows with `approval_expires_at IS NULL` (`worker.py:76`), so such a request would block its court until someone cancels it | new **R-07** below |
| R-04 "worker se `SKIP LOCKED` → zpoždění nebo ztráta notifikací" (L2 I2 MEDIUM 4) | `SKIP LOCKED` is real (`push_delivery.py:77`, `worker.py`). A skipped row is not lost: it stays `PENDING` and is picked up in a later cycle, so the event is delay, not loss. No test runs two workers at once | new **R-08** below |

Categories: the export used "Verification & Testing" and "Concurrency &
Background Processing", which are not in B2's list. They map to Technical /
Quality and Release / Operation.

| | R-07 | R-08 |
|---|---|---|
| **Category** | Technical / Quality | Release / Operation |
| **Cause → event → consequence** | Only convention makes a request get its deadline (`submit_for_approval` is the one caller) → a new call site moves a reservation to `PENDING_APPROVAL` through `transition()` directly → the request never expires and blocks the court (BR-12) | The outbox dispatcher and the worker lock rows with `SKIP LOCKED` → two worker instances or a slow transaction keep skipping a row → a push notification arrives late |
| **Initial L / I → priority** | L=1 (one call site, every path reviewed), I=3 (a court blocked against BR-12) → **MEDIUM (3)** | L=1 (one worker process runs today), I=2 (late, not lost; the in-app inbox still has it) → **LOW (2)**. The export's L=2 assumed loss, which the code does not allow |
| **Strategy** | MITIGATE (cheap mechanical guard) | ACCEPT (with monitoring) |
| **Treatment & owner / due** | DB check constraint `status <> 'PENDING_APPROVAL' OR approval_expires_at IS NOT NULL` + migration + test, or set the deadline inside `transition()` itself. Owner: Josef Glogar (owner of the presented R-03); due: with the next schema change, at the latest before CP2 | none beyond the accepted design (ADR-005). Acceptance owner: Adam Mikoláš (owner of the presented R-04) |
| **Treatment evidence** | none yet | ADR-005; `push_delivery.py:77` |
| **Expected residual** | L=1, I=1 → LOW (1): a violating write fails | L=1, I=2 → LOW (2) |
| **Actual residual** | **NOT VERIFIED** (MEDIUM 3 until the guard exists) | LOW (2), accepted |
| **Monitoring / trigger** | a diff adds a `transition(` call with `PENDING_APPROVAL`; a `PENDING_APPROVAL` row with no `approval_expires_at` | outbox rows `PENDING` older than a few cycles; a second worker process is introduced |

#### The presented action plan (slide 05, due 2026-11-15)

| Action | Owner | Status on 2026-11-29 | Evidence |
|---|---|---|---|
| P1 fix Approve | Adam Vrána | **done** 2026-11-02 (before the due date), in the Lifecycle rather than in `approve_reservation()` | `v4.1.1`, PR #95; VE-05.3 on both court kinds |
| P2 fix the timezone test | Marek Tyl | **done** 2026-11-02, by Adam Vrána rather than the owner | `v4.1.1`, PR #95 |
| P3 reproducible build in a new environment | Josef Glogar | **not done**, no evidence. Same treatment as R-01, which stays NOT VERIFIED | none |
| P4 update `docs/project-state.md` | Adam Mikoláš | **done** 2026-11-02, by Adam Vrána rather than the owner | PR #96, #97 |

**Consequence for CP1.** Because CP1 is graded at the end of the semester, parts A
and C will be presented again from a newer baseline. They must then be rebuilt
from this repository (one register: R-01…R-08 with this section's corrections;
F1/F2 as closed issues; the CP2 date only with a source), not reused from the
2026-11-01 files.

## C08 — Controlled Change evidence

**Assignment:** `docs/course/C08.md`. **Change Card:** `docs/intent-and-change.md`
§ "C08 / CR-01" (cancellation cutoff). **Date:** 2026-11-29.

### Before baseline (step 0)

`baseline=v4.1.2 (da1c128) code; run on 8ee64a2 = v4.1.2 + docs + the two test cases below;
spec=BR-03/OP-04/REQ-06@v0.3 (docs/specification.md); DD=C05 D7 check_cancellable;
schema=0006_payment_notifications; runtime=Python 3.12 (uv, uv.lock), PostgreSQL 16.16;
testDB=reservations_test, truncated after each test (backend/tests/conftest.py);
command=cd backend && uv run pytest -q; CI=.github/workflows/ci.yml; no secrets stored.`

Another member restores the same state by running `git checkout 8ee64a2` and then following root
`README.md` § "Run" (database + `uv sync`) and `uv run pytest -q tests/test_c08_cancel_baseline.py`.

### TC-C08-01 — a cancel well before start frees the slot for another player

- **Test basis:** BR-03, BR-02, OP-04/REQ-06 @ v0.3. Risk: none (regression check for CR-01).
- **Baseline:** above. Automated as `backend/tests/test_c08_cancel_baseline.py::test_tc_c08_01_cancel_well_before_start_frees_the_slot_for_another_player`.
- **Preconditions:**
  - Empty test DB.
  - Court R1 is active and needs no approval.
  - Players A and B exist.
  - B1 is A's reservation, `CONFIRMED` on R1 at `[18:00, 19:00)` Europe/Prague, 3 days ahead.
- **Data:** half-open intervals (BR-01), stored as UTC instants, built from venue-local 18:00 in 3 days (`at(18)`).

| # | Action / input | Expected BEFORE execution | Actual AFTER execution | Evidence |
|---|---|---|---|---|
| 1 | Insert R1, A, B, B1 | B1 `CONFIRMED`, the only reservation | as expected | CI run below |
| 2 | Independent read: count blocking reservations overlapping `[18,19)` on R1; `GET /courts/R1/availability` | 1; `available: false` | 1; `false` | assertions passed |
| 3 | `POST /reservations/B1/cancel` as A | 200, `CANCELLED` (`now < start`, owner) | 200, `CANCELLED` | |
| 4 | Fresh-session read of B1 + overlap count | B1 `CANCELLED` (row kept); 0 blocking | `CANCELLED`; 0 | |
| 5 | B: `POST /reservations` + `/confirm` for `[18,19)`, then overlap count | 201, 200, B2 `CONFIRMED`; exactly 1 blocking (BR-02) | 201, 200, `CONFIRMED`; 1 | |

- **Final postcondition (independent persisted-state oracle):** B1 `CANCELLED`, B2 `CONFIRMED`, one blocking reservation on the interval.
- **Verdict:** **PASS**. GitHub Actions run 46300237471 on `8ee64a2`, 2026-11-29 19:19–19:23 UTC, PostgreSQL 16.16: `500 passed` (the 498 of `v4.1.2` + these two).
- **Not covered:** two concurrent cancels or a cancel racing a confirm (REQ-07, covered by DD-T9 and the persistence spike, not here); the waitlist offer after the cancel.

### TC-C08-02 — a paid booking cancelled 1 h before start

- **Test basis:** BR-03 @ v0.3 (`now < start` is the only time limit), ADR-010 (`REFUNDED_ON`). This is the observable limitation CR-01 addresses.
- **Baseline:** above. Automated as `test_tc_c08_02_paid_cancel_one_hour_before_start_is_allowed_and_refunded` (name at `8ee64a2`).
- **Preconditions:**
  - Empty test DB, the mock payment gateway.
  - B1 is A's `CONFIRMED` reservation on R1, starting `now + 1 h` (UTC, whole seconds), 1 h long.
  - B1 has `price_total = 400` and has been paid online.
- **Data:** inserted directly, because Create would apply the slot-shape and opening-hour rules (BR-04) to "now + 1 h", which depends on when the suite runs.

| # | Action / input | Expected BEFORE execution | Actual AFTER execution | Evidence |
|---|---|---|---|---|
| 1 | Insert B1; `POST /reservations/B1/payments` as A | 201, one payment | 201 | CI run below |
| 2 | Independent read | B1 `CONFIRMED`; payments = [`PAID`] | as expected | |
| 3 | `POST /reservations/B1/cancel` as A, 1 h before start | 200 (BR-03 v0.3) | 200 | |
| 4 | Fresh-session read | B1 `CANCELLED`; 0 blocking on the interval; payments = [`REFUND_PENDING`] | as expected | |

- **Final postcondition:** a late cancel releases the court and owes the full refund.
- **Verdict:** **PASS** against the v0.3 oracle, same CI run. On the before baseline a player can cancel a paid booking 1 h before start and get all the money back. That is exactly the limitation the venue reported, now reproduced, not assumed.
- **Not covered:**
  - the refund itself, i.e. the worker turning `REFUND_PENDING` into `REFUNDED` (covered by `test_payments_api.py`);
  - cash payments, which are taken at the desk and not affected.

### Decision status

The Change Card proposes **ACCEPT option A**. Peer review by a team member is
**PENDING** (PR #100), so the C08 DoD item "peer-reviewed decision" is open.
*(Later: peer review done 2026-12-07 after implementation, § "Follow-up 2026-12-07 (4)"; answered 2026-12-08, § "Follow-up 2026-12-08 (4)".)*

## C09 — CR-01 implemented: integration, CI and release candidate

**Assignment:** `docs/course/C09.md`. **Date:** 2026-11-29. **Change:** C08 CR-01
(cancellation cutoff), option A, decision proposed **ACCEPT** in
`docs/intent-and-change.md` § "C08 / CR-01".

### Step 0–1: decision taken over, delta

**Before:** `8ee64a2` (= `v4.1.2` code + the C08 test cases); TC-C08-01/02 PASS
on it (§ "C08 — Controlled Change evidence"). **After:** `d5ae3b7` on branch
`feat/c09-cancel-cutoff`, PR #102.

| Area | Changes | Stays the same |
|---|---|---|
| Rule | `rules.CANCEL_CUTOFF` = 2 h (A-07) | every other constant |
| Lifecycle (C05 D7) | `check_cancellable(..., by_manager=False)`, new `Rejection.CANCEL_CUTOFF_PASSED` (409) | `transition()`, edges, guards (BR-09 unchanged) |
| API | Cancel passes `manages_venue(...)` | endpoint, response shape, status codes (409 as before) |
| Data / schema | N/A: nothing stored, Alembic head stays `0006_payment_notifications` | all rows; no migration, so no data rollback question |
| Payments | N/A: no code change; a refused cancel leaves the payment `PAID` | refund after a permitted cancel |
| Frontend | the card hides Cancel inside the cutoff, with a cs/en note; `CANCEL_CUTOFF_HOURS` in `lib/slots.ts` | the admin reservations tab (managers) |
| Spec / DD | spec v0.4 (v0.3 frozen), D7 amendment, READMEs, CHANGELOG | — |

### Step 3: review and tests

**Code review by a team member:** **PENDING** (PR #102, checklist in the PR).
*(Later: PR #102 was merged without review; retrospective review 2026-12-08, § "Follow-up 2026-12-08 (5)".)*
The Change Card's peer review (PR #100) is pending too.

Tests derived from the C08 acceptance conditions; expected written in the card
before the code, actual from the CI run below:

| Test | AC | Expected | Actual |
|---|---|---|---|
| VE-04.9 (unit) | AC-01, AC-03 | `start − 2 h − 1 s` allowed; `start − 2 h` → `CANCEL_CUTOFF_PASSED`, 409 | as expected |
| VE-04.9 (API, real Postgres) | AC-01 | paid booking, cancel 2 h 10 min before start → 200, `CANCELLED`, nothing blocks, payment `REFUND_PENDING` | as expected |
| VE-04.10 (API) | AC-02 | paid booking, owner cancels 1 h before → 409 naming the 2 h; still `CONFIRMED`, `PAID`, 1 blocking, no new audit event | as expected |
| VE-04.11 (API) | AC-04 | the venue's manager cancels the same 1 h before → 200, `CANCELLED`, `REFUND_PENDING` | as expected |
| VE-04.12 (API, ×2) | AC-05 | owner withdraws `PENDING` and `PENDING_APPROVAL` 1 h before → 200, `CANCELLED` | as expected |
| TC-C08-02 (re-run, new oracle) | AC-02 | 1 h before → 409; `CONFIRMED`, 1 blocking, `PAID` | as expected; on `8ee64a2` the same steps gave 200 + refund |
| TC-C08-01 (regression) | AC-06 | unchanged | PASS |
| DD-T5 (×9 states × 2 callers) | AC-04 | the cutoff only for a player on `CONFIRMED` | as expected |
| VE-04.1…04.8, all other suites | AC-06 | unchanged | PASS |

Every API test reads the committed rows in a fresh session (state, overlap count,
payment status), not the HTTP answer alone.

### Step 4: automation (CI)

GitHub Actions run **46300982046** on `d5ae3b7` (PR #102), 2026-11-29 ~19:27–19:32 UTC:
- **backend:** `uv sync --locked` + `uv run pytest -q` against a PostgreSQL 16 service → exit 0, **515 passed** (500 before + 9 new DD-T5 cases + 6 new VE tests);
- **frontend:** `npm ci && npm run build && npm run lint` → success.

The command is the same on a laptop: root `README.md` § "Run". A green CI shows
only that these checks ran and passed. It is not an approval to release.

### Step 5: clean checkout by another member

*(Later: run 2026-12-07 and with a log 2026-12-08, § "Follow-up 2026-12-07 (3)" and "Follow-up 2026-12-08 (10)".)*

**NOT RUN.** It needs a team member other than the author to clone `d5ae3b7` into an
empty directory, follow only `README.md`, and record OS, commands and result.
This is also the open treatment of R-01 and of the CP1 action P3 (P2 in the refreshed status report, `docs/cp1-final-2026-12/`).

### Step 6: release candidate identity

| Item | Value |
|---|---|
| Commit | `d5ae3b7` (code); the docs-only evidence commit follows it |
| Planned release | `v4.2.0`: backend 0.4.1 → 0.5.0, frontend 4.1.0 → 4.2.0, bumped together with the tag after the merge (`CHANGELOG.md` § Unreleased) |
| Runtime | Python 3.12 (`uv`), Node 20 (CI), PostgreSQL 16 |
| Locked dependencies | `backend/uv.lock` sha256 `09ae7d5e25d90046…`, `frontend/package-lock.json` sha256 `dd611064d365e766…` (both unchanged by this change) |
| Schema | Alembic head `0006_payment_notifications`, unchanged |
| Non-secret config | none new; `CANCEL_CUTOFF_HOURS` is a code constant |
| Rollback | revert the merge. Nothing is migrated or stored differently, so there is no data to restore. Reservations cancelled by managers in the meantime stay cancelled, which is correct under both versions |
| Known limitations | the boundary instant is checked at unit level (injected `now`); the API tests use ±margins of minutes, not a moved clock. The reminder fires at the same 2 h mark (A-07 note). No grandfathering (D-22) |

### Step 7: decision

**HOLD** (owner: Marek Tyl, 2026-11-29). The new and regression tests pass in a
real integration run. The following are still missing, and without them the
candidate is not READY:
- a team member's review of the decision (#100) and of the diff (#102);
- the clean checkout by another member;
- the team's approval of spec v0.4 (§11).

Changes HOLD → READY: the three items above done and recorded, then merge, then the `v4.2.0` tag.

### Follow-up 2026-11-29 — clean checkout on a second machine (C09 step 5)

**Who / where:** Marek Tyl, the author of the change (with Claude Code), on a
Windows 11 PC where the project had never run before. Toolchain: Docker 28.3.2,
uv 0.11.24 (Python 3.12 installed by uv), Node 22.16.0 / npm 10.9.2. The machine
already runs another PostgreSQL on port 5432. Fresh `git clone` into an empty
directory; only `README.md` was followed. This is **not** a run by a member other
than the author, which C09 step 5 asks for; that one is still open.

| # | Command (from README) | Result | Action |
|---|---|---|---|
| 1 | `git clone …; git checkout feat/c09-cancel-cutoff` (`86184cb`); `docker compose up -d --wait db` | **FAIL**: "Bind for 127.0.0.1:5432 failed: port is already allocated". The README's `cp .env.example .env` would not have helped either: the backend never loads `.env` (no dotenv; it reads only real environment variables) | `c5632bf`: compose port `${POSTGRES_PORT:-5432}`; README section "Port 5432 already taken" (`POSTGRES_PORT=55432`, `DATABASE_URL`); backend README says how `.env` is read (`uv run --env-file`) |
| 2 | re-clone at `c5632bf`; `POSTGRES_PORT=55432 docker compose up -d --wait db`; `export DATABASE_URL=…:55432/…`; `cd backend && uv sync && uv run pytest -q` | **3 failed, 512 passed**: the three rules in `test_architecture.py` crashed with `UnicodeDecodeError: 'charmap' codec…`. `Path.read_text()` uses the locale encoding on Windows (cp1252), and a source file contains a Czech character. CI (Linux) and macOS default to UTF-8, so it never showed there | `9ae1d79`: `read_text(encoding="utf-8")` |
| 3 | `git pull` (`9ae1d79`); `uv run pytest -q` | **PASS**: `515 passed` in 298 s, exit 0 (log kept outside the repo) | — |
| 4 | `cd frontend && npm ci && npm run build && npm run lint` | **PASS**: 431 packages, build OK, lint exit 0 with only the known `only-export-components` warnings | — |

Both obstacles were real defects of the "runs anywhere from the README" claim,
not local fixes. Each was fixed in the repository and the run repeated, as C09
step 5 requires.

**Effect on the C09 decision:** the candidate moves to `9ae1d79` (the two fixes
above, docs and test only, no behaviour change); CI re-runs on it in PR #102.
The decision stays **HOLD** until a team member reviews #100/#102 and the team
approves spec v0.4. After that it becomes **CONDITIONAL**: a clean checkout by a
member other than the author is still missing, which is C09 step 5 in the
strict sense.

## C10 — Operational situations and logs (executed)

**Assignment:** `docs/course/C10.md`. **Protocol with outcomes written before the
run:** `docs/operations-trials.md`. **Date:** 2026-11-29, ~19:58–20:06 UTC.

**Setup:**
- *Where:* Windows 11 PC (Marek Tyl).
- *Database:* PostgreSQL 16 from `docker compose` on port 55432, because 5432 belongs to another project. See C09 § "Follow-up 2026-11-29".
- *App:* `uv run fastapi run`, `LOG_FORMAT=json`.
- *Data:* demo data from `seed.py` plus two fresh test accounts, `c10-player@example.com` and `c10-teammate@example.com`. The seeded demo player already holds 3 active reservations, so BR-07 correctly refused a fourth (409); that is why fresh accounts were used.
- *Commits:* situations 1, 2, 4 and the first run of 3 on `9ae1d79` (branch `feat/c09-cancel-cutoff`); the repeated run of 3 on `e8847bc` (`main` + the fix below).

Every request carried `X-Request-ID: c10-…`. State was checked in PostgreSQL
(`psql` readback), not taken from the API answer or the log.

| Situation | Expected → actual | How correctness was verified | What the logs show / is a log needed? |
|---|---|---|---|
| **Successful confirmation** (Tennis Court 1, 2026-12-02 18:00–19:00) | 201 `PENDING` → 200 `CONFIRMED` → **as expected** | `psql`: one `CONFIRMED` row for the slot; `GET /reservations/{id}/history`: `CREATED`, `CONFIRMED` | Only access lines (`POST /reservations 201`, `…/confirm 200` with request id and user id). No extra log needed: the state and the audit history are the record |
| **Rejected collision** (second user, 18:30–19:30) | 409, no second reservation → **as expected**: 409 "This slot is currently held or booked by someone else…" | `psql`: still exactly one blocking reservation on the interval | Access line `POST /reservations 409`. **Decision:** an ordinary business rejection is not a technical error; the 409 and the access line are enough, a separate domain log would be noise. Nothing in the spec asks to audit refusals. In our domain a collision is refused at Create (a `PENDING` hold already blocks, D-01), so "confirming an overlapping reservation" cannot even be reached |
| **Technical failure and recovery**: run 1 (`docker compose stop db`, `POST /reservations` 20:00–21:00, `docker compose start db`) | Expected 500 + an ERROR line. **Actual: different.** The request **hung** and the client gave up after 30 s; **no log line for it at all**, not even an access line. The worker logged two `ERROR "Push dispatcher failed"` with `psycopg.OperationalError` ("…the database system is shutting down") and then went silent: new connections hung too. `GET /health` → 200 `ok` throughout | After `start db`: `psql` showed **no** row for the failed attempt, so the outcome was known before retrying. The retry → 201 `PENDING` | The log told *that* the DB failed (time, `reservations.worker`, driver error) but **nothing about the user's request**. Cause: libpq had no connect timeout. **Fix** (`e8847bc`): `connect_timeout` 5 s + an `OperationalError` handler → 503 and one ERROR line with operation and driver error, no credentials; test `test_an_unreachable_database_is_a_logged_503_not_a_silent_hang` |
| **Technical failure and recovery**: run 2, after the fix | 503 + one ERROR line → **as expected**: 503 "Service temporarily unavailable" after 10.2 s (5 s per address: `localhost` resolves to IPv6 and IPv4) | `psql`: no row written | `ERROR reservations.api "Database unavailable on POST /reservations: ConnectionTimeout: connection timeout expired"` + access `POST /reservations 503`, both `request_id=c10-s3b-during-outage`. **Remaining gap:** `/health` still answers `ok` without a database. Recorded, not fixed: it would need a DB round-trip in every health check |
| **Application restart** (stop the process, start again, then `GET /reservations` and cancel the 20:00 reservation) | The `CONFIRMED` reservation survives; a new operation works → **as expected**: list shows 18:00 `CONFIRMED` and 20:00 `PENDING`; cancel → 200 `CANCELLED` (3 days ahead, so the cutoff does not apply) | `psql` before and after: same rows; then 20:00 `CANCELLED` | Start: uvicorn's "Started server process / Waiting for application startup". **Stop: nothing**, because on Windows the process could only be ended with `taskkill /F` (a graceful Ctrl+C can't be sent from the tool), so no shutdown line could be written. The app itself does not log worker start/stop; a graceful-shutdown log stays **NOT VERIFIED** |

**Conclusion.**
- *Worth logging:* technical failures with time, component, operation, failure type and request id. That is now true for a database outage. Request access lines are kept too: they were the only trace of the 409 and of each success.
- *Not worth logging separately:* successes and business rejections. Their state is in the DB and in the audit history.
- *What the logs did establish:* when the database failed and which component noticed (worker), and after the fix also which user request failed and how.
- *What the logs did not establish:* whether the failed request wrote anything. The log showed the request's absence, not a state. That needed the `psql` readback. Whether data survived the restart also needed the database, not the log.

### Follow-up 2026-11-30 — review, merge and release `v4.2.0` (C09 step 7)

**Review and integration.** Each PR was merged by a team member other than the
author (Marek Tyl):
- PR #103 (C10 + the database-outage fix): Adam Mikoláš (`M1ko20`), 2026-11-29 20:49 UTC;
- PR #100 (the C08 Change Card): Josef Glogar (`Pepanoss`), 2026-11-30 07:17 UTC;
- PR #102 (the CR-01 implementation, spec v0.4): Adam Vrána (`adam-vrana`), 2026-11-30 09:04 UTC.

None of the three left review comments or a formal "Approve". So the evidence of
peer review is a non-author's merge after a green CI, not a recorded challenge
of the card's assumptions (2 h, no grandfathering, `CONFIRMED` only). We say so
rather than call it a review.

**Spec v0.4 approval (§11):** ticked for Adam Vrána (he merged #102, which
introduces v0.4) and for Marek Tyl (author). Josef Glogar and Adam Mikoláš
approved it verbally; recorded on 2026-12-05 on Marek Tyl's statement, so
there is no written trace of their review.

**Release.** `main` at the merge of #102 (`2d1dcab`) plus the version bump in this
release commit: backend 0.5.0, frontend 4.2.0, `CHANGELOG.md` § [4.2.0], tag
`v4.2.0`. The release commit and the tag were made on 2026-12-05. Release identity:
- dependencies locked in `backend/uv.lock` and `frontend/package-lock.json`;
- Alembic head `0006_payment_notifications`;
- no new configuration besides the optional `POSTGRES_PORT`.

**Decision: CONDITIONAL** (owner: Marek Tyl). The accepted change and its
regression run green in CI and on a second machine (Windows, clean clone,
515 passed). Conditions that remain:
- a clean checkout by a member other than the author: NOT RUN;
- no recorded review comments.

None of these blocks running or demonstrating the release. They limit how
strongly "independently verified" can be claimed.

### Follow-up 2026-12-05 — R-07 treated: a request without a deadline is refused by the database

**Risk:** R-07 (§ "Risk Assessment", follow-up 2026-11-29): only convention makes
a `PENDING_APPROVAL` request get its BR-12 deadline; a request without one is never
expired by the worker and blocks its court. Planned treatment: a DB check constraint
+ migration + test. Original owner Josef Glogar; done by Marek Tyl (with Claude Code),
the team agreed.

**What changed:**
- `Reservation.__table_args__` + migration `0007_pending_approval_deadline`: check
  constraint `reservation_pending_approval_has_deadline`
  (`status <> 'PENDING_APPROVAL' OR approval_expires_at IS NOT NULL`). The
  migration first backfills any such row with `LEAST(now() + 24 h, start_time)`;
  no code path writes one, so this only covers a hand-edited database. `downgrade()`
  drops the constraint.
- Setting the deadline stays in `approval_service.submit_for_approval` (C05 DD
  table D, row "approval deadline value"). Moving it into `transition()` was the
  register's other option; it was tried and reverted, because it would contradict
  that design decision.
- Tests `backend/tests/test_r07_approval_deadline.py`: the database refuses such a
  row; a call site that uses `transition()` without the deadline fails on commit
  and the hold stays `PENDING`; the real submission path still commits with
  deadline = submission + 24 h; leaving `PENDING_APPROVAL` still clears it.
- Two existing tests wrote that very state and were corrected:
  - DD-T7 in `test_lifecycle.py` now sets the deadline after the transition, as the
    Approval Workflow does;
  - VE-05.7b in `test_approval_api.py` sets it in its simulated concurrent submission.

**Run (Windows 11, PostgreSQL 16 in Docker on port 55432):**
- The two new behavioural tests fail on the code without the constraint (2 failed,
  1 passed) and pass with it.
- The affected files (lifecycle, approval, R-07, migrations, architecture, C08/C09
  cancel, spec baseline) all pass: 236 passed.
- The full suite has 5 local failures, the same as on `394d3d2` without this change:
  4 in `test_push_api.py` and 1 in `test_chat_api.py`. The Docker VM's clock ran
  ~0.1–0.5 s ahead of the host, and these tests compare a database `now()` with
  the application's clock. CI (Linux) is the authoritative full run for this PR.
  The clock dependence itself is a known limitation, not fixed here.

**Residual:** R-07 L=1, I=1 → **LOW (1)**, the register's expected residual: a
violating write fails. The guard covers the database only; a request created by
some future path would still need its deadline set by code, and that path now
fails loudly instead of silently.

### Follow-up 2026-12-05 — corrections to earlier entries (found by a pre-submission review)

The entries above stay as written. These are the corrections:

- **§ "Follow-up 2026-11-29", paragraph 1** ("None of them is in the repository"): true on
  2026-11-29. Since 2026-11-30 the three presented files are in
  `docs/cp1-presented-2026-11-01/`, unchanged.
- **Same section, "Consequence for CP1"** ("must be rebuilt … not reused"): superseded. The
  final submission (`docs/course/final-submission.md` §1, §4) replaces the defence with the
  written submission and asks for the **original** C07 status report. So:
  - the originals are submitted as presented;
  - this section and the one above are the record of what they got wrong;
  - steps 1–4 of part A (shown live on 2026-11-01) are covered for the record by
    `SUBMISSION.md` §3, the Confirm Reservation thread.
- **§ "C08 — Controlled Change evidence", before baseline:** `v4.1.2` is tag commit `d80ddfd`,
  not `da1c128`. `da1c128` is `v4.1.2` plus the docs-only PR #97, so the code under test is the
  same.
- **§ "C08", decision status:** the peer review of the Change Card is **still PENDING**
  (`docs/intent-and-change.md` § "C08 / CR-01"). ACCEPT A is the author's proposal.
  - The implementation (`a2ebae0`, 2026-11-29 20:24) was written five minutes after the
    card (`8ee64a2`, 20:19), before any review.
  - The only later check by another member was the merge of #100 and #102 after a green
    CI (§ "Follow-up 2026-11-30").
- **§ "Follow-up 2026-11-30 — review, merge and release `v4.2.0`":**
  - the merges happened on 2026-11-29/30;
  - the release commit and the tag `v4.2.0` (`07f6d49`) were made on 2026-12-05;
  - the release passed CI;
  - the clean clone on a second machine ran on the release candidate `9ae1d79`, not on the
    tag itself. The tag adds the C10 fix (`e8847bc`), which CI covers.
- **PRs #104, #105, #106** (release 4.2.0, R-07, `SUBMISSION.md` + C12 kit) were merged by
  their author (Marek Tyl) after a green CI, without a second member's review.

### Release `v4.2.1` (2026-12-05)

Backend-only patch on top of `v4.2.0`: the R-07 guard (PR #105) and the
submission documents. The final submission is built on it.

| Item | Value |
|---|---|
| Versions | backend 0.5.0 → **0.5.1**; frontend stays **4.2.0** (no frontend change since `v4.2.0`) |
| Schema | Alembic head **`0007_pending_approval_deadline`** (was `0006` in `v4.2.0`) |
| Locked dependencies | sha256 of the files as stored in git: `backend/uv.lock` `f9d2007f8f76ed33…`, `frontend/package-lock.json` `49f874a97c853ebd…` (full hashes in `docs/git-history.txt`) |
| Runtime | Python 3.12 (`uv`), Node 20 (CI), PostgreSQL 16 |
| Non-secret config | unchanged; the dev-only VAPID keypair and demo accounts are development defaults (`backend/README.md` § "Configuration") |
| Verification | CI on the release PR (backend on PostgreSQL 16 + frontend build/lint); the R-07 code itself: CI 520 passed on `d1823b4` |
| Rollback | revert to `v4.2.0`: `alembic downgrade 0006` drops the constraint; no data changes |
| Decision | **CONDITIONAL**, as for `v4.2.0`. Still open: a clean checkout by a member other than the author; the peer review of CR-01; C12 |

### Follow-up 2026-12-05 (2) — one clock per comparison, the C10 restart re-run, CI history

**Defect: two clocks in one comparison.** On the Windows PC used for C10 the full suite had 5
failures that CI never showed: 4 in `test_push_api.py`, 1 in
`test_chat_api.py::test_dm_round_trip_and_unread_count`. The same 5 failed on `v4.2.1` with no
local change.
- *Cause.* PostgreSQL in the Docker VM runs on the VM's clock, which was measured
  0.25–0.6 s ahead of the host (`select now()` between two host `date` calls). Two comparisons
  mixed that clock with the application's `datetime.now()`:
  - push outbox: `next_attempt_at` came from the database (`server_default=now()`), but
    `push_delivery.dispatch_due()` compares it with the application's clock. A just-queued push
    was "not yet due" and waited one more dispatcher cycle;
  - chat: `Message.created_at` comes from the database, but `last_read_at` was set from the
    application's clock. A message read right after it arrived still counted as unread.
- *Impact.* The same happens in production whenever the database host's clock drifts from the
  API's. The effect is a delay of one dispatcher cycle or a wrong unread badge. Booking rules are
  not affected: they compare application-clock values with each other.
- *Fix.* Each comparison now uses one clock:
  - `PushDelivery.next_attempt_at` gets a Python-side default from the application's clock (the
    clock `dispatch_due()` uses). The server default stays, so the schema does not change;
  - `last_read_at` is set to the database's `now()`, the clock of `Message.created_at`.
- *Regression tests.* `backend/tests/test_one_clock.py` moves the application's clock one hour
  back, as a large stand-in for drift. Without the fix: **2 failed**; with it: **2 passed**.
- *Full suite on the same Windows PC with the fix:* **520 passed, 0 failed**
  (`docs/logs/pytest-local-windows-2026-12-05.txt`; run before the 2 new tests were added). This
  is the first local run on that machine with no failure.
- *Still mixing clocks:* the three "recent N days" statistics found in the 2026-11-02 R-03 run.
  They compare database `created_at` with an application window measured in days, so drift in
  seconds cannot change their result. Left as they are.

**C10 situation 4, graceful stop, re-run on Windows.** In C10 (2026-11-29) the process could only
be killed (`taskkill /F`), so "Stop: nothing" was logged and the shutdown log stayed NOT VERIFIED.
- *Method.* The API was started the README way (`uv run fastapi run`) in its own process group,
  and the Windows console stop event (`CTRL_BREAK_EVENT`, what Ctrl+Break sends) was sent to the
  group.
- *Change.* The app now logs its own start and stop: `reservations.worker` "Background worker and
  push dispatcher started" / "… stopped", in `main.lifespan`. Before, only uvicorn's lines showed a
  restart.
- *Observed* (`docs/logs/c10-restart-windows-2026-12-05.log`):
  - the `uv` wrapper exited at once (`0xC000013A`);
  - the application then shut down gracefully: uvicorn "Shutting down" → "Waiting for application
    shutdown" → our "… stopped" line → "Application shutdown complete" → "Finished server process";
  - the same with `fastapi run` and `python -m uvicorn` started directly: exit within 0.2 s.
- *Not repeated.* The data part of situation 4 (the `CONFIRMED` reservation survives, a new
  operation works) was verified on 2026-11-29 and nothing on that path changed.
- C10's "log at graceful shutdown NOT VERIFIED" is therefore **closed**. `/health` not checking the
  database stays an accepted gap.

**CI history exported.** GitHub deletes Actions logs after 90 days, so the summary lines of the
runs cited in this file are kept in `docs/logs/ci-runs-summary.md`.
- From the first run (2026-11-02) to `v4.2.1`: **38 runs, 37 green, 1 red**. Until now the red
  run was not recorded anywhere in this file.
- *The red run.* 46301567301 on `86184cb` (PR #102, 2026-11-29): `1 failed, 514 passed`.
  `test_audit_log_api.py::test_a_status_change_outside_a_request_is_audited_without_an_actor`
  found **0** audit rows where it expects 2.
- The next two commits changed only `docker-compose.yml`, READMEs and
  `test_architecture.py`, and every later run passed. The test file run 25 times locally:
  **25 × 7 passed**.
- *It happened again* on this release's PR #108, first push (run 47525017906:
  `1 failed, 521 passed`, the same test, the same 0 rows). That met the trigger written above
  ("if it fails again, investigate"), so it was investigated instead of re-run.

**Defect: the audit listener was sometimes not installed (found and fixed).**
- *Cause.* `audit.install(factory)` skipped factories for which
  `event.contains(factory, "after_flush", …)` was true. SQLAlchemy keys that registry by
  `id(factory)`. The test fixture creates a new `sessionmaker` for every test. When the previous
  one is freed, the next one can get the same `id`, while the previous one's Session subclass
  (a reference cycle) still waits for the cyclic garbage collector. `contains()` then answered
  "already installed" for a factory that had **no** listener, so that test's changes were not
  audited at all.
- *Reproduction.* With cyclic GC paused, a new factory reusing a freed factory's `id` had no
  `after_flush` listener. That is now the regression test
  `test_every_new_session_factory_gets_the_audit_listener`: **failed** without the fix,
  **passed** with it.
- *Fix.* `install()` marks the factory itself (`_audit_installed`) instead of asking the
  registry.
- *Production impact.* None found. The API creates its session factory once, at import, so the
  `id` can't be reused while the app runs. It affected only code that creates several factories:
  the tests, and in principle a script built on `make_session_factory`.
- *What this shows.* The single red run was a real defect, not chance. Re-running until green
  would have hidden it.

### Risk register at `v4.2.2` (2026-12-05) — the one current register

*Superseded the same day by § "Risk register at `v4.2.3`" at the end of this file. This table is kept as history.*

Same scale (B3/B4) and rule as above: an actual residual only where the treatment was carried out
and checked. This table replaces the residual columns of the earlier registers. Their initial
ratings and history stay as written.

| Risk | Category | Initial | Strategy | Treatment carried out (evidence) | Actual residual | Owner, next step |
|---|---|---|---|---|---|---|
| R-01 one member holds most knowledge | People / Resources | HIGH (6) | MITIGATE | One of three members has run the clean checkout: Marek Tyl on a second machine, 2026-11-29 (§ "Follow-up 2026-11-29 — clean checkout"). Josef Glogar and Adam Mikoláš have not. Commit share still uneven: `git shortlog -sn --no-merges` = 101 of 137 by Adam Vrána (101 of 139 at the `v4.2.2` tag) | **NOT VERIFIED, HIGH (6)**. The treatment is overdue (due 2026-11-16) | Marek Tyl. Josef Glogar or Adam Mikoláš runs README § "Run" + tests on `v4.2.2` and records the result before the `final-submission` tag. The same run closes C09 step 5 and action P3 |
| R-02 regression on a reported tag | Release / Operation | HIGH (6) | MITIGATE | CI on every PR, push to `main` and tag since 2026-11-02. The only red runs (2) were traced to a real defect and fixed above | **LOW (2)** | Adam Vrána. Trigger: any red run is recorded here, not re-run silently |
| R-03 clock-dependent tests | Technical / Quality | MEDIUM (4) | MITIGATE | Summer-clock run (2026-11-02); the two-clock defect found and fixed above, with regression tests; full suite 520/520 on a machine whose database clock drifts | **LOW (2)** | Adam Vrána. Trigger: a failing test with an empty diff; the DST change 2027-03-28 |
| R-04 `transition()` relies on the caller's lock | Technical / Quality | MEDIUM (3) | ACCEPT | No new call site since `v4.1.2`: 13 `transition(` calls in `backend/src` then and now. DD-T9 keeps the race test | **MEDIUM (3)**, accepted | Adam Vrána. Trigger: a diff adds a call site |
| R-05 spec ↔ code precondition gaps | Scope / Requirements | MEDIUM (4) | MITIGATE | OP-01…06 sweep (2026-11-02); CR-01 added VE-04.9…04.12 with the spec change (C09) | **LOW (2)** | Marek Tyl. Trigger: a VE test that covers one court kind only |
| R-06 push service during a demo | External dependency | LOW (2) | ACCEPT | In-app inbox as contingency | **LOW (2)**, accepted | Adam Vrána |
| R-07 approval request without a deadline | Technical / Quality | MEDIUM (3) | MITIGATE | Check constraint + migration `0007` + 4 tests (`v4.2.1`, § "Follow-up 2026-12-05 — R-07 treated") | **LOW (1)** | Josef Glogar. Trigger: an `IntegrityError` naming `reservation_pending_approval_has_deadline` |
| R-08 late push behind `SKIP LOCKED` | Release / Operation | LOW (2) | ACCEPT | ADR-005 design; one worker process | **LOW (2)**, accepted | Adam Mikoláš. Trigger: a second worker process |
| **R-09** C12 cannot be run in time | External dependency / Schedule | **HIGH (6)**: L=2 (no participant outside the team booked on 2026-12-05), I=3 (C12 is part of the graded final submission) | MITIGATE | Protocol, data kit and readback ready and piloted end to end with an AI agent on 2026-12-05 (`docs/validation-plan.md`, `docs/c12/`). A session needs one member and one participant for about 25 minutes | **NOT VERIFIED, HIGH (6)** until a session is recorded | Marek Tyl. Contingency: if no session happens, C12 is reported as NOT RUN with the pilot as the only evidence; the pilot is not presented as validation |

**Open issues (they already happened; not risks):**
- I-1: the peer review of the CR-01 Change Card is PENDING (PR #100; `docs/intent-and-change.md` § "C08 / CR-01").
- I-2: Josef Glogar's and Adam Mikoláš's approval of spec v0.4 is verbal only.
- I-3: no clean checkout by a member other than the author (C09 step 5); this is R-01's treatment.
- I-4: *closed in `v4.2.2`*: the intermittent CI failure (runs 46301567301, 47525017906) was the audit-listener defect above.
- I-5: `/health` does not check the database (C10, accepted).

### Follow-up 2026-12-05 (2) — further corrections to earlier entries

The entries stay as written; these replace the parts named.
- **Node version.** § "C09" step 6 and § "Release `v4.2.1`" say "Node 20 (CI)". CI uses
  **Node 22** (`.github/workflows/ci.yml`, `node-version: 22`); the second-machine run used
  22.16.0. "Node.js 20+" in `README.md` is the minimum, not what CI runs.
- **Lockfile hashes.** The two records hash different bytes.
  - § "C09" step 6 (`09ae7d5e…`, `dd611064…`) hashed the Windows working copy, which has CRLF line
    endings (`core.autocrlf=true`).
  - The same files as stored in git at `d5ae3b7` are `abaf2e9a0638dc4f…` and
    `9b25290aaf48ad15…`.
  - From `v4.2.1` on, only the hash of the file as stored in git is recorded:
    `git show <tag>:backend/uv.lock | sha256sum`.
- **Rollback of `v4.2.1`.** "No data changes" is not exact. Migration `0007` first backfills a
  deadline for any `PENDING_APPROVAL` row that has none, then adds the constraint. A downgrade
  drops the constraint but keeps the backfilled deadlines. That is harmless: BR-12 requires them.
- **Who merged what.** No PR in this period has a formal review.
  - Merged by their author: #95, #96, #97 (Adam Vrána); #98, #99, #101, #104–#107 (Marek Tyl).
  - Merged by another member: #100 (Josef Glogar), #102 (Adam Vrána) and #103 (Adam Mikoláš,
    with the comment "SOUHLASIM!!").
  - This replaces any wording that calls a merge a review.
- **Dates of the C12 plan and the CP1 originals.** `docs/validation-plan.md` § "C12" and
  `docs/cp1-presented-2026-11-01/` say they were written on 2026-11-30. They were first committed
  on 2026-12-05 (`30ecd2d`), so git proves only that date. The C12 plan still predates any C12
  session, since none has run.
- **TC-C08 "Expected BEFORE execution".** The Change Card, the two test cases and their expected
  values were committed together (`8ee64a2`) and run in CI on that commit. Git therefore cannot
  show that the expectations were written before the run. They are derived from spec v0.3
  (approved 2026-10-12), which does predate it.

### Release `v4.2.2` (2026-12-05)

Backend-only patch on top of `v4.2.1`: one clock per comparison, the audit-listener fix and the worker start/stop log
(§ "Follow-up 2026-12-05 (2)"), plus the documents of the final submission. The final
submission is built on it.

| Item | Value |
|---|---|
| Versions | backend 0.5.1 → **0.5.2**; frontend stays **4.2.0** (no frontend change since `v4.2.0`) |
| Schema | Alembic head **`0007_pending_approval_deadline`**, unchanged (the new Python-side default needs no migration) |
| Locked dependencies | sha256 as stored in git: `backend/uv.lock` `0739c051c852e40f…`, `frontend/package-lock.json` `49f874a97c853ebd…` (unchanged since `v4.2.0`); full hashes in `docs/git-history.txt` once regenerated for the tag |
| Built artifacts | Built on Windows 11 from `git -c core.autocrlf=false archive` (LF, as in git) with `SOURCE_DATE_EPOCH` = that commit's time: the backend from `9de0b7a`, the frontend from `70025c8` (no frontend change after it; both trees are identical in the tag); uv 0.11.24, Node 22.16.0 / npm 10.9.2. **Backend wheel** `reservations-0.5.2-py3-none-any.whl` sha256 `329590eebfe83da2f6b92c629a8a4aad544341883d27cafc4c80816330e45280`; two builds gave the same bytes (the hash depends on `SOURCE_DATE_EPOCH`). *(Correction 2026-12-08: the dependence on `SOURCE_DATE_EPOCH` was assumed, not observed; § "Release `v4.2.6`" records a build with a different commit time that gave the same wheel hash.)* **Frontend `dist/`** (76 files): `find . -type f \| sort \| xargs sha256sum \| sha256sum` = `53861371709e1a75…` for this build, but a second build from the same sources gave `d9bb375724a996a1…`. **The frontend build is not byte-reproducible**: the generated CSS lists Tailwind's custom-property defaults (`--tw-*: initial`) in a different order from run to run, and its hash cascades into the chunk names; the JS chunks compared differed only in those imported names. Identity for the frontend is therefore the source commit + `package-lock.json`, not a dist hash |
| Runtime | Python 3.12 (`uv`), Node 22 (CI), PostgreSQL 16 |
| Non-secret config | unchanged |
| Verification | local, Windows: full suite 520 passed before the regression tests were added and **523 passed** on `9de0b7a` (`docs/logs/pytest-local-windows-2026-12-05.txt`); the Confirm thread 143 passed with them (`docs/logs/cp1-confirm-thread-2026-12-05.txt`). CI on the release PR #108: run 47525844032 on `9de0b7a`, backend **523 passed** on PostgreSQL 16, frontend build + lint green (the first push, run 47525017906, hit the audit-listener defect: `1 failed, 521 passed`) |
| Rollback | revert to `v4.2.1`: code only, no schema or data change |
| Decision | **CONDITIONAL**, as for `v4.2.1`. Still open: a clean checkout by a member other than the author (R-01, I-3); the peer review of CR-01 (I-1); C12 (R-09) |

### Follow-up 2026-12-05 (3) — CR-01a, register update and corrections after the `v4.2.2` review

A second read-only review of `v4.2.2` found one real defect and a list of stale or inexact
statements. The defect:

**CR-01a — reschedule got round the cancellation cutoff.** A player could move a `CONFIRMED`
booking 1 h before start to a later day, then cancel it there with a full refund. A started
booking could be moved too.
- Decision and change: Change Card amendment `docs/intent-and-change.md` § "Amendment
  (2026-12-05): CR-01a".
- Tests: `backend/tests/test_reschedule_cutoff.py`. 2 of 3 failed without the change; 3 passed
  with it.
- Release: `v4.2.3`.

**Register changes (the `v4.2.2` table stays as written; these rows replace its values).**
- **R-05 (spec ↔ code gaps): actual residual raised from LOW (2) to MEDIUM (4), L=2 × I=2.**
  - The 2026-11-02 sweep covered the six spec operations only. CR-01a was a gap in an operation
    outside the baseline that frees a slot all the same, so the risk did occur once more.
  - New treatment, done: the endpoints that move or free a reservation were listed by grepping
    `start_time =` and `offer_next(` in `backend/src/reservations/api/`.
    - Each one either goes through `check_cancellable`/`transition`, or is a manager or worker
      path exempt under BR-03.
    - Reschedule was the only exception, and it is now fixed.
  - The list:
    - `reject_reservation`: a manager decision through `transition`;
    - `cancel_reservation`: `check_cancellable`;
    - `reschedule_reservation`: now `check_cancellable`;
    - withdrawing an offered waitlist entry (`api/waitlist.py`): ends a waitlist entry, not a
      reservation;
    - the worker's expiries (`worker.py`): a lapsed hold or request, BR-06/BR-12;
    - series creation (`api/reservations.py:381`, `api/facility_blocks.py:105`): builds new
      slots and frees none.
  - The residual stays MEDIUM until a reviewer other than the author has looked at the list.
- **R-01: the treatment was narrowed, and that is now said explicitly.** The 2026-11-02 treatment
  was a clean run **and** a dry run in which each member presents one step of part A. The dry run
  was dropped when CP1 lost its oral defence (`docs/course/final-submission.md` §3). The `v4.2.2`
  register tracked only the clean run, without saying so. With no defence, whether each member
  can explain the system cannot be shown in the repository. That part of R-01 stays **NOT
  VERIFIED** and is accepted.

**Corrections.**
- **Commit count (R-01, status report slide 03).**
  - "101 of 139 at the `v4.2.2` tag" should read **101 of 140**
    (`git rev-list --no-merges --count v4.2.2`).
- **`transition(` count (R-04).** "13 calls" is 12 calls plus one docstring line; it was 13 matching
  lines in `v4.1.2` too, so "no new call site" stands.
- **PR #108** (`v4.2.2`) was merged by its author (Marek Tyl) with no review. It belongs in the list
  in § "Follow-up 2026-12-05 (2) — further corrections".
- **§ "Evidence C02", accepted baseline table.**
  - v0.1 and v0.2 are no longer "Prepared for team approval": the team approved them on
    2026-10-12 (see the §11 of each).
  - v0.2 is frozen in `specification-v0.2.md`. `specification.md` is now v0.4.
- **Same section, "No tags — the repository has no tagging process"** was true on 2026-09-21.
  Since then every release has a tag (`docs/git-history.txt`).
- **Tag messages.** The annotated tags `v4.2.1` and `v4.2.2` each call themselves the
  "final-submission baseline". Tag messages cannot be changed. The submitted release is the one
  named in `SUBMISSION.md` §1 (now `v4.2.3`), and the ZIP is built from the `final-submission`
  tag.
- **Status report slide 03 (refreshed CP1).**
  - The OP-01…06 precondition sweep of 2026-11-02 was done by **Adam Vrána** (`9dd250d`), not by
    Marek Tyl.
  - Marek Tyl did R-07, the clock fix, the audit fix and CR-01a.
  - The slide is corrected in the refresh for `v4.2.3`.
- **Stored output for earlier claims.**
  - The C12 pilot readback was re-run read-only and kept (`docs/logs/c12-pilot-readback-2026-12-05.txt`).
    Same states as recorded: `aed97a33…` `CONFIRMED`, `8eecd28f…` `CANCELLED`.
  - The two direct-start C10 stop runs are now in `docs/logs/c10-restart-windows-2026-12-05.log`.
  - Release artifact hashes come from `docs/release-build.sh`, and its output is kept per release.
- **Tag CI of `v4.2.2`.** Run 47526898147 on `c8395cd`: backend **523 passed**, frontend green.
  The `main` run 47526893273 was green too (`docs/logs/ci-runs-summary.md`).

### Release `v4.2.3` (2026-12-05)

Patch on top of `v4.2.2`: CR-01a (§ "Follow-up 2026-12-05 (3)"), plus the corrections from the
`v4.2.2` review. The final submission is built on it.

| Item | Value |
|---|---|
| Versions | backend 0.5.2 → **0.5.3**; frontend 4.2.0 → **4.2.1** (Reschedule hidden inside the cutoff) |
| Schema | Alembic head **`0007_pending_approval_deadline`**, unchanged |
| Locked dependencies | sha256 as stored in git: `backend/uv.lock` `3dff911eb71f082b…`, `frontend/package-lock.json` `471473eca72ea685…`. Only the projects' own version fields changed. Full hashes in `docs/git-history.txt` after it is regenerated for the `final-submission` tag |
| Built artifacts | `docs/release-build.sh 35848d7` (output kept in `docs/logs/release-build-v4.2.3.txt`). Backend wheel `reservations-0.5.3-py3-none-any.whl` sha256 `bfd75717859c59238083b47be6f87a18b8bee4347909179c35352b1c548a3fad` (byte-reproducible). Frontend `dist/` list hash `92854198…` for this build only: the frontend build is not byte-reproducible (§ "Release `v4.2.2`"). The tag's tree equals `35848d7` plus this documentation commit |
| Runtime | Python 3.12 (`uv`), Node 22 (CI), PostgreSQL 16 |
| Verification | CI on PR #109, run 47528023235 on `35848d7`: backend **526 passed**, frontend build + lint green. Local Windows: 526 passed (`docs/logs/pytest-local-windows-2026-12-05.txt`, run 3). The CI run of the tag itself is recorded after tagging in `docs/logs/ci-runs-summary.md` |
| Rollback | revert to `v4.2.2`: code only, no schema or data change; reschedule then ignores the cutoff again |
| Decision | **CONDITIONAL**, as for `v4.2.2`. Still open: C12 (R-09); a clean checkout by a member other than the author (R-01, I-3); the peer review of CR-01 and CR-01a (I-1) |

**Tag CI of `v4.2.3`** (added after tagging): run 47529237420 on `7f21029` (the merge of PR #109,
tree = `35848d7` + the release-record commit). Backend **526 passed**, frontend build + lint green.
The `main` run 47529231765 was green too. Both are in `docs/logs/ci-runs-summary.md`. PR #109 was
merged by its author (Marek Tyl) with no review, like #108.

### Risk register at `v4.2.3` (2026-12-05) — the one current register

*Superseded on 2026-12-07 by § "Risk register at `v4.2.4`" at the end of this file. This table is kept as history.*

This table replaces the `v4.2.2` register and the register changes in § "Follow-up 2026-12-05
(3)". Earlier tables stay as written, as history. Same scale (B3/B4) and rule: an actual residual
is given only where the treatment was carried out and checked. The columns follow B5 (expected and actual
residual, acceptance, contingency, trigger).

Top three by actual residual:
- R-01 and R-09, both HIGH (6), NOT VERIFIED;
- R-05, MEDIUM (4).

| Risk | Category | Initial | Strategy | Treatment carried out (evidence) | Expected residual | Actual residual | Owner, next step | Acceptance & contingency | Trigger |
|---|---|---|---|---|---|---|---|---|---|
| R-01 one member holds most knowledge | People / Resources | HIGH (6) | MITIGATE | Planned treatment (2026-11-02): a clean run **and** a dry run by every member. The dry run was dropped with the oral defence (§ "Follow-up 2026-12-05 (3)"). Clean run so far: Marek Tyl on a second machine, 2026-11-29. He wrote CR-01, so for C09 step 5 this is still the author's run (I-3). Josef Glogar and Adam Mikoláš have not run it. Commit share (`git shortlog -sn --no-merges v4.2.3`): Adam Vrána 101 of 142, Marek Tyl 32 (two identities), Adam Mikoláš 9, Josef Glogar 0 | L=1, I=2 → LOW (2) | **NOT VERIFIED, HIGH (6)**. Overdue (due 2026-11-16) | Marek Tyl. Josef Glogar or Adam Mikoláš runs README § "Run" + tests on `v4.2.3` and records the result before the `final-submission` tag; the same run closes C09 step 5 and action P2 of the refreshed status report | Acceptance: Adam Vrána. Contingency: if no other member runs it before the tag, R-01 stays NOT VERIFIED and is reported as such (`SUBMISSION.md` §5) | a member cannot run the suite from the README |
| R-02 regression on a reported tag | Release / Operation | HIGH (6) | MITIGATE | CI on every PR, push to `main` and tag since 2026-11-02. The only red runs (2) were traced to a real defect and fixed above | L=1, I=2 → LOW (2) | **LOW (2)** | Adam Vrána | Acceptance: Adam Vrána. Contingency: a red run on a tag is reported as an open issue, never as Verified | any red run is recorded here, not re-run silently |
| R-03 clock-dependent tests | Technical / Quality | MEDIUM (4) | MITIGATE | Summer-clock run (2026-11-02); the two-clock defect found and fixed above, with regression tests; full suite 526/526 on `v4.2.3` code on a machine whose database clock drifts | L=1, I=2 → LOW (2) | **LOW (2)** | Adam Vrána | Acceptance: Adam Vrána. Contingency: a red date-dependent test is fixed like F2, never skipped | a failing test with an empty diff; the DST change 2027-03-28 |
| R-04 `transition()` relies on the caller's lock | Technical / Quality | MEDIUM (3) | ACCEPT | No new call site since `v4.1.2`: 12 `transition(` calls in `backend/src` plus one docstring line, then and now (CR-01a added a `check_cancellable` call, which reads and does not write). DD-T9 keeps the race test | L=1, I=3 → MEDIUM (3), accepted | **MEDIUM (3)**, accepted | Adam Vrána | Acceptance: Adam Vrána. Contingency: the exclusion constraint still guarantees BR-02 | a diff adds a `transition(` call site |
| R-05 spec ↔ code gaps (preconditions, other doors) | Scope / Requirements | MEDIUM (4) | MITIGATE | OP-01…06 sweep (2026-11-02); CR-01 added VE-04.9…04.12 (C09). The risk occurred once more: CR-01a, reschedule bypassed the cutoff, fixed in `v4.2.3`. The paths that free a slot were then listed and checked (§ "Follow-up 2026-12-05 (3)") | L=1, I=2 → LOW (2) | **MEDIUM (4)** until someone other than the author has reviewed that list | Marek Tyl | Acceptance: the whole team. Contingency: a gap that is found is fixed or listed as an open issue, as CR-01a was | a new endpoint that moves, frees or ends a reservation; a VE test that covers one court kind only |
| R-06 push service during a demo | External dependency | LOW (2) | ACCEPT | In-app inbox as contingency | L=2, I=1 → LOW (2) | **LOW (2)**, accepted | Adam Vrána | Acceptance: Adam Vrána. Contingency: show the outbox row and the delivery state instead | a push delivery in state `FAILED` |
| R-07 approval request without a deadline | Technical / Quality | MEDIUM (3) | MITIGATE | Check constraint + migration `0007` + 4 tests (`v4.2.1`, § "Follow-up 2026-12-05 — R-07 treated") | L=1, I=1 → LOW (1) | **LOW (1)** | Josef Glogar | Acceptance: Josef Glogar. Contingency: the database refuses the commit, so no request without a deadline is stored | an `IntegrityError` naming `reservation_pending_approval_has_deadline` |
| R-08 late push behind `SKIP LOCKED` | Release / Operation | LOW (2) | ACCEPT | ADR-005 design; one worker process | L=2, I=1 → LOW (2) | **LOW (2)**, accepted | Adam Mikoláš | Acceptance: Adam Mikoláš. Contingency: a skipped row stays `PENDING` and is sent in a later cycle | a second worker process |
| **R-09** C12 cannot be run in time | External dependency / Schedule | **HIGH (6)**: L=2 (no participant outside the team booked on 2026-12-05), I=3 (C12 is part of the graded final submission) | MITIGATE | Protocol, data kit and readback ready and piloted end to end with an AI agent on 2026-12-05 (`docs/validation-plan.md`, `docs/c12/`). A session needs one member and one participant for about 25 minutes | L=1, I=3 → MEDIUM (3) | **NOT VERIFIED, HIGH (6)** until a session is recorded | Marek Tyl | Acceptance: the whole team. Contingency: if no session happens, C12 is reported as NOT RUN, with the pilot as the only evidence; the pilot is not presented as validation | no session booked a week before the submission |

**Open issues (they already happened; not risks):**
- I-1: the peer review is PENDING for the CR-01 Change Card (PR #100) and its amendment CR-01a
  (PR #109). No PR from #100 on has a formal GitHub review.
- I-2: Josef Glogar's and Adam Mikoláš's approval of spec v0.4 is verbal only.
- I-3: no clean checkout by a member other than the author (C09 step 5); this is R-01's
  treatment.
- I-4: closed in `v4.2.2` (the audit-listener defect).
- I-5: `/health` does not check the database (C10, accepted).
- I-6: the contributions are uneven. Josef Glogar has no commit of his own in the repository, and
  his work (reviews, approvals, the C06 assessment of another team) is outside git. This is
  recorded, not treated: it cannot be changed after the fact.

### Follow-up 2026-12-05 (4) — after the `v4.2.3` review (documentation only)

A third read-only review of `v4.2.3` found no defect in the code. It confirmed that CR-01a is
complete: it found no other player path that frees a `CONFIRMED` slot. It found the following
documentation inconsistencies, now corrected on `main` (no code change, so no new release):
- One register: § "Risk register at `v4.2.3`" above consolidates the `v4.2.2` table and the
  changes from Follow-up (3). Every pointer now names it.
- DD: § "Amendment (2026-12-05): `check_cancellable` has a second caller" in
  `docs/architecture-and-decisions.md` (D7 said "Called by the Cancel operation").
- Status report:
  - Slide 04 showed R-03 (actual LOW) among the top three. It now shows R-05, actual MEDIUM (4).
    The top three by actual residual are R-01, R-09 and R-05.
  - On slide 03, "Verification gap closure" was planned for Josef Glogar by 14.11. It was done
    by Adam Vrána (2.11.) and Marek Tyl (5.12.), so it is now AMBER, not GREEN.
  - Slide 05 P2 targets `v4.2.3`.
- Part A:
  - the exception is `TransitionRejected`, not `TransitionError`;
  - step 4 was re-run on `v4.2.3` code: 143 passed (`docs/logs/cp1-confirm-thread-v4.2.3.txt`).
- `SUBMISSION.md` and `docs/project-state.md` lead with the `v4.2.3` tag run (526 passed). The C02
  test counts 43/38 are dated to when C02 closed; both files have 48 tests at `v4.2.3`.

### Follow-up 2026-12-05 (5) — AC-07 executed, the register in full B5 form, build reproducibility

The fourth read-only review (of `main` at `ceb8ca0`) found no defect in the code. It listed the
following gaps, now closed:
- **AC-07 had no executed evidence.** AC-07 (`docs/intent-and-change.md`, CR-01) and CR-01a say
  that the player's card hides Cancel and Reschedule inside the cutoff. The check now runs in a
  real browser: `docs/logs/ac07-ui-check-2026-12-05.txt`, script `docs/logs/ac07_ui_check.py`.
  - Setup: one throwaway player with two `CONFIRMED` bookings, made through the API that was
    restarted on `v4.2.3` code; the menus were read in headless Chrome.
  - Inside the cutoff (104 min before start), the menu has no Cancel and no Reschedule and shows
    "Can no longer be cancelled here: less than 2 h to the start. Contact the venue."
  - Outside it (about 26 h before start), the menu offers both.
  - Screenshots: `docs/logs/ac07-inside-cutoff.png`, `docs/logs/ac07-outside-cutoff.png`.
  - **AC-07: PASS** for the player's view. Not checked: the manager's view of a booking inside
    the cutoff. The API side of that is covered by VE-04.11 and CR-01a-2.
- **The current register lacked B5 columns.** § "Risk register at `v4.2.3`" now has, per row:
  - expected residual;
  - acceptance and contingency;
  - trigger.

  The values come from the original § "Risk Assessment" where they were set there. The R-01 row
  no longer counts Marek Tyl's run as "another member's" run, because he wrote CR-01; this
  matches I-3. It also names the action P2 of the refreshed report (P3 in the 2026-11-01
  numbering).
- **The `v4.2.3` wheel is shown to be byte-reproducible.** It was built twice: once on `35848d7`,
  and once on the tag `v4.2.3` in a fresh directory. Both builds gave sha256 `bfd75717…`
  (`docs/logs/release-build-v4.2.3.txt`). Both frontend builds also gave the same list hash
  `92854198…`, but only these two were compared, so the earlier statement for `v4.2.2` stands:
  the frontend is not known to be reproducible.
  - `docs/release-build.sh` now resolves a tag to its commit (`rev^{commit}`). It used to put the
    tag message into `SOURCE_DATE_EPOCH`.
- **Smaller corrections:**
  - `SUBMISSION.md` now points to the Confirm-thread run on `v4.2.3`;
  - the two sections both called "Follow-up 2026-12-05 (2)" are cited by their full titles;
  - `docs/project-state.md` lists A-01…A-07;
  - `docs/cp1-presented-2026-11-01/README.md` names `v4.2.3`.

### Follow-up 2026-12-06 — LMS cross-check, local re-run, documentation wiki

A pre-submission check by Adam Vrána with Claude Code, against the course LMS (course 460-4163/01,
read while signed in on 2026-12-06) and against `main` at `5fcc591` (`git diff v4.2.3 5fcc591 --
backend/src frontend/src` is empty).

- **Course copies match the LMS.** The LMS folders C03–C11 hold the files named in the source
  headers of `docs/course/C03.md` … `C11.md` (C03 v8/v10, C05 v4, C06 v4/v4-1, `C07_C08 …FINAL`,
  `C08_FINAL`, `C09 …PODROBNE`, C10, C11). Sampled sentences from each file were found verbatim in
  the matching `docs/course/` file. The C12 folder holds only `SWI_Final_Submission_Students.zip`,
  which is the source of `docs/course/C12.md` and `final-submission.md`. Nothing newer was found.
  The LMS also has lectures L01–L11 and a practice exam; neither is a project assignment.
- **Deadline.** LMS assignment "Odevzdání projektu" in S. Štolfa's section (our group C/04): opened
  2026-11-30, **due Wednesday 2026-12-09 00:00**. On 2026-12-06 nothing was submitted yet and no
  grade or teacher comment is recorded. The forum "Oznámení" has no posts. This closes the planning
  gap that slide 03 of the refreshed status report showed ("termín LMS (gap)"). The report was
  re-dated 6.12.2026 with concrete dates and leftover template markers were removed. No status,
  owner or evidence changed (`docs/cp1-final-2026-12/README.md`).
- **Local re-run (Linux, Docker PostgreSQL 16, `5fcc591`):** `cd backend && uv run pytest -q` →
  `526 passed, 2 warnings in 708.45s`; `cd frontend && npm ci && npm run build && npm run lint` →
  built, lint exit 0 with only the four known `only-export-components` warnings. Same count as the
  `v4.2.3` tag run in CI. This was run by Adam Vrána, so it does **not** close I-3 / C09 step 5,
  which needs a member other than the author.
- **References checked mechanically.** Every backticked repository path and test name in
  `SUBMISSION.md`, the READMEs and `docs/*.md` resolves. The only misses are names recorded as
  historical: the TC-C08-02 test name "at `8ee64a2`" and a removed component in `CHANGELOG.md`.
  `.claude/scripts/check-project-state.sh`: structure OK.
- **GitHub state.** No open PR; the last CI runs on `main` are green; PR #100 still has no comment
  or review (I-1 unchanged).
- **Documentation wiki added: `docs/wiki/`.** A Czech reader's guide: grading criteria → evidence,
  quick start, architecture on one page, the Confirm thread from goal to test, C01–C12, a glossary
  of the ID families. It links and restates no counts or statuses. Every link and heading anchor
  was checked by a script that builds the same heading anchors as GitHub.
- **Still open, for people, not code:** C12 session (R-09); clean checkout by Josef Glogar or Adam
  Mikoláš (R-01, I-3); peer-review comment on PR #100 (I-1); then the `final-submission` tag and
  the ZIP (`SUBMISSION.md` §1).

### Follow-up 2026-12-06 (2) — G-01 was closed in September; the closure was not recorded

- **G-01 is closed.** The gap recorded under "Evidence C02" (the day-view availability ignores
  facility blocks) was fixed by PR #52, commit `9f80d51` (2026-09-22): `GET
  /courts/{court_id}/availability` (`get_court_availability` in `backend/src/reservations/api/courts.py`)
  returns facility-block ranges next to the reservations, with a test in
  `backend/tests/test_courts_api.py`. Checked again in the current code on 2026-12-06.
- **What went wrong:** the fix was recorded only in that PR and `CHANGELOG.md`; this file, the
  glossary (`docs/wiki/06-glosar.md`) and `SUBMISSION.md` kept calling G-01 an open gap. Both now
  say it is closed. The day view itself stays outside the specification baseline (spec §9); OP-02
  is the interval verdict `GET /courts/{court_id}/availability/check`.
- The entry under "Evidence C02" is left as written (append-only); this note supersedes it.

### Follow-up 2026-12-07 — every function documented; the audit that found defects

- **Trigger.** The teacher criticised undocumented functions and methods. On `main` before PR #115,
  157 of 635 backend nodes (modules, classes, functions, methods) and 33 of 166 frontend exports
  had a docstring/JSDoc.
- **Documentation (PR #115).** Every backend module, class, function and method and every frontend
  module, component, hook, function and type now has one, saying what it does, its preconditions,
  error codes, side effects and rule IDs. The source changes in that PR were checked to be
  documentation only: the Python AST with docstrings removed, and the TypeScript source with
  comments and whitespace removed, are identical to `main` for every changed file. Wiki pages
  `docs/wiki/07-api.md`, `08-backend.md` and `09-frontend.md` are generated from the docstrings by
  `docs/wiki/gen-code-reference.py`; CI job `docs` (`--check`) fails on an undocumented symbol.
- **Audit.** While documenting, the agents that wrote the docstrings, one read-only code-quality
  review and one read-only documentation-vs-code review reported defects. The documentation errors
  were corrected in PR #115 (list in `CHANGELOG.md` § 4.2.4 "Documentation"). The code defects are
  fixed in release `v4.2.4` (below); each backend fix got a regression test written first and seen
  to fail. Findings that were checked and found not to be defects, or left as they are, are named in
  the release record.
- **R-04 metric.** The trigger "a diff adds a `transition(` call site" was counted with a text
  search, which the new docstrings now inflate. Counted on the syntax tree instead (calls named
  `transition`): 12 at `v4.2.3`, 12 at `v4.2.4`. No new call site.
- **R-03 occurred once more.** A full run that crossed midnight failed
  `test_ve_01_12_a_closed_weekday_takes_no_bookings`: the test computed the weekday at import time.
  It passed on re-run. The same pattern was in `test_pricing_api.py`. Both now compute it at call
  time (in `v4.2.4`). This is a test defect, not a product defect.

### Release `v4.2.4` (2026-12-07)

Patch on top of `v4.2.3`: the defects from the audit above (`CHANGELOG.md` § 4.2.4). The final
submission is built on it.

| Item | Value |
|---|---|
| Versions | backend 0.5.3 → **0.5.4**; frontend 4.2.1 → **4.2.2** |
| Schema | Alembic head **`0007_pending_approval_deadline`**, unchanged (no model or migration change) |
| Locked dependencies | sha256 as stored in git: `backend/uv.lock` `7582077f269cdf30…`, `frontend/package-lock.json` `e4708bdc5d19b897…`. Only the projects' own version fields changed |
| Built artifacts | `docs/release-build.sh 22cc8ce` (output in `docs/logs/release-build-v4.2.4.txt`). Backend wheel `reservations-0.5.4-py3-none-any.whl` sha256 `6a9420f039b604766835af49c438609280fa732bbdb612c911a492435d4752c1`. Frontend `dist/` list hash `522691ef…` for this build only (not byte-reproducible, § "Release `v4.2.2`") |
| Runtime | Python 3.12 (`uv`), Node 22 (CI), PostgreSQL 16 |
| Verification | Local (Linux, PostgreSQL 16) on the release-candidate code: **558 passed** in 689 s; frontend `tsc -b`, build and lint green; `gen-code-reference.py --check` complete. CI on PR #116, run 47718827563 on `4f661be`: backend **558 passed**, frontend build + lint and the `docs` job green. The CI run of the tag itself is recorded after tagging in `docs/logs/ci-runs-summary.md` |
| Booking paths touched (R-05 trigger) | Waitlist accept now runs Create's booking-window, opening-hours and facility-block checks; join-request accept re-checks that the game is open; weekly series and weekly facility blocks are computed in venue-local time and every series occurrence is checked against opening hours. OP-01…OP-06 themselves are unchanged; all VE and DD tests pass |
| Not changed, by decision | check-in has no time guard (fulfilment is outside the baseline, spec §9); the long functions listed by the review stay as they are; the shadcn `ui/` re-exports and the six `only-export-components` lint warnings stay (the usual context/variant pattern) |
| Rollback | revert to `v4.2.3`: code only, no schema or data change |
| Decision | **CONDITIONAL**, as for `v4.2.3`. Still open: C12 (R-09); a clean checkout by a member other than the author (R-01, I-3); the peer review of CR-01 and CR-01a (I-1) |

The risk register at `v4.2.3` stays the one current register: no risk, status or owner changes
with `v4.2.4`. R-03 occurred and was handled as its contingency says (above); R-04 has no new call
site; R-05's trigger fired (paths that free or book a slot changed) and the paths are covered by
the regression tests named in the commit and the `CHANGELOG.md` entry.

**Tag CI of `v4.2.4`** (added after tagging): run 47719899687 on `587e9aa` (the merge of PR #117,
tree = PR #116 + the release-record commit). Backend **558 passed**, frontend build + lint and the
`docs` job green. Summary in `docs/logs/ci-runs-summary.md`.

### Follow-up 2026-12-07 (2) — C12 exploratory session; R-09 partly treated

- **What ran.** 2026-12-06 23:00 – 2026-12-07 ~01:10, Discord with shared screens: three people
  outside the team (P1, P2 as players, P3 as venue manager; students of other teams, proxies),
  Josef Glogar as admin, on `main` = `a6422f5` (code `v4.2.3`). P1 set the application up alone
  from the README on Windows 11. Record, findings, decision and limitations:
  `docs/validation-plan.md` § "Provedené sezení 2026-12-06". Source: two matching minutes by Adam
  Vrána and Adam Mikoláš.
- **What it does not show.** It deviates from the prepared protocol (free use instead of tasks
  A1/A2; the deviation was not written down beforehand) and stored state was **not** read back,
  which C12 §2 requires for any claim that a reservation was completed. A claim in the minutes that
  "test e-mails arrived" is not about Courtly, which sends no e-mail; P1 tried a mail sender of
  his own.
- **R-09 (C12 not executed):** partly treated. A session with people outside the team took place,
  so the risk "no participant" did not occur; the residual is the missing readback and the
  unrun method-A session. Actual residual stays **NOT VERIFIED** until one of them is done. The
  register at `v4.2.3` is otherwise unchanged.
- **R-01 / I-3 unchanged.** Josef Glogar took part as admin on P1's instance; he did not run the
  suite from a clean checkout. P1's setup from the README is evidence that the README works for an
  outsider, not a run by a team member.

### Follow-up 2026-12-07 (3) — clean checkout by a member other than the author (C09 step 5, R-01, I-3)

- **What ran.** Josef Glogar (not the author of CR-01 or CR-01a) made a **new clone** on macOS,
  followed the README and ran the backend suite: `558 passed, 2 warnings in 692.13s (0:11:32)`.
  He reports that the frontend steps passed as well. Reported by him to the team on 2026-12-07.
- **Version.** He did not send the commit hash. 558 is the count of `v4.2.4` (and of `main` after
  it; `v4.2.3` has 526), so the run was on `v4.2.4` or a later documentation-only commit.
- **What is evidence and what is report.** The pytest summary line is his output. The frontend
  result and "no help needed" are his report, not output we have.
- **Effect.** I-3 / C09 step 5 is closed: a member other than the author reproduced the suite from
  a clean clone. R-01's treatment (a clean run by another member) is carried out; actual residual
  **LOW (2)**, as the register expected. Machines now covered: macOS (Josef Glogar), Windows 11
  (P1 in C12, and Marek Tyl on 2026-11-29), Linux (Adam Vrána).

### Follow-up 2026-12-07 (4) — peer review of CR-01 (I-1), after implementation

Adam Mikoláš reviewed the Change Card on PR #100 on 2026-12-07 (review 6227259529, state
`COMMENTED`). It challenges A-07 (the 2 h value: `MIN_LEAD_MINUTES` and `WAITLIST_OFFER_MINUTES`
are 15 min and `REMINDER_LEAD` is also 2 h — all three checked in `rules.py`), the manager path
for illness, and the role-based manager exemption. Summary and status:
`docs/intent-and-change.md` § "Peer review (2026-12-07)". The review came after the change was
implemented and released; the record says so. **I-1 closed** (a challenging review exists); A-07
is now recorded as challenged, with points 1–3 open as follow-ups and no behaviour change.

### Follow-up 2026-12-07 (5) — C12 method-A session with readback; R-09 treated

- **What ran.** 2026-12-07 21:48–21:57, in person, on Marek Tyl's notebook (Windows 11), commit
  `d23d625` (code = `v4.2.4`). One participant outside the team who had never seen Courtly (P1, a
  friend of Marek Tyl, proxy player), tasks A1 and A2 from card A, then questions B2 and B3,
  exactly as chosen in `docs/validation-plan.md` § "C12" on 2026-11-30. Fresh database, seed and
  `docs/c12/c12_kit.py prepare 1` before the session (`docs/logs/c12-prepare-2026-12-07.txt`).
- **Result.** A1: Create → Confirm without help in ~3 min; readback 6 min later: Tennis Court 1,
  2026-12-09 18:00–19:00, `CONFIRMED`, history CREATED → CONFIRMED. A2: cancelled without help in
  ~3 min after a dead end ("View card" in the side panel; the cancel action is only under "More
  actions"); readback: `CANCELLED`, history CREATED → CONFIRMED → CANCELLED, the slot is free
  again. The participant's "done" matched the stored state in both tasks. Output unchanged:
  `docs/logs/c12-readback-2026-12-07.txt`; raw notes: `docs/logs/c12-session-notes-2026-12-07.md`;
  record, findings, decision and limitations: `docs/validation-plan.md` § "C12", table "Záznam".
- **What it does not show.** One participant, a friend of a team member; B2/B3 were recorded as
  the facilitator's paraphrase, not verbatim; times are the times the dictation arrived. Nothing
  about capacity, concurrency across machines or long-term use. The approval path (B3) was not
  part of the tasks.
- **R-09 (C12 not executed): treated.** A session by the prepared protocol, with readback of the
  stored state, is recorded. The risk can no longer occur; it is closed in the register below. The
  readback from the instance of the 2026-12-06 session was not obtained; that session stays as
  recorded (no readback).
- **Correction.** `docs/validation-plan.md` said that the amendment of 2026-12-07 (version
  `v4.2.4`) was "written before the session". Its commit `22cc8ce` is from 00:43, i.e. during the
  exploratory session of 2026-12-06 (23:00–01:10), which ran on `v4.2.3`. It was written before the
  method-A session of 2026-12-07 only; the text now says so.

### Risk register at `v4.2.4` (2026-12-07) — the one current register

This table replaces the `v4.2.3` register and the register changes in the follow-ups of
2026-12-07 (2)–(5). Earlier tables stay as written, as history. Same scale (B3/B4) and rule: an
actual residual is given only where the treatment was carried out and checked. Columns as B5.

Top three by actual residual:
- R-05, MEDIUM (4);
- R-04, MEDIUM (3), accepted;
- R-01, R-02, R-03, LOW (2) each.

| Risk | Category | Initial | Strategy | Treatment carried out (evidence) | Expected residual | Actual residual | Owner, next step | Acceptance & contingency | Trigger |
|---|---|---|---|---|---|---|---|---|---|
| R-01 one member holds most knowledge | People / Resources | HIGH (6) | MITIGATE | Clean run by a member other than the author: Josef Glogar, new clone on macOS, 558 passed (§ "Follow-up 2026-12-07 (3)"; commit not sent, the count matches `v4.2.4`). The planned dry run by every member was dropped with the oral defence. Commit share (`git shortlog -sn --no-merges v4.2.4`): Adam Vrána 107, Marek Tyl 35 (two identities), Adam Mikoláš 9, Josef Glogar 0 | L=1, I=2 → LOW (2) | **LOW (2)** *(→ MEDIUM (3) on 2026-12-08, § "Follow-up 2026-12-08"; → LOW (2) the same day, § "Follow-up 2026-12-08 (10)")* | Marek Tyl. None before submission | Acceptance: Adam Vrána. Contingency: README § "Run" is the reproduction path; an outsider also followed it (C12, 2026-12-06) | a member cannot run the suite from the README |
| R-02 regression on a reported tag | Release / Operation | HIGH (6) | MITIGATE | CI on every PR, push to `main` and tag; tag CI of `v4.2.4` green, 558 passed (run 47719899687) | L=1, I=2 → LOW (2) | **LOW (2)** | Adam Vrána | Acceptance: Adam Vrána. Contingency: a red run on a tag is reported as an open issue, never as Verified | any red run is recorded here, not re-run silently |
| R-03 clock-dependent tests | Technical / Quality | MEDIUM (4) | MITIGATE | As at `v4.2.3`; it occurred once more in the `v4.2.4` audit and was handled as its contingency says (§ "Release `v4.2.4`") | L=1, I=2 → LOW (2) | **LOW (2)** | Adam Vrána | Acceptance: Adam Vrána. Contingency: a red date-dependent test is fixed like F2, never skipped | a failing test with an empty diff; the DST change 2027-03-28 |
| R-04 `transition()` relies on the caller's lock | Technical / Quality | MEDIUM (3) | ACCEPT | No new call site in `v4.2.4` (§ "Release `v4.2.4`"). DD-T9 keeps the race test | L=1, I=3 → MEDIUM (3), accepted | **MEDIUM (3)**, accepted | Adam Vrána | Acceptance: Adam Vrána. Contingency: the exclusion constraint still guarantees BR-02 | a diff adds a `transition(` call site |
| R-05 spec ↔ code gaps (preconditions, other doors) | Scope / Requirements | MEDIUM (4) | MITIGATE | As at `v4.2.3`. The trigger fired in `v4.2.4` (paths that book or free a slot changed: waitlist accept, join-request accept, weekly series); covered by the regression tests named in `CHANGELOG.md` § 4.2.4. The list of paths that free a slot has still not been reviewed by someone other than its author | L=1, I=2 → LOW (2) | **MEDIUM (4)** until that review | Marek Tyl | Acceptance: the whole team. Contingency: a gap that is found is fixed or listed as an open issue, as CR-01a was | a new endpoint that moves, frees or ends a reservation; a VE test that covers one court kind only |
| R-06 push service during a demo | External dependency | LOW (2) | ACCEPT | In-app inbox as contingency | L=2, I=1 → LOW (2) | **LOW (2)**, accepted | Adam Vrána | Acceptance: Adam Vrána. Contingency: show the outbox row and the delivery state instead | a push delivery in state `FAILED` |
| R-07 approval request without a deadline | Technical / Quality | MEDIUM (3) | MITIGATE | Check constraint + migration `0007` + 4 tests (`v4.2.1`) | L=1, I=1 → LOW (1) | **LOW (1)** | Josef Glogar | Acceptance: Josef Glogar. Contingency: the database refuses the commit | an `IntegrityError` naming `reservation_pending_approval_has_deadline` |
| R-08 late push behind `SKIP LOCKED` | Release / Operation | LOW (2) | ACCEPT | ADR-005 design; one worker process | L=2, I=1 → LOW (2) | **LOW (2)**, accepted | Adam Mikoláš | Acceptance: Adam Mikoláš. Contingency: a skipped row stays `PENDING` and is sent in a later cycle | a second worker process |
| R-09 C12 cannot be run in time | External dependency / Schedule | HIGH (6) | MITIGATE | Exploratory session 2026-12-06 (no readback) and the method-A session 2026-12-07 with readback, A1 and A2 successful (§ "Follow-up 2026-12-07 (5)") | L=1, I=3 → MEDIUM (3) | **CLOSED**: the event can no longer occur | Marek Tyl | — | — |

**Open issues (they already happened; not risks):**
- I-1: closed 2026-12-07 — the CR-01 Change Card has a challenging peer review (§ "Follow-up
  2026-12-07 (4)"), but it came after implementation and release, and A-07 (the 2 h value) is now
  challenged and open for a team decision. CR-01a (PR #109) has no separate review.
- I-2: Josef Glogar's and Adam Mikoláš's approval of spec v0.4 is verbal only.
- I-3: closed 2026-12-07 (clean checkout by Josef Glogar).
- I-4: closed in `v4.2.2`.
- I-5: `/health` does not check the database (C10, accepted).
- I-6: the contributions are uneven (see R-01's commit share); recorded, not treated.
- I-7 (new, from C12 on 2026-12-07): cancelling is only under "More actions"; the participant
  first tried the side panel and "View card". UX finding, no change before submission.

### Release `v4.2.5` (2026-12-07)

Patch on top of `v4.2.4`: defects found by a multi-agent browser simulation (four Claude agents in
Google Chrome as two players, a venue manager and an admin, at the same time, on a local instance of
`v4.2.4`). The simulation is **not C12** (no human participant) and its write-up was not kept; what
it found is fixed here (`CHANGELOG.md` § 4.2.5).

| Item | Value |
|---|---|
| Versions | backend 0.5.4 → **0.5.5**; frontend 4.2.2 → **4.2.3** |
| Runtime | Python 3.12 (`uv`), Node 22 (CI), PostgreSQL 16 *(row added 2026-12-08; it was missing)* |
| Schema | Alembic head **`0007_pending_approval_deadline`**, unchanged (no model or migration change) |
| Locked dependencies | sha256 as stored in git: `backend/uv.lock` `3f3ca04839a1dc0c…`, `frontend/package-lock.json` `ca46b71634de0afb…`. Only the projects' own version fields changed |
| Built artifacts | `docs/release-build.sh ab2bf6d` (output in `docs/logs/release-build-v4.2.5.txt`). Backend wheel `reservations-0.5.5-py3-none-any.whl` sha256 `f2363d55c2893526dd23b08b62b51bf7f5173da783a1ef0ef1cc489b89818c98`. Frontend `dist/` list hash `e41a2aa4…` for this build only (not byte-reproducible, § "Release `v4.2.2`") |
| Main defect | the chat WebSocket held its `get_db` session (`idle in transaction`) while open; 15 open tabs exhausted the pool (5 + 10) and the whole API returned 500 after 30 s. Observed live: `pg_stat_activity` 15 × `idle in transaction`, 137 × 500 in the backend log, ~17 min of unusable API. Regression test `test_an_open_websocket_holds_no_database_connection` (failed before the fix) |
| Other backend fix | the catch-all 500 now runs inside `CORSMiddleware` (`UnhandledErrorMiddleware`), a pool timeout is a 503; tests `test_an_unhandled_500_still_carries_cors_headers`, `test_an_exhausted_connection_pool_is_a_503_with_cors_headers` (both failed before) |
| Frontend | no sign-out on a non-401 `/auth/me` failure (error screen + retry), 20 s request timeout, socket closed on token change, reservation lists refetched on a new notification, `?start=` validated against the day's free slots, small UI fixes. No automated frontend suite (known gap); `tsc -b`, build and lint green |
| Verification | Local (Linux, PostgreSQL 16) on the release-candidate code: **561 passed** in 791 s (558 + 3 new); frontend build + lint green (only the known `only-export-components` warnings); `check-project-state.sh` OK. CI on PR #122, run 47921838757 on `ab2bf6d`: backend and frontend jobs green. The CI run of the tag itself is recorded after tagging in `docs/logs/ci-runs-summary.md` |
| Not changed, by decision | the dev-only demo-accounts panel on `/login` (shown by `npm run dev`, which the C12 protocol uses); a venue manager may list all users and promote players to manager (`admin.py`, documented); venues cannot be deleted, only deactivated; check-in has no time guard (as in `v4.2.4`) |
| Rollback | revert to `v4.2.4`: code only, no schema or data change |
| Decision | **CONDITIONAL**, as for `v4.2.4`; C12 with a human participant is still open (R-09) |

**Tag CI of `v4.2.5`** (added after tagging): run 47925846362 on `a79f133` (the merge of PR #122;
code identical to the built candidate `ab2bf6d`). Backend **561 passed**, frontend build + lint and
the `docs` job green. Summary in `docs/logs/ci-runs-summary.md`.

### Follow-up 2026-12-07 (6) — two more C12 participants (P4, P5), method A with readback

- **What ran.** 22:27–22:44, in person on Adam Vrána's notebook (Linux), commit `d23d625` (code
  `v4.2.4`), clean database, seed and `c12_kit.py prepare` before each participant. **P4** had never
  seen the application; **P5** is P1 of the 2026-12-06 session and knew it (a deviation, the reason
  P4 was added). Facilitator Adam Vrána; Claude recorded what he relayed during the session.
  Record with verbatim statements: `docs/validation-plan.md` § "C12", "Další sezení metodou A";
  readback unchanged except for a participant header: `docs/logs/c12-readback-2026-12-07-p4-p5.txt`.
- **Result.** A1 and A2 without help for both, each task under a minute; the readback shows
  `CONFIRMED` / `CANCELLED` with the expected histories and the volleyball slot free. What each
  participant said matched the stored state in all four tasks. P4 found "Cancel" without a dead
  end because he had opened "⋯" out of curiosity during A1, so I-7 is neither repeated nor
  refuted.
- **Register.** Unchanged (R-09 already closed in § "Risk register at `v4.2.4`"); the C12 evidence
  is now three participants in method A (P1, P4 new to the app; P5 not).
- **`v4.2.5`.** Merged at 22:41, during P4's session; the running instance did not load it.
  The note "C12 with a human participant is still open (R-09)" in § "Release `v4.2.5`" was written
  in parallel with § "Follow-up 2026-12-07 (5)" and is superseded by it.

### Release `v4.2.6` (2026-12-08)

| Item | Value |
|---|---|
| Versions | backend 0.5.5 → **0.5.6** (docstrings, comments and one test; no behaviour change); frontend 4.2.3 → **4.2.4** |
| Runtime | Python 3.12 (`uv`), PostgreSQL 16; Node 22 in CI, Node 24.18 for the release build (`docs/logs/release-build-v4.2.6.txt`) |
| Schema | Alembic head **`0007_pending_approval_deadline`**, unchanged |
| Locked dependencies | sha256 as stored in git: `backend/uv.lock` `908d210d80f77b0c…`, `frontend/package-lock.json` `47dc01de54ee3bec…` (only the projects' own version fields changed) |
| Built artifacts | `sh docs/release-build.sh bfed292 <dir>`, two runs in fresh directories (output in `docs/logs/release-build-v4.2.6.txt`). Backend wheel `reservations-0.5.6-py3-none-any.whl` sha256 `b56e0638b4894117f223125cdb7758b804329bf9f74fee851b4278b37ba559a6`, frontend `dist/` list hash `dc79d6a6d29947448557ec25c40766e81e38205532eb88d8c091294c604f6ab0` (75 files), the same in both runs (same machine; `dist/` was not byte-identical across runs at `v4.2.2`, so its reproducibility is still not claimed). An earlier build of `64d2055` (frontend fix only, backend source identical to `v4.2.5`) gave `v4.2.5`'s wheel hash `f2363d55…` although its commit time differs: the wheel does not depend on `SOURCE_DATE_EPOCH` here. The hashes are for `bfed292`; the tag points to the merge commit, whose content under `backend/` and `frontend/` is the same. The script needs `git archive`, so it runs from a clone, not from the ZIP |
| Defect fixed | After "Confirm booking" (or "Confirm later"/close) the booking page showed "That time is no longer available" next to "Reservation confirmed": the `?start=` check of `v4.2.5` ran once more after the hold was cleared, and saw the player's own new booking as taken. Found by the team's walk-through of C12 tasks A1/A2 on `v4.2.5` (§ "Follow-up 2026-12-08"); fixed in `BookCourtPage.tsx`, checked in the browser for both paths; no automated frontend test exists |
| Also in this release | VE-03.6b (`test_spec_baseline.py`): Confirm‖Cancel inside the 2 h cutoff has one consistent outcome, 20 rounds; spec errata for CR-01b (the specified race outcome inside the cutoff; code behaviour unchanged); rule IDs in `rules.py` comments; duplicated comments folded into docstrings in `api/reservations.py` |
| Verification | Locally: `pytest -k ve_03_6` 2 passed; frontend build + lint green (only the known `only-export-components` warnings). Full suite in CI: PR #125 run 47941637298 on `1054f54` **562 passed**; tag `v4.2.6` run 47942686737 on `65ce2fe` (merge of PR #125; `backend/` and `frontend/` identical to the built candidate `bfed292`) **562 passed** (`docs/logs/ci-runs-summary.md`) |
| Rollback | revert to `v4.2.5`: code only, no schema or data change |
| Decision | **CONDITIONAL** for the scope of `SUBMISSION.md` §2; the remaining condition is the team decision on A-07 (the 2 h value), not functionality |

### Follow-up 2026-12-08 — independent review of the submission; team walk-through on `v4.2.5`; register changes

- **Review.** Four read-only reviewer agents graded the repository against
  `docs/course/final-submission.md` (one per group of criteria) on 2026-12-07/08. Their findings
  that held up when checked are corrected in this release and the documents it touches: the
  submitted version (`SUBMISSION.md` named `v4.2.4` while `main` held `v4.2.5`), stale counts and
  run ids, the C12 participant count in "Známá omezení", the spec's race wording after v0.4
  (a second missed impact of CR-01, recorded as amendment CR-01b in `docs/intent-and-change.md`, with the spec errata), the stale §6 traceability, "Designed: YES" for Create and
  Check Availability (now PARTLY, with what exists), H2 vs. the C05 structural view, the L1
  locator, the v0.4 approval date, part B's pointer in the CP1 package, the missing Runtime row
  and the unlogged CI run 47921838757 of `v4.2.5`.
- **Team walk-through on `v4.2.5`** (2026-12-07 ~23:40–23:58 Europe/Prague, Claude in Chrome, account
  `ucastnik3`, commit `9709694` = code `v4.2.5`; verification by the team, **not** C12
  validation). A1 and A2 as on card A: both done; readback
  `docs/logs/teamcheck-a1a2-v4.2.5-2026-12-07.txt` (Tennis Court 1 D 18:00 `CONFIRMED`, Volleyball
  `CANCELLED`; the extra rows are the re-check of the fix below). Found: the misleading "no longer
  available" toast after confirming (fixed in `v4.2.6`, I-9). After the fix the same path showed
  only "Reservation confirmed", and "Confirm later" no toast.
- **What C10 ran on.** Situations 1–3 ran before `v4.2.0` (`9ae1d79`, `e8847bc`); only the restart
  was re-run on 2026-12-05. `v4.2.5` changed the error path of situation 3 (the catch-all 500 now
  inside CORS; an exhausted pool is a 503); that change is covered by
  `test_an_unhandled_500_still_carries_cors_headers` and
  `test_an_exhausted_connection_pool_is_a_503_with_cors_headers`, not by a re-run of C10.
- **C12 participant labels.** P1–P3 of 2026-12-06 and P1 of the method-A session of 2026-12-07 are
  different people (the kit numbers accounts per session); P5 is P1 of 2026-12-06. The P4/P5
  record now has its prepare output and the facilitator's relayed notes as files
  (`docs/logs/c12-prepare-2026-12-07-p4-p5.txt`, `docs/logs/c12-session-notes-2026-12-07-p4-p5.md`).
  P5's B2/B3 answers show knowledge of the application; they are not counted as evidence of
  discoverability.
- **Register changes (the register at `v4.2.4` stays current with these):**
  - **R-01** actual residual **MEDIUM (3)** (L=1, I=3), not LOW (2): the clean run shows that a
    second member can reproduce the build, but it is his report without a log, and the
    concentration of knowledge (commit share above) is unchanged. Owner and contingency unchanged.
  - **R-02** evidence: tag CI of `v4.2.5` (run 47925846362) and of `v4.2.6` (`ci-runs-summary.md`).
  - **R-05** actual **MEDIUM (4)** = L=2, I=2 (the breakdown was missing).
  - **R-10 (new) BR-07/BR-08 checked without a lock at Create.** `booking_validation` counts
    active reservations and looks for a facility block, then inserts; two concurrent Creates by one
    player on different courts can exceed the limit of 3, and a Create racing a new facility block
    can produce a reservation inside the block. Category Technical / Quality; initial L=1, I=2 →
    LOW (2); strategy ACCEPT (the overlap of reservations, BR-02, is always enforced by the
    database; the window is milliseconds); owner Adam Vrána; contingency: the venue manager cancels
    the surplus reservation, a facility block can be re-applied; trigger: a player seen with more
    than 3 active reservations. Actual residual LOW (2), accepted.
  - **I-8 (closed in `v4.2.5`):** the API stalled after ~15 open chat tabs (pool exhaustion), seen
    in the multi-agent simulation (§ "Release `v4.2.5`").
  - **I-9 (closed in `v4.2.6`):** the misleading toast above.
  - **Top three by actual residual:** R-05 MEDIUM (4); R-01 MEDIUM (3); R-04 MEDIUM (3), accepted.
    The LOW (2) risks (R-02, R-03, R-06, R-08, R-10) are tied below them.

### Follow-up 2026-12-08 (2) — C12 method-A session on the submitted `v4.2.6` (P6)

- **What ran.** 2026-12-08 00:36–00:43, in person on Adam Vrána's notebook, commit `4025479`
  (code `v4.2.6`, the submitted release), clean database, seed, `c12_kit.py prepare 6`. **P6**: a
  pupil of the 7th grade of a primary school, outside the team, had never seen the application;
  a proxy player and a non-technical user; verbal consent, nothing identifying recorded. Record:
  `docs/validation-plan.md` § "C12", "Sezení metodou A na `v4.2.6`"; outputs unchanged
  `docs/logs/c12-prepare-2026-12-08-p6.txt`, `docs/logs/c12-readback-2026-12-08-p6.txt`; raw notes
  `docs/logs/c12-session-notes-2026-12-08-p6.md`.
- **Result.** A1 (Reserve slot → Confirm booking, ~20 s) and A2 ("⋯" → Cancel) without help; readback
  6 min after A1: `CONFIRMED` and `CANCELLED`, the volleyball slot free. What P6 said about the state
  matched it in both tasks. Three of his statements were relayed as the facilitator's paraphrase.
- **What it closes.** The gap "A1/A2 on `v4.2.5`/`v4.2.6` not validated by a user" (§ "Follow-up
  2026-12-08"): the screens changed in `v4.2.5`/`v4.2.6` were used by a new user without a problem.
  C12 now has four method-A participants (P1, P4, P6 new to the application; P5 not). Register
  unchanged (R-09 closed).

### Follow-up 2026-12-08 (3) — C10 situation 3 re-run on `v4.2.6`

- **Why.** Situation 3 (database outage during a write) ran on 2026-11-29, before `v4.2.0`; `v4.2.5`
  changed its error path (catch-all inside CORS, pool timeout → 503). The review asked for a re-run
  on the submitted code.
- **What ran.** 2026-12-08 00:56 CET, backend process from `4025479` (code `v4.2.6`), demo player,
  `POST /reservations` for Badminton Court 1, 2026-12-10 20:00–21:00, protocol of
  `docs/operations-trials.md` situation 3. Output: `docs/logs/c10-situation3-v4.2.6-2026-12-08.txt`.
- **Observed vs. expected.** During the outage: **503** `{"detail":"Service temporarily unavailable"}`
  in 22 ms with `access-control-allow-origin` and `x-request-id`; one `ERROR` line
  (`reservations.api Database unavailable on POST /reservations: AdminShutdown … request_id=…`,
  no DSN or password) and the access line with status 503 — **as expected**. After
  `docker compose start db` the same request created the reservation (`PENDING`); the readback
  shows exactly one reservation for the slot, created after the restart — nothing was written
  during the outage.
- **Deviations, recorded in the log.** The script's state check before the retry failed (wrong
  JSON key), so the "check before retry" step did not happen as written; the HTTP status line of
  the retry was cut off by the script (the body and the readback show the created reservation);
  the log's header and step 1 output were lost by a file truncation and re-entered verbatim.

### Follow-up 2026-12-08 (4) — A-07 answered; release decision READY

- **What.** The open points of the CR-01 peer review were answered on 2026-12-08 by Adam Vrána as a
  comment on PR #100 (https://github.com/tylmarek1/C01/pull/100#issuecomment-7500501816); record in `docs/intent-and-change.md` § "Team response to the peer
  review (2026-12-08)". A-07 (2 h) is kept with a trigger; the reminder firing exactly at the cutoff
  is accepted as a valid finding.
- **Register.** New open issues: **I-10** the reminder (`REMINDER_LEAD` = 2 h) arrives when the
  player can no longer cancel — follow-up: move it before the cutoff; **I-11** the cutoff message
  says "contact the venue" without a contact — follow-up: show it. Neither is fixed before
  submission, so that the submitted `v4.2.6` stays the version C12 validated.
- **Release decision.** The only remaining condition of the CONDITIONAL decision since `v4.2.3`
  was the open A-07; with it answered the decision for the scope of `SUBMISSION.md` §2 is
  **READY** (Adam Vrána, who submits for the team), with the limitations listed there.

### Follow-up 2026-12-08 (5) — retrospective code review of PR #102 (C09 step 3)

- **What.** PR #102 (CR-01 implementation, author Marek Tyl) was merged by Adam Vrána on 2026-11-30
  after green CI **without a review**. Adam Vrána reviewed its source diff on 2026-12-08, after merge
  and release: `docs/logs/pr102-retrospective-review-2026-12-08.md`. Not posted on GitHub at the time
  of writing.
  *Later the same day:* posted on PR #102 as a review comment by Adam Vrána on 2026-12-08 07:30 UTC
  (https://github.com/tylmarek1/C01/pull/102#pullrequestreview-6236047363), same text as the file.
  It remains a retrospective review; it does not change that the PR merged without one.
- **Result.** The cutoff boundary (`now >= start - CANCEL_CUTOFF` refused), the manager exemption via
  `manages_venue`, the frontend mirror and the C10 outage handler match BR-03 v0.4 and the Change
  Card. Findings: the reschedule bypass (later CR-01a, `v4.2.3`), the race outcome inside the cutoff
  (CR-01b, `v4.2.6`), the duplicated 2 h constant in `slots.ts` (kept, backend is the enforcement),
  the reminder at the cutoff (I-10), the cutoff message without a contact (I-11).
- **What it does not change.** C09 asks for the review before the merge; this one came after it and
  is recorded as retrospective. Findings 1 and 2 are exactly what a review before merge should have
  caught.

### Follow-up 2026-12-08 (6) — logged clean checkout of `f611852` (code = `v4.2.6`); I-12

- **What ran.** 2026-12-08 01:50–02:01 CET, Adam Vrána's machine (Linux), through Claude Code at his
  request: `git clone https://github.com/tylmarek1/C01.git`, `git checkout final-submission`
  (then at `f611852`, clean tree; the tag was later moved to the commit that records this run, with the same code under `backend/`, `frontend/` and `.github/` *(Correction 2026-12-08: the tag was later moved again, to `79f1759`; against `f611852`, `backend/src`, `frontend/` and `.github/` are unchanged, and `backend/tests` gains only two test docstrings (`abb87a0`))*), then README § "Run" step by step (port 5432 was taken, so the
  documented `POSTGRES_PORT=55432` variant). Backend `uv run pytest -q`: **562 passed** in 625 s;
  frontend `npm ci`, `npm run build`, `npm run lint`: green (6 known warnings). Full output with
  versions: `docs/logs/clean-checkout-final-submission-2026-12-08.txt`.
- **What it closes.** C09 step 5 asks for a clean run by a member other than the author of the
  change. Adam Vrána is not the author of CR-01 (PR #102, Marek Tyl); unlike Josef Glogar's reported
  run (§ "Follow-up 2026-12-07 (3)"), this one has the commit, the commands and the output.
- **What it does not change.** R-01 is about knowledge concentrated in one member, and Adam Vrána
  is that member (most commits); a run by him does not spread knowledge. R-01 stays MEDIUM (3).
- **I-12 (new, found by this run):** `npm audit --omit=dev` reports two advisories in runtime
  dependencies, `react-router` 7.x (high: a DoS in server-side rendering and a prototype pollution
  in the vendored turbo-stream deserializer used by framework-mode data loading) and
  `react-router-dom` (moderate, through it). Courtly uses React Router as a client-side SPA router
  without SSR or framework-mode loaders, so neither path is used; the upgrade is a follow-up after
  submission (a dependency change now would leave the submitted `v4.2.6` unvalidated). The other
  17 advisories are in dev-only tooling.

### Follow-up 2026-12-08 (7) — written approvals of spec v0.4 (I-2 closed); PR #102 review posted

- **I-2 closed.** Adam Mikoláš (M1ko20, 2026-12-08 07:30 UTC,
  https://github.com/tylmarek1/C01/pull/100#issuecomment-7509612900) and Josef Glogar (Pepanoss,
  08:09 UTC, https://github.com/tylmarek1/C01/pull/100#issuecomment-7510486383) each approved spec v0.4 including the CR-01b errata in a comment on PR #100 from
  their own accounts, replacing the verbal approvals recorded on 2026-12-05 (`specification.md` §11).
- The retrospective review of PR #102 (follow-up (5)) is posted on GitHub; see the note there.

### Follow-up 2026-12-08 (8) — P6: guardian consent

- Adam Vrána (facilitator of the P6 session) stated in a Claude Code session on 2026-12-08 that
  P6's parent gave full verbal consent to the participation and the anonymous record. Recorded on
  that statement; there is no written consent. Nothing identifying about P6 is in the repository.

### Follow-up 2026-12-08 (9) — C12 method-A session with a stranger on `v4.2.6` (P7)

- **What.** A method-A session with P7, a university student of another programme who does not take
  SWI, had never seen Courtly and did not know anyone in the team (approached by Adam Vrána in
  person, first meeting). Commit `9d45f82` (code `v4.2.6`), clean DB, kit `prepare 7`, D = 2026-12-10.
  Record: `validation-plan.md` § "Sezení metodou A na `v4.2.6`, 2026-12-08 (P7)"; logs
  `docs/logs/c12-*-2026-12-08-p7.*`.
- **Result.** A1 and A2 succeeded without help; the readback at 09:54 shows Tennis Court 1
  `CONFIRMED` and Volleyball Court `CANCELLED` with the slot free, matching what P7 said.
- **Effect on the register.** The weakness "all C12 participants are acquaintances" (proxy bias) is
  reduced: one participant of five is a stranger to the team. Limits: one person, statements in the
  facilitator's paraphrase.

### Follow-up 2026-12-08 (10) — logged clean checkout by Josef Glogar; R-01

- **What.** Josef Glogar (not the author of CR-01) cloned the repository fresh on his Mac, checked
  out `final-submission` (then `cedf11a`, code `v4.2.6`) and ran the commands from the README with
  output captured by `tee`. He sent the file to Adam Vrána; it is committed unchanged as
  `docs/logs/clean-checkout-josef-2026-12-08.txt` (commit, last lines of pytest and of the build).
- **Result.** `562 passed, 2 warnings in 1066.16s`; frontend build passed. The bundle name in his
  output (`index-CkzVziaK.js`, 473.04 kB) is identical to a local build of the same code on
  Adam Vrána's Linux machine the same day, so it is the same source.
- **Register.** I-3 (clean checkout by another member without a log) closed. **R-01** (knowledge
  concentrated in one member) **MEDIUM (3) → LOW (2)**: two members other than the author have now
  built and tested the project from a clean clone with logs, on Linux and macOS.
  *Correction (same day): only Josef Glogar's logged run counts for R-01, because Adam Vrána is the
  main contributor (see (6)). It removes the "no log" reason for MEDIUM; the concentration of
  knowledge itself is tracked in I-6. L=1, I=2 rests on a second member being able to build, test
  and run the project from the README alone.*
  *(Correction 2026-12-08: the log itself contains only the commit (`cedf11a`) and the last lines of
  pytest and of `vite build`. The OS (macOS), the clone, the commands, `tee`, `npm ci` and lint are
  his report, not in the log. The comparison of the bundle name with a local build on another
  machine was not logged; no file in the repository records that local build.)*
  *(Correction 2026-12-08: the log shows build and test only; no seed, app start or `/health`
  check is in either logged clean checkout ((6) and this one). The application was started from the
  README on Windows 11 by a C12 participant (§ "Follow-up 2026-12-07 (2)"), without a log. LOW (2)
  for R-01 therefore covers reproducibility of build and test by another member; the concentration
  of knowledge itself stays open under I-6.)*

### Follow-up 2026-12-08 (11) — corrections after the final review of the submission

The entries above stay as written; corrections next to them are marked "Correction 2026-12-08".
One more, for a record outside this file:

- **C08 Change Card, Impact Matrix row "Spec/BR/state"** (`docs/intent-and-change.md`, "spec v0.4,
  reviewed before code"): not followed. Spec v0.4 was committed in `d5ae3b7` (2026-11-29 20:27),
  three minutes after the implementation `a2ebae0` (authored 20:24); it was approved by the team on
  2026-12-05 (two of the four approvals verbal) and the verbal ones were confirmed in writing on
  2026-12-08 (PR #100, § "Follow-up 2026-12-08 (7)", `specification.md` §11).
- **CI of `79f1759`** (main after PR #138): run 48031258796, success, backend 562 passed, frontend
  build and lint green, docs job green; excerpt in `docs/logs/ci-runs-summary.md`.

### Risk register at `final-submission` (2026-12-08) — consolidation, no new facts

The register at `v4.2.4` with every change recorded on 2026-12-08 applied (§ "Follow-up
2026-12-08", "(4)", "(6)", "(7)", "(10)"). Category, strategy, owner, contingency and trigger are
as in the `v4.2.4` table unless the row says otherwise.

| Risk | Actual residual | Source of the value |
|---|---|---|
| R-01 one member holds most knowledge | **LOW (2)** = L=1, I=2 | § "Follow-up 2026-12-08 (10)" and its correction (MEDIUM (3) earlier the same day) |
| R-02 regression on a reported tag | **LOW (2)** | tag CI of `v4.2.6`, run 47942686737, 562 passed |
| R-03 clock-dependent tests | **LOW (2)** | `v4.2.4` table |
| R-04 `transition()` relies on the caller's lock | **MEDIUM (3)**, accepted | `v4.2.4` table |
| R-05 spec ↔ code gaps | **MEDIUM (4)** = L=2, I=2 | § "Follow-up 2026-12-08" |
| R-06 push service during a demo | **LOW (2)**, accepted | `v4.2.4` table |
| R-07 approval request without a deadline | **LOW (1)** | `v4.2.4` table |
| R-08 late push behind `SKIP LOCKED` | **LOW (2)**, accepted | `v4.2.4` table |
| R-09 C12 cannot be run in time | **CLOSED** | `v4.2.4` table |
| R-10 BR-07/BR-08 checked without a lock at Create | **LOW (2)**, accepted (initial L=1, I=2, ACCEPT; full row in § "Follow-up 2026-12-08") | § "Follow-up 2026-12-08" |

Top three by actual residual: R-05 MEDIUM (4); R-04 MEDIUM (3), accepted; then the LOW (2) ties
(R-01, R-02, R-03, R-06, R-08, R-10). This replaces the top three in § "Follow-up 2026-12-08",
which still had R-01 at MEDIUM (3).

*(Correction 2026-12-08: R-02 also holds on the submitted tag `v4.2.7`, run 48049505026, 563 passed
(`docs/logs/ci-runs-summary.md`); value unchanged LOW (2). R-01's LOW (2) is narrowed by the
correction under § "Follow-up 2026-12-08 (10)".)*

**Open issues:** I-1 closed 2026-12-07; I-2 closed 2026-12-08 ((7)); I-3 closed; I-4 closed in
`v4.2.2`; I-5 open (accepted); I-6 open (recorded, not treated); I-7 open (UX, no change before
submission); I-8 closed in `v4.2.5`; I-9 closed in `v4.2.6`; I-10, I-11 open (follow-ups after
submission, (4)); I-12 open (dependency upgrade after submission, (6)).

### Release `v4.2.7` (2026-12-08)

| Item | Value |
|---|---|
| Versions | backend 0.5.6 → **0.5.7** (docstrings and tests only; **no behaviour change**); frontend stays **4.2.4** |
| Runtime | Python 3.12 (`uv`), PostgreSQL 16; Node 22 in CI, Node 24.18 for the release build (`docs/logs/release-build-v4.2.7.txt`) |
| Schema | Alembic head **`0007_pending_approval_deadline`**, unchanged |
| Locked dependencies | sha256 as stored in git: `backend/uv.lock` `ddf26d84886c0b48…` (only the project's own version field changed), `frontend/package-lock.json` `47dc01de54ee3bec…` (unchanged) |
| Built artifacts | `sh docs/release-build.sh v4.2.7 <dir>` (`0eb7da9`), two runs in fresh directories (`docs/logs/release-build-v4.2.7.txt`). Backend wheel `reservations-0.5.7-py3-none-any.whl` sha256 `c8b4e1f8e93932b70b3c2bc5316e9a5f9b64f8e62c4541c91445a47f46ecb961`, identical in both runs. Frontend `dist/` file-list hash `dc79d6a6…` (75 files), identical in both runs **and identical to `v4.2.6`**, so the frontend did not change |
| Changes | From the final independent review (10 graders): docstrings of `confirm_reservation`, `check_court_availability` and `lifecycle.transition` corrected to match the code; VE-03.6b now rejects Confirm 200 + Cancel 200 inside the cutoff (the CR-01b oracle); TC-C08-02 asserts 201 exactly; new `test_ve_04_11_a_manager_of_another_venue_is_bound_like_a_player`. Documentation corrections in the same PR #139 (spec v0.4 consistency, append-only correction notes, SUBMISSION, wiki, CP1 package) |
| Verification | Locally: the three changed test files, 10 passed. Full suite in CI: PR #139 run 48048483109 on `b021775` **563 passed**; tag `v4.2.7` run 48049505026 on `0eb7da9` **563 passed**; frontend build + lint green in both (`docs/logs/ci-runs-summary.md`) |
| Validity of earlier evidence | Runtime behaviour equals `v4.2.6`: `backend/src` changed only in three docstrings, `frontend/` and `.github/` are unchanged (`git diff v4.2.6 v4.2.7 -- backend/src frontend .github`), the frontend build hash is identical. The C12 sessions P6/P7, C10 situation 3 and the clean checkouts on `v4.2.6` code therefore hold for `v4.2.7` behaviour |
| Rollback | revert to `v4.2.6`: code only, no schema or data change |
| Decision | **READY** for the scope of `SUBMISSION.md` §2 (A-07 answered, § "Follow-up 2026-12-08 (4)"); decided by Adam Vrána, 2026-12-08 |

*(Correction 2026-12-08: the entries above that call `v4.2.6` "the submitted" version — (2), (4)
and (6) — were written before `v4.2.7`. The submitted version is `v4.2.7`; those sessions and runs
were validated on `v4.2.6`, whose behaviour is identical (row "Validity of earlier evidence"). The
frontend "file-list hash" / "list hash" in the `v4.2.6` and `v4.2.7` rows is a sha256 over the
sorted per-file sha256sums, i.e. a content hash (`docs/release-build.sh`), not a hash of file names.
R-02 source for the submitted tag: run 48049505026, 563 passed; value unchanged LOW (2).)*
