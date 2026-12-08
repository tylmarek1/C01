# Project Frame

## Reservation domain
Sports courts at a single sports venue: tennis, volleyball and badminton courts booked in time slots.

## Purpose
The system lets players book a court for a specific time without calling the venue, and lets the venue avoid double bookings.
Players see which courts are free and get a confirmation. The venue manager gets a reliable schedule of court usage.

## Users / Stakeholders
- **Player**: creates, confirms and cancels their own reservations.
- **Venue manager**: manages courts (activate/deactivate) and can cancel any reservation.
- **Venue (business owner)**: wants high court utilization and no double bookings.

## Core concepts
- **Court (Resource)**: a bookable court with a sport type (TENNIS / VOLLEYBALL / BADMINTON), indoor/outdoor, active flag.
- **Reservation**: a booking of one court by one user for one time slot, with a state.
- **User**: a player or a venue manager.
- **Time slot**: `[start_time, end_time)` interval, half-open, stored with time zone.
- **Opening hours**: the venue's daily window (07:00–22:00) in which courts can be booked.

## Core operations
- Create reservation (as DRAFT)
- Confirm reservation (DRAFT → CONFIRMED)
- Cancel reservation (DRAFT/CONFIRMED → CANCELLED)
- Check availability (which slots of a court are free in a given time range)

## Persistent state
- **Reservation**: id (UUID), court_id, user_id, start_time, end_time (timestamptz), status, created_at.
- **Court**: id, name, sport_type, indoor, active.
- **User**: id, name, email, role.

## State-changing operation
`DRAFT → CONFIRMED` (confirm). Also `DRAFT → CANCELLED` and `CONFIRMED → CANCELLED` (cancel). `CANCELLED` is final.

## Common business rule
Confirmed reservations for the same resource must not overlap.

## Domain-specific business rule
A reservation must last 60, 90 or 120 minutes, start on a full or half hour (:00 or :30), and lie entirely within opening hours 07:00–22:00.

## External / system boundary
**Notification Service**: sends the player a message (e-mail) when a reservation is confirmed or cancelled.

## Assumption
A court is always booked as a whole by one user. There is no shared or half-court booking and no "find me a partner" booking.

## Unknown
Is confirmation automatic (the player confirms their own draft), or does it need venue-manager approval or payment first?

## Selected future pressure
Category: **Q**

Concrete pressure: when next week's slots open (Friday 18:00), booking attempts on the same popular courts rise about 10×. Many players try to confirm the same evening slot within a few seconds.

Why it is relevant to our reservation system: prime-time court slots are scarce and contested. If the overlap rule is checked in application code (SELECT, then INSERT/UPDATE), two concurrent requests can both pass the check, which creates two CONFIRMED overlapping reservations. That is exactly the common business rule breaking under load.

## Update after C02 (2026-09-21)
The frame above stays valid as the *decisions* of C01. C02 refined it, in detail, in [`specification-v0.1.md`](specification-v0.1.md) and [`specification.md`](specification.md):
- `DRAFT` became `PENDING`, a 5-minute **hold that already blocks the court** (decision D-01); the common rule therefore covers `PENDING`, `CONFIRMED` (and `CHECKED_IN`, and later `PENDING_APPROVAL`) reservations, not only `CONFIRMED`.
- The **Unknown** — "is confirmation automatic, or does it need venue-manager approval?" — is answered: **per court**. A court with `requires_approval` turns the player's Confirm into a request that a venue manager approves or rejects; it may also expire (`PENDING_APPROVAL`, `REJECTED`, `EXPIRED`).
- The **Notification Service** boundary is still not implemented; notifications are in-app only.
- *(Correction 2026-12-08: since v0.3 (venue-scoped managers, 2026-10-08) courts belong to one of several venues, not a single venue; a venue manager acts only for assigned venues and a new Admin role acts for all — ADR-008, `specification.md` §1.)*

---

## C08 / CR-01 — Controlled Change Card: cancellation cutoff

Assignment: `docs/course/C08.md`. Prepared 2026-11-29 by Marek Tyl. Test
cases and their runs: `docs/evidence-and-evolution.md` § "C08 — Controlled
Change evidence". This section is the C08 record; the Project Frame above stays as it was.

**Request source and concrete project need.** Requester: a venue manager.
Marek Tyl takes this role as a proxy; no real venue stands behind it.
Today a player may cancel a `CONFIRMED` booking up to the very instant the
slot starts (BR-03). A cancel in the last hour leaves the court empty:
- a new booking needs at least 15 min lead time (BR-05);
- a waitlist offer stays open 15 min (`rules.WAITLIST_OFFER_MINUTES`);
- an online payment is refunded in full (`payments.REFUNDED_ON`).

The venue wants a late cancel to stop being the player's free choice.

**Before commit/tag + spec/BR/ADR + schema/config.**
- Code baseline: `v4.1.2` (tag `d80ddfd`; `da1c128` = the tag + docs-only PR #97). Commits after it are docs-only (PR #98, #99). *(Commit id corrected 2026-12-05.)*
- Spec v0.3 `docs/specification.md`: BR-03, OP-04/REQ-06, BR-09 edge table, BR-10.
- Detailed design: `docs/architecture-and-decisions.md` § "C05 Detailed Design" (`check_cancellable`, D7).
- ADR-010 payments.
- Schema: Alembic head `0006_payment_notifications`.
- Config: `backend/src/reservations/rules.py` constants. No env setting is involved.
- Runtime: Python 3.12 + `uv`, PostgreSQL 16; the test DB is `reservations_test`, created and truncated by `backend/tests/conftest.py`.
- Command: `cd backend && uv run pytest -q`, also run by CI (`.github/workflows/ci.yml`). No secrets are stored.

**Old accepted behaviour / observable limitation.** BR-03 v0.3 allows a
cancel iff the state is `PENDING`, `PENDING_APPROVAL` or `CONFIRMED`, `now < start`,
and the caller is the owner or a manager of the venue. A paid reservation
that is cancelled gets a full refund. TC-C08-02 shows the limitation on the
baseline: a paid booking cancelled 1 h before start → `CANCELLED`, full refund queued.

**New intended behaviour, scope, out of scope.**
- *In scope:* a **player who owns a `CONFIRMED` reservation** may cancel it
  only while `now < start − CANCEL_CUTOFF`. Inside the cutoff the Cancel is
  refused (`CONFLICT`) and nothing changes.
- *Unchanged:*
  - withdrawing a `PENDING` hold or a `PENDING_APPROVAL` request (not a commitment yet) works until start;
  - a **venue manager** of the court's venue (or an admin) may still cancel until start, which is the compensation path for illness, weather and similar;
  - a facility block still cancels what it overlaps (§9);
  - refunds after a permitted cancel are unchanged.
- *Value:* `CANCEL_CUTOFF` = **2 h**, a product value without an external
  source (new assumption A-07), tunable in `rules.py` like `APPROVAL_WINDOW_HOURS`.
- *Out of scope:* cancellation fees or partial refunds, a cutoff per venue,
  late-cancel penalties, a UI redesign, anything about `NO_SHOW`.

**Acceptance conditions.**
- *Positive:*
  - AC-01: the owner cancels a `CONFIRMED` reservation at `start − 2 h − 1 s` → `CANCELLED`, the slot is free, a paid amount goes to `REFUND_PENDING`.
- *Negative:*
  - AC-02: the owner cancels a `CONFIRMED` reservation at `start − 1 h` → `CONFLICT`. The reason says the cancellation period has passed. The state stays `CONFIRMED`, a payment stays `PAID`, and the slot stays blocked.
- *Boundary:*
  - AC-03: exactly at `start − 2 h` → refused. The rule is strict like BR-03's `now < start`: allowed iff `now < start − CANCEL_CUTOFF`.
- *Unchanged paths:*
  - AC-04: inside the cutoff, a venue manager of that venue cancels the same reservation → `CANCELLED` (refund as before).
  - AC-05: inside the cutoff, the owner withdraws a `PENDING` hold or a `PENDING_APPROVAL` request → `CANCELLED`.
- *Regression:*
  - AC-06: VE-04.1…VE-04.8 and TC-C08-01 still pass. BR-02 holds: no two blocking reservations overlap (exclusion constraint, `test_persistence_spike.py`).
- *UI:*
  - AC-07: inside the cutoff, the player's reservation card offers no Cancel button and says why; the manager's view is unchanged.

**Impact analysis method / evidence reviewed.** Started from AC-02 and
followed the rule to everything that enforces, stores, uses, configures,
verifies or releases it:
- *Owner of the decision:* the Reservation Lifecycle's `check_cancellable` (C05 D7, `lifecycle.py:230`; line numbers at `v4.1.2`).
- *Callers:* the Cancel endpoint `POST /reservations/{id}/cancel` (`api/reservations.py:600`) is the only one (`grep check_cancellable`).
- *Other writers of `CANCELLED`:* `facility_blocks.py:70` (a manager action, §9); `waitlist.py:211` changes a *waitlist entry*, not a reservation.
- *Consumers of a cancel:* `payments.REFUNDED_ON` (refund), `offer_next` (waitlist), the notification, the audit event, the frontend `canCancel` (`reservation-card.tsx:564`, `admin/ReservationsTab.tsx:65`).
- *Neighbouring time rules:* `rules.REMINDER_LEAD` (2 h).
- *Tests that cancel:* VE-04.x, DD-T5, payments refunds.

| Dimension / exact artifact | CHANGE/CHECK/NO IMPACT + why | Needed delta/verification | Owner/evidence |
|---|---|---|---|
| Spec/BR/state: BR-03, OP-04/REQ-06, §5.2 guard label, §6 row REQ-06, §8 A-07 | **CHANGE**: a fourth condition in BR-03 for a player on `CONFIRMED`; OP-04 preconditions and failure outcomes; new VE-04.9…04.12. No new state, no new edge (BR-09 table unchanged) | spec v0.4, reviewed before code | Marek Tyl; spec diff + review |
| Architecture/ownership/interfaces | **CHECK → NO new decision**: the cancel decision stays with the Lifecycle's `check_cancellable`, and the API keeps checking who is calling (BR-10). The only new input is "is the caller a manager of this venue", already computed by `manages_venue` | pass it in, don't compute roles in the Lifecycle; append an amendment under C05 D7 | Marek Tyl; amendment note |
| Detailed design/code: `lifecycle.check_cancellable`, `Rejection`, `rules.py`, `api/reservations.cancel_reservation` | **CHANGE**: new input `by_manager: bool`; new rejection `CANCEL_CUTOFF_PASSED` (409) with its message; constant `CANCEL_CUTOFF = timedelta(hours=2)`; the endpoint passes `manages_venue(...)` | unit tests at the boundary (`now` injected) + API tests | Marek Tyl; tests VE-04.9…12 |
| Other `CANCELLED` writers: `facility_blocks.py`, worker, waitlist | **NO IMPACT**: a facility block is a manager action exempt from BR-03 (§9); the worker only expires; a waitlist cancel ends a waitlist entry | none; `test_only_the_lifecycle_changes_reservation_status` still guards the paths | evidence: the grep above |
| Data/schema/migration | **NO IMPACT**: evaluated from `start_time` and `now`; nothing new is stored; a refusal is not persisted. Existing rows: the rule applies to every `CONFIRMED` booking from the release on (no grandfathering, see the open uncertainty) | `test_migrations.py` unchanged and green | CI |
| Payments (ADR-010) | **CHECK**: no code change. A permitted cancel still refunds in full; inside the cutoff a player's cancel never happens, so neither does the refund; a manager's cancel still refunds | AC-01, AC-02 assert the payment state | tests |
| Notifications / reminder | **CHECK**: the one-off reminder fires `REMINDER_LEAD` = 2 h before start, i.e. the moment cancelling ends. The reminder can no longer prompt a cancel | none in this change; recorded as a limitation (see open uncertainty) | — |
| Frontend: `reservation-card.tsx` `canCancel`, i18n `cs.ts`/`en.ts` | **CHANGE**: hide Cancel for the owner's `CONFIRMED` booking inside the cutoff and show a hint; the backend stays the enforcement (pitfall #3). `admin/ReservationsTab.tsx`: NO IMPACT (managers) | `npm run build && npm run lint`; manual check of the card | Marek Tyl |
| Configuration/CI/release | **CHECK**: no new env setting; CI unchanged; a behaviour change → minor version (backend 0.5.0, release `v4.2.0`), `CHANGELOG.md` | CI green on the PR; tag | release step in C09 |
| Tests/integration/risks | **CHANGE**: VE-04.4's unit check (`check_cancellable` on a `CONFIRMED` row 1 µs before start) encodes the v0.3 rule for every caller, so it moves to the manager / `PENDING` path, because the spec changes. TC-C08-02's expectation flips to AC-02. New VE-04.9…04.12. R-03 (clock-dependent tests): new tests inject `now` or build times from the real clock relative to `start`, never fixed dates | full suite green in CI | CI run |
| Operation/recovery | **CHECK**: rollback = revert the release; no data changes, so nothing to undo. A player inside the cutoff is told to contact the venue (manager path) | message text + AC-04 | — |

**Alternatives and comparable criteria.**

| Option | Meets AC? | Benefit | Cost/failure/rollback | Verification |
|---|---|---|---|---|
| A: cutoff for the player's Cancel of a `CONFIRMED` booking (above) | yes: AC-01…07 | small change in the existing owner (`check_cancellable`), no data, trivial rollback; the court stays booked and paid | a player can't cancel late even for a good reason → the manager path; a 2 h value without a source (A-07) | boundary unit tests + API tests on real Postgres, the regression suite |
| B: late cancel stays possible but forfeits the online payment | partly: the money is kept, but the cancel still happens; unpaid and cash bookings still cancel for free | the slot is freed and could be resold | changes ADR-010's refund rule (`REFUNDED_ON` would depend on timing), a riskier area with refund retries and REFUND_FAILED; harder to explain to a player | payment-state tests across all refund paths |
| C: NO_CHANGE: rely on the waitlist offer after a cancel | no (AC-02) | no code | the problem stays: a late cancel leaves a 15-min offer that rarely fills the court | — |
| D: cutoff configurable per venue | yes | each venue sets its own value | a migration, a manager UI and an API for one number nobody has asked to vary yet | as A + migration tests |

**Inaction consequences / feasible compensation.** Without a change, late
cancels keep emptying prime-time courts and refunding the full price. The
only compensation is manual (managers chasing players), which nobody does today.

**Peer reviewer and challenged assumption.** *(Done 2026-12-07, after implementation: § "Peer review (2026-12-07)" below.)* **PENDING** at the time of writing: a team member other
than the author reviews this card before C09's implementation is merged.
Assumptions to challenge:
- 2 h (A-07);
- no grandfathering of bookings made before the release;
- the cutoff applies only to `CONFIRMED` and not to `PENDING_APPROVAL`.

**Decision.** **ACCEPT option A** (proposed by Marek Tyl, 2026-11-29). It meets
every AC with the smallest change in the component that already owns the
decision, and it leaves payments (ADR-010) alone. B is rejected because it
moves risk into refunds without stopping the cancel. D is deferred until a
venue asks for a different value (trigger: such a request). The decision is
final only after the peer review above.
*(Note added 2026-12-08: confirmed after the peer review of 2026-12-07 and the team response of
2026-12-08, § "Peer review (2026-12-07)" and § "Team response to the peer review (2026-12-08)";
the text above is unchanged.)*

**If ACCEPT: smallest change and acceptance tests to perform in C09.**
- *Delta:* `rules.CANCEL_CUTOFF`; `check_cancellable(..., by_manager)` + `Rejection.CANCEL_CUTOFF_PASSED`; the Cancel endpoint passes `manages_venue`; frontend `canCancel` + hint (cs/en); spec v0.4 (BR-03, OP-04, VE-04.9…12, A-07); C05 D7 amendment; `CHANGELOG.md` + version.
- *New tests:*
  - VE-04.9 = AC-01/AC-03 (unit, `now` at `start − 2 h − 1 s` and at `start − 2 h`);
  - VE-04.10 = AC-02 (API, paid booking 1 h before start: 409, still `CONFIRMED`/`PAID`, slot blocked);
  - VE-04.11 = AC-04 (manager inside the cutoff);
  - VE-04.12 = AC-05 (`PENDING`, `PENDING_APPROVAL` inside the cutoff).
- *Regression:* TC-C08-01 unchanged; TC-C08-02 re-run with the AC-02 oracle; full suite in CI.
- *C09 evidence:* PR + review by a team member, CI run, a clean checkout by another member, release `v4.2.0`.

**If NO_CHANGE/REJECT.** N/A.

**Open uncertainty and next trigger.**
- *Grandfathering:* a booking made before the release under "cancel until start" loses that right. Accepted because bookings are at most 14 days ahead (BR-05), so the effect ends 14 days after the release. Trigger: a complaint, or a release while many bookings are open.
- *The reminder at 2 h* coincides with the cutoff. Trigger: a player feedback in C11/C12 validation. Then move `REMINDER_LEAD` before the cutoff as a separate change.
- *The 2 h value* (A-07): to be confirmed with a real venue.

#### Amendment (2026-12-05): CR-01a — the impact matrix missed reschedule

Found by a pre-submission review of `v4.2.2`, after CR-01 had shipped in `v4.2.0`.
- *Gap.* The row "Other `CANCELLED` writers" checked only paths that write `CANCELLED`.
  Reschedule (`PATCH /reservations/{id}/reschedule`) writes none, yet it gives up the current
  slot just like a cancel. It accepted a `CONFIRMED` booking with no time check at all.
- *Consequence.* A player could move a booking 1 h before start to a later day, then cancel it
  there with a full refund. That defeats AC-02 and the reason for the change: a late
  cancellation leaves the court empty.
- *By code reading, a second gap:* a booking that had already started could be moved too.
- *Lesson.* C02's impact analysis had already listed reschedule as an "other door"
  (`docs/specification.md` §6, D-15). The CR-01 matrix should have looked for paths that **free
  a slot**, not only for paths that write `CANCELLED`.

**Options.**

| Option | Decision |
|---|---|
| Guard reschedule with the same BR-03 rule as a cancel, for the slot being left | **chosen** |
| DEFER and list it as a limitation | rejected: the bypass is a cheap way round the accepted change |
| Refuse every reschedule of a `CONFIRMED` booking | rejected: it takes away a working feature outside the cutoff |

**Change (CR-01a, release `v4.2.3`).**
- `reschedule_reservation` first calls `check_cancellable(reservation, by_manager=…)`. So:
  - a started booking cannot be moved by anyone;
  - a player cannot move a `CONFIRMED` booking once the cutoff has passed;
  - the venue's manager still can, which is the same compensation path as AC-04.
- The 409 says "moved", not "cancelled".
- The frontend hides Reschedule in the same cases as Cancel.
- No spec change. Reschedule is outside the specification baseline (§9), and the rule applied
  is BR-03 item 4 as written. The tests are therefore named CR-01a, not VE.
- *Tests* (`backend/tests/test_reschedule_cutoff.py`):
  - CR-01a-1: the owner, 1 h before start → 409; the slot and the `PAID` payment are unchanged;
  - CR-01a-2: the owner outside the cutoff → 200; the manager inside it → 200;
  - CR-01a-3: a started booking → 409 for both the owner and the manager.
  - Without the change CR-01a-1 and CR-01a-3 **failed**; with it all **3 passed**.
  CR-01a-2 is the allowed case and passes both ways.
- *Peer review:* PENDING, together with the card's own (I-1). *(The card's review was done 2026-12-07 and covers CR-01 only; CR-01a has no separate review.)*
- *AC-07 executed (2026-12-05):* in a real browser on `v4.2.3` code, the player's card hides
  Cancel and Reschedule inside the cutoff and gives the reason; outside the cutoff it offers both.
  **PASS** (`docs/logs/ac07-ui-check-2026-12-05.txt`, two screenshots). The manager's view inside
  the cutoff was not checked in the browser.

#### Team response to the peer review (2026-12-08): A-07 kept at 2 h

*(The review this answers is § "Peer review (2026-12-07)" at the end of this card.)*

Answered by Adam Vrána (team member, the one who submits) as a comment on PR #100
(<https://github.com/tylmarek1/C01/pull/100#issuecomment-7500501816>), 2026-12-08:

- **Decision: A-07 = 2 h stays.** 15 min (`MIN_LEAD_MINUTES`, `WAITLIST_OFFER_MINUTES`) is the
  minimum for *one* re-booking; 2 h leaves room for several waitlist offer rounds before the start.
  Still an assumption without an external source, so A-07 keeps a trigger: freed slots inside 2 h
  staying empty, or players asking for exceptions, reopen the value.
- **Point 1, reminder vs. cutoff (`REMINDER_LEAD` = 2 h): accepted as valid.** The reminder
  arrives exactly when cancelling stops. The fix is to move the reminder before the cutoff
  (e.g. 3 h), recorded as follow-up I-10; not done before submission, because a code change after
  the C12 session on `v4.2.6` would leave the submitted version unvalidated. *(Correction 2026-12-08: the submitted release is `v4.2.7`, which changed only docstrings and tests after `v4.2.6`; the C12 session validated `v4.2.6`, whose behaviour is identical to the submitted `v4.2.7`.)*
- **Point 2, illness:** the card says "Kontaktujte sportoviště" but gives no contact; recorded as
  follow-up I-11 with a trigger (the first player who did not know whom to contact).
- **Point 3, manager exemption for their own booking:** intended (the exemption follows the role,
  D-22); the venue bears the loss of its own manager's late cancel. Recorded as a decision.

With this the review's open points are answered; A-07 is a **decided assumption** again, with a
trigger. Behaviour unchanged.

#### Amendment (2026-12-08): CR-01b — the impact matrix missed the race outcomes (REQ-07)

Found by an independent review of the final submission, after CR-01 had shipped in `v4.2.0`.
- *Gap.* The matrix listed BR-03, OP-04/REQ-06, §5.2 and A-07, but not REQ-07 and the race
  outcomes that OP-03 and OP-05 promise: "Confirm‖Cancel and Approve‖Cancel → always `CANCELLED`"
  (VE-03.6, VE-05.8). With the cutoff that promise no longer holds for a slot starting within
  2 h: if Confirm (or Approve) takes the row lock first, the booking is `CONFIRMED` and the
  player's Cancel is then refused by BR-03 item 4.
- *Consequence.* The **specified** outcome of OP-03/OP-05 changed with v0.4; the code was already
  consistent with v0.4 (one writer at a time, then BR-03), so nobody could get two outcomes, but
  the specification promised something the system no longer did. Not observable in the existing
  tests, which use slots days ahead.
- *Lesson.* The same as CR-01a, one level up: a new guard on an edge also changes every race in
  which that edge competes. The matrix should list REQ-07 whenever a guard is added to a
  transition.

**Change (CR-01b, release `v4.2.6`).** No code change. Specification: OP-03, OP-05 and VE-05.8
state the race outcome "for a slot starting later than the 2 h cutoff"; inside it the first
writer wins; new VE-03.6b (`test_ve_03_6b_confirm_racing_cancel_inside_the_cutoff_has_one_consistent_outcome`,
20 rounds, passes; it would also have passed on `v4.2.0`, because the behaviour did not change).
*Peer review:* none; recorded here so that it is visible, not as a reviewed decision. *(Correction 2026-12-08: no separate review of this amendment exists, but the specification errata it introduced were accepted by Adam Vrána and approved in writing by Adam Mikoláš and Josef Glogar on PR #100 on 2026-12-08 (`specification.md` §11; evidence § "Follow-up 2026-12-08 (7)"); Marek Tyl has not re-approved them.)*

#### Peer review (2026-12-07): CR-01 challenged by Adam Mikoláš — after implementation

The card's peer review was written on 2026-12-07 as a review comment on PR #100
(<https://github.com/tylmarek1/C01/pull/100#pullrequestreview-6227259529>, reviewer Adam
Mikoláš, not the card's author). It came **after** the change was implemented and released
(`v4.2.0` … `v4.2.4`), so it reviews a decision already in force, not one still open.

What it challenges:

1. **The 2 h value (A-07) has no source, and the card's own numbers point lower.** A new booking
   needs only `MIN_LEAD_MINUTES` (15 min, BR-05) and a waitlist offer stays open
   `WAITLIST_OFFER_MINUTES` (15 min), so a slot freed 1 h before start can still be re-booked.
   `REMINDER_LEAD` is also 2 h: the reminder arrives exactly when cancelling stops being possible.
   Asks for a justification of 2 h or a cutoff shorter than the reminder lead.
2. **The manager path for illness is not a real compensation path.** The app has no way to ask
   for a late cancel; a sick player must reach a manager outside the app. Asks that AC-02's message
   says how to contact the venue, and for an uncertainty entry with a trigger.
3. **Minor:** the manager exemption follows the role, not the situation — a manager can cancel
   their own `CONFIRMED` booking at their venue late with a full refund. Intended?

Reviewer's conclusion: ACCEPT A can stand, but **A-07 is challenged, not confirmed**, until point 1
is answered.

Status after the review (2026-12-07): the decision ACCEPT A stands; **A-07 is recorded as
challenged**. Points 1–3 are unanswered and the behaviour is unchanged in `v4.2.4`. Each is
recorded as an open follow-up, not as accepted. *(Correction 2026-12-08: answered on 2026-12-08 in § "Team response to the peer review (2026-12-08)" above; A-07 kept at 2 h, points 1–2 became I-10/I-11, point 3 is intended.)*
