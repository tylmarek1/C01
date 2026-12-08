# Specification Baseline v0.4 — Courtly (approval process, venue-scoped managers, cancellation cutoff)

| | |
|---|---|
| **Status** | **v0.4: approved by the team on 2026-12-05** (§11; two of the four approvals given verbally on 2026-12-05 and confirmed in writing on PR #100 on 2026-12-08). v0.3 was approved on 2026-10-12 and is frozen in `specification-v0.3.md` |
| **Version** | v0.4 = v0.3 (`specification-v0.3.md`, frozen; = v0.2 + venue-scoped managers) + C08 change CR-01 "cancellation cutoff" (2026-11-29, `intent-and-change.md` § "C08 / CR-01") |
| **Scope** | OP-01 Create, OP-02 Check Availability, OP-03 Confirm, OP-04 Cancel (v0.1) + OP-05 Approve, OP-06 Reject (new) |
| **Reasoning behind the change** | `change-c02-impact.md` — written *before* this file; its §4 is the consolidated "Dopad změny C02" block |
| **Ground truth for "what runs"** | `backend/src/reservations/` — this document is the *requirement* |

Every part of §1–§5 below is marked **Unchanged**, **Changed** or **New** relative to v0.1, so what did *not* move is as explicit as what did. Unchanged parts are repeated in full so this file can be read on its own. What v0.3 changed on top of v0.2 is marked **(v0.3)** and listed here:

| v0.3 change | Where | Why |
|---|---|---|
| Courts belong to a **Venue**; a Venue Manager is assigned to venues by an admin and acts only on reservations and courts of those venues. An **Admin** acts on every venue. | §1 vocabulary, BR-10, OP-03…OP-06, D-21 | One operator ran several venues' bookings with no boundary between them (ADR-008) |
| On submission, only the court's venue managers and the admins are notified | OP-03 postcondition | Follows from the above |
| New verification examples VE-03.8c, VE-05.9, VE-05.10, VE-06.6 | OP-03, OP-05, OP-06 | Executable form of the change |
| Opening hours are per venue and weekday instead of a fixed 07:00–22:00 (BR-04); a weekday can be closed | BR-04, OP-01, OP-02 failure outcomes; VE-01.11, VE-01.12, VE-02.8 | Venues differ; the hours were a code constant no manager could change (ADR-009) |
| Existing courts and managers were all put into one venue, and every venue starts open 07:00–22:00 daily | — | So no existing reservation's behaviour changed by the upgrade; VE-01…VE-08 are unchanged and still green |

What v0.4 changed on top of v0.3 is marked **(v0.4)** and listed here (C08 CR-01; impact analysis and options in `intent-and-change.md` § "C08 / CR-01", written before this edit):

| v0.4 change | Where | Why |
|---|---|---|
| A player may cancel their `CONFIRMED` reservation only strictly before `start − 2 h`; a venue manager of the court's venue (or an admin) still may until start; withdrawing a `PENDING` hold or a `PENDING_APPROVAL` request is unchanged | BR-03 item 4, OP-04/REQ-06, §5.2 guard, D-22, A-07 | Late cancels left prime-time courts empty and fully refunded (C08 TC-C08-02) |
| New verification examples VE-04.9…VE-04.12; VE-04.4's `now < start` boundary is now the manager's | OP-04 | Executable form of the change |
| No new state, no new transition, no schema change | BR-09 unchanged | The cutoff is a time condition on an existing edge |
| *Errata 2026-12-08 (C08 CR-01b; the code's behaviour unchanged, the specified race outcome of OP-03/OP-05 changed by v0.4 and was not stated):* the race outcomes "Confirm‖Cancel / Approve‖Cancel → always `CANCELLED`" now hold only for a cancel before `start − 2 h` (item 4 of BR-03 can refuse a player's cancel of a just-confirmed booking inside the cutoff); new VE-03.6b; BR-03 item 3 says venue-scoped as BR-10 already did; BR-09 names the facility-block cancel; §6 "Verified by" lists every VE that exists | OP-03, OP-05, BR-03, BR-09, §6 | Found by an independent review of the submission; the code and tests already behaved this way |
| *Errata 2026-12-08 (2), code behaviour unchanged:* a facility block cancels every blocking state (`PENDING`, `PENDING_APPROVAL`, `CONFIRMED`, `CHECKED_IN`; `api/facility_blocks.py`), so BR-09 and §5.2 now name it on the `PENDING` and `PENDING_APPROVAL` → `CANCELLED` edges too; the Admin is shown as a scope of the Venue Manager in §5.1 and BR-07; §7 rechecked for v0.4 | BR-07, BR-09, §5.1, §5.2, §7, §9 | Found by an independent review; the earlier errata named the facility-block cancel only for `CONFIRMED` and `CHECKED_IN` |
| *Errata 2026-12-08 (3), code behaviour unchanged:* VE-01.2b (naive start/end → `INVALID_INPUT`) listed in OP-01 and §10 (the test existed since C02); the BR-07/BR-08 checks at Create named as not guaranteed under concurrent Create (accepted risk R-10); §5.3 notes that X is loaded before the venue check; §7's state-diagram check, §8's decision/assumption headings (D-04, D-09, A-04) and OP-01's status marker corrected | OP-01, BR-07, BR-08, §5.3, §6, §7, §8, §10 | Found by an independent review; text only |

## 1. Scope, conventions, vocabulary — *Changed (two terms added)*

**Out of scope:** see §9.

| Term | Meaning |
|---|---|
| **Resource** | A *court* (id, name, sport type, indoor flag, `active` flag, **`requires_approval` flag — new**). Exclusive: one user holds a whole court for an interval. |
| **Approval-required Resource** *(new)* | A court with `requires_approval = true`. A Venue Manager sets the flag through the existing court administration (not one of the specified operations). |
| **Reservation** | One court, one user, one interval `[start, end)`, and a state. |
| **User / Player** | An authenticated account with role `PLAYER`. |
| **Venue** *(v0.3)* | A facility that owns courts. Every court belongs to exactly one venue. |
| **Venue Manager** | An authenticated account with role `VENUE_MANAGER`, **assigned by an admin to one or more venues (v0.3)**. May act on reservations of **its venues' courts** for OP-03/OP-04 and is, for those courts, the role that may perform OP-05/OP-06 (the *approver*). Outside its venues it is just a player. |
| **Admin** *(v0.3)* | An account with role `ADMIN`: a Venue Manager of every venue. |
| **now** | The application server's clock, as a UTC instant. Comparisons are between *instants*; wall-clock text is only used for BR-04. |
| **Blocking state** | A state in which a reservation occupies its court: `PENDING`, **`PENDING_APPROVAL` (new)**, `CONFIRMED`, `CHECKED_IN` (BR-02). |
| **Rejected** *(request outcome)* | The request has no effect: nothing is created, no state changes, no notification is sent. (Not to be confused with the *state* `REJECTED`.) |

**Rejection categories** — *Unchanged.* They map onto HTTP status codes because the HTTP API is the reproducible interface of the running app.

| Category | HTTP | Used when |
|---|---|---|
| `UNAUTHENTICATED` | 401 | No valid bearer token |
| `FORBIDDEN` | 403 | Caller lacks the required standing: not owner nor a manager of the court's venue (OP-03, OP-04), not a manager of the court's venue (OP-05, OP-06) |
| `NOT_FOUND` | 404 | Reservation, or court, does not exist — an *inactive* court is reported exactly like an unknown one |
| `INVALID_INPUT` | 422 | Malformed request, or the interval breaks BR-01 / BR-04 |
| `CONFLICT` | 409 | Well-formed request, but a business rule or the reservation's current state forbids it |

When a request violates several rules at once, *which* rejection is reported is unspecified; that it is rejected is specified.

## 2. Reservation states — *Changed (two states added)*

| State | Meaning | Blocks court? | Terminal? |
|---|---|---|---|
| `PENDING` | A time-limited **hold** awaiting the player's Confirm (BR-06). *Unchanged.* | yes | no |
| `PENDING_APPROVAL` *(new)* | The player has submitted the reservation and a Venue Manager has not decided yet. It has an **approval deadline** (BR-12). Reached only from `PENDING`, only on an approval-required Resource. | yes | no |
| `CONFIRMED` | The accepted allocation of the court. On an approval-required Resource, reachable only through Approve (BR-11). | yes | no |
| `REJECTED` *(new)* | A Venue Manager declined the request. | no | yes |
| `CANCELLED` | Withdrawn under BR-03, or cancelled because a facility block closed the court (§9). | no | yes |
| `EXPIRED` *(meaning widened)* | Nobody acted in time: an unconfirmed `PENDING` hold (BR-06) **or** an undecided `PENDING_APPROVAL` request (BR-12). The audit note says which. | no | yes |
| `CHECKED_IN`, `COMPLETED`, `NO_SHOW` | Fulfilment of a confirmed reservation; outside this baseline (§9). `CHECKED_IN` blocks the court; `COMPLETED`, `NO_SHOW` do not. | see left | `COMPLETED`, `NO_SHOW` |

Cancelling or rejecting never deletes data: the row stays, the state changes, and every transition appends an audit event (`GET /reservations/{id}/history`).

## 3. Domain rules and invariants (defined once)

### BR-01 — Interval semantics — *Unchanged*
A reservation interval is the half-open range `[start, end)` of instants. Two intervals **overlap** iff `a.start < b.end AND b.start < a.end`; touching intervals do **not** overlap. A valid interval has `start < end`; both `start` and `end` must carry a UTC offset.

### BR-02 — Exclusive Resource invariant — *Changed (blocking set +1)*
At no committed system state may two reservations in a *blocking state* (`PENDING`, **`PENDING_APPROVAL`**, `CONFIRMED`, `CHECKED_IN`) overlap on the same court.
A request awaiting approval blocks because otherwise two players could wait on one slot and the second approval would fail after a human decision (`change-c02-impact.md` §2, decision D-13).

### BR-03 — Cancellation policy — *Changed (state added)*
A reservation may be cancelled iff **all** hold:
1. its state is `PENDING`, **`PENDING_APPROVAL`** or `CONFIRMED`;
2. `now < start` — strictly before the start instant;
3. the caller is its owner, a Venue Manager of the court's venue, or an Admin (BR-10, v0.3);
4. **(v0.4)** for a `CONFIRMED` reservation cancelled by anyone other than a Venue Manager of the court's venue (or an Admin): `now < start − CANCEL_CUTOFF`, with `CANCEL_CUTOFF` = **2 h** (A-07). Strict, like item 2: exactly at `start − 2 h` the player can no longer cancel.

Cancelling a reservation in any other state is an explicit rejection (`CONFLICT`), not an idempotent success (D-03). Cancelling a `PENDING_APPROVAL` request withdraws it and releases the slot (D-16). A refusal under item 4 is `CONFLICT` and changes nothing (state, payment, audit); the venue's manager is the way to cancel later (D-22).

### BR-04 — Slot shape (domain-specific rule from C01) — *Changed in v0.3 (hours per venue)*
60, 90 or 120 minutes; start on `:00`/`:30` venue-local; entirely within **the opening hours of the court's venue for the weekday it starts on (v0.3)** — every venue opens 07:00–22:00 every day until its managers change that, so the v0.1 examples still hold. A weekday with no opening hours is closed. Checked in venue-local time (Europe/Prague, known pitfall #1). Violations: `INVALID_INPUT`.

### BR-05 — Booking window — *Unchanged*
`now + 15 min ≤ start ≤ now + 14 days` for a new reservation; otherwise Create is `CONFLICT`.

### BR-06 — Hold — *Unchanged*
A `PENDING` reservation has a hold deadline `created_at + 5 min`. A hold is **expired** iff `hold_deadline < now`. An expired hold cannot be confirmed; the system moves it to `EXPIRED` no later than one background cycle (currently 30 s) after the deadline (A-01, A-02). A hold ends when the reservation leaves `PENDING`.

### BR-07 — Per-user limits (preconditions of Create) — *Changed (counted set +1)*
- **Active limit:** a `PLAYER` may own at most **3** reservations in blocking states — now including `PENDING_APPROVAL` — at once (Venue Manager and Admin: 1000).
- **No-show pause:** ≥ 3 `NO_SHOW` reservations starting within the last 30 days block new reservations.
- *Known deviation (risk R-10, accepted, `evidence-and-evolution.md` § "Follow-up 2026-12-08"):* the active limit is evaluated at Create without a lock, so two concurrent Creates by one player on different courts can together exceed the limit; BR-02 is unaffected (enforced by the database).

### BR-08 — Facility blocks — *Unchanged*
A Venue Manager can close a court for an interval; a new reservation overlapping a block is rejected and availability reports it unavailable. (A block also cancels overlapping reservations — §9.) *Known deviation (risk R-10, accepted, `evidence-and-evolution.md` § "Follow-up 2026-12-08"):* this check is evaluated at Create without a lock, so a Create racing a new block can produce a reservation inside it; BR-02 is unaffected (enforced by the database).

### BR-09 — Lifecycle (allowed transitions, single definition) — *Changed*
The only legal transitions are those below and in the diagram of §5.2; any other is `CONFLICT`. `CANCELLED`, `EXPIRED`, **`REJECTED`**, `COMPLETED`, `NO_SHOW` are **absorbing**: once entered, the state never changes.

| From | To | Caused by | Guard |
|---|---|---|---|
| — | `PENDING` | OP-01 Create | BR-01, 04, 05, 07, 08; no overlap (BR-02) |
| `PENDING` | `CONFIRMED` | OP-03 Confirm | hold not expired; court active; **court does not require approval (BR-11)** |
| `PENDING` | **`PENDING_APPROVAL`** | OP-03 Confirm | hold not expired; court active; **court requires approval** |
| `PENDING` | `CANCELLED` | OP-04 Cancel; or a facility block over the slot (§9) | BR-03 for OP-04; none for a facility block (a manager/admin action, §9) |
| `PENDING` | `EXPIRED` | system, BR-06 | `hold_deadline < now` |
| **`PENDING_APPROVAL`** | `CONFIRMED` | **OP-05 Approve** | Venue Manager; `approval_deadline ≥ now`; court active |
| **`PENDING_APPROVAL`** | `REJECTED` | **OP-06 Reject** | Venue Manager; `approval_deadline ≥ now` |
| **`PENDING_APPROVAL`** | `CANCELLED` | OP-04 Cancel; or a facility block over the slot (§9) | BR-03 for OP-04; none for a facility block (a manager/admin action, §9) |
| **`PENDING_APPROVAL`** | `EXPIRED` | system, BR-12 | `approval_deadline < now` |
| `CONFIRMED` | `CANCELLED` | OP-04 Cancel; or a facility block over the slot (§9) | BR-03 for OP-04; none for a facility block (a manager/admin action, §9) |
| `CONFIRMED` | `CHECKED_IN` / `NO_SHOW` | outside baseline (§9) | — |
| `CHECKED_IN` | `COMPLETED` / `CANCELLED` | outside baseline (§9; `CANCELLED` only by a facility block) | — |

### BR-10 — Authorization — *Changed (Approve/Reject added; venue scope, v0.3)*
Create, Confirm, Cancel require authentication; Confirm and Cancel may be performed by the owner or a Venue Manager **of the court's venue (v0.3)**. **Approve and Reject require being a Venue Manager of the court's venue (or an Admin) — the owner as a player cannot decide on their own request, and neither can a manager of a different venue (v0.3).** Check Availability requires no authentication.

### BR-11 — Approval invariant — *New*
For an approval-required Resource, a reservation reaches `CONFIRMED` **only** through Approve (OP-05). No other path — Confirm, waitlist acceptance, rescheduling, a manager confirming on a player's behalf — may produce `CONFIRMED` on such a court.
*Grandfathering:* switching the flag on affects only future Confirms. Existing `CONFIRMED` reservations stay valid; an existing `PENDING` hold is evaluated when it is confirmed; an existing `PENDING_APPROVAL` request stays decidable even if the flag is later switched off.

### BR-12 — Approval deadline — *New*
When a reservation enters `PENDING_APPROVAL` it gets `approval_deadline = min(submission time + 24 h, start)` (assumption A-05: the 24 h is a product value without external source). A request is **expired** iff `approval_deadline < now`. An expired request can be neither approved nor rejected; the system moves it to `EXPIRED`, which releases the court, no later than one background cycle after the deadline (A-02). The deadline never exceeds `start`, so a request can never be decided after the slot began.

## 4. Operations

### OP-01 — Create Reservation — *Unchanged in v0.2 except BR-07's counted set; changed in v0.3 (opening hours per venue, closed weekday; VE-01.11, VE-01.12)*

**Goal / user value:** A player takes a slot on a court immediately and privately; the slot is held while they finish confirming.
**Trigger:** An authenticated User submits court, `start_time`, `end_time`. Interface: `POST /reservations`.

**Observable requirements**
- **REQ-01** — The system shall create exactly one `PENDING` reservation, owned by the caller, for an existing *active* court when the interval satisfies BR-01, BR-04 and BR-05, does not overlap any blocking reservation (BR-02) or facility block (BR-08), and the caller is within the limits of BR-07. Any other request is rejected and creates nothing.
- **REQ-02** — When several Create requests for overlapping intervals of one court are processed concurrently, **at most one** shall succeed; the others are `CONFLICT`. BR-02 holds after every commit.

**Preconditions:** authenticated; court exists and is active; valid interval; within booking window; no facility block overlap; within limits.
**Success postcondition:** one new reservation with `state = PENDING`, `user = caller`, `hold_deadline = now + 5 min`, blocking the court; audit event `CREATED`; owner notified "Slot held". The response carries id, state and hold deadline.
**State change:** `[none] → PENDING`.
**Referenced rules:** BR-01, 02, 04, 05, 06, 07, 08, 10.

**Main success scenario:** 1. Player submits court and interval. 2. System validates authentication, court, interval, window, blocks, limits. 3. System creates the reservation in `PENDING` with a 5-minute hold; the database refuses the insert if a blocking reservation overlaps. 4. System records the event and notification and returns id, state, hold deadline.

**Alternative / failure outcomes** (all *rejected*): no/invalid token → `UNAUTHENTICATED`; unknown or inactive court → `NOT_FOUND`; `start ≥ end`, naive times, duration not 60/90/120, start not on `:00`/`:30`, outside the venue's opening hours or on a day it is closed (v0.3) → `INVALID_INPUT`; outside the booking window, overlapping a facility block or a blocking reservation, or over the BR-07 limits → `CONFLICT`.

**Verification examples:** VE-01.1 – VE-01.9 as in v0.1 (executable in `test_spec_baseline.py`); **VE-01.2b** — a naive (offset-less) start or end → `INVALID_INPUT`, zero reservations, not a server error (BR-01; the test exists since C02, the id was not listed before 2026-12-08). One added consequence of BR-07's widened set: **VE-01.10** — a player with 2 `CONFIRMED` reservations and 1 `PENDING_APPROVAL` request cannot create a 4th → `CONFLICT`. **v0.3:** **VE-01.11** — the venue opens 09:00–17:00: 08:00–09:00 and 16:30–17:30 → `INVALID_INPUT`, 09:00–10:00 → created. **VE-01.12** — the venue is closed that weekday → `INVALID_INPUT`.

**Rationale:** as v0.1 (D-01). **Assumption / TBD:** A-01.

### OP-02 — Check Availability — *Unchanged (text); meaning follows the widened BR-02*

**Goal / user value:** Anyone can tell whether a court is free for a given interval.
**Trigger:** A caller asks about court C and interval I. Interface: `GET /courts/{court_id}/availability/check?start_time=…&end_time=…`.

**Observable requirement**
- **REQ-03** — For an existing, active court and a valid interval, the system shall report the interval **unavailable** iff it overlaps a reservation of that court in a blocking state, or a facility block; otherwise **available**. The report contains `available` and, when unavailable, the cause (`RESERVATION_OVERLAP`/`FACILITY_BLOCK`). No state changes. The answer is a snapshot; only OP-01 guarantees an allocation.

**Preconditions:** court exists and is active; valid interval (shape only; the booking window and limits are user-specific rules of Create).
**Success postcondition:** verdict returned; nothing created or modified. **State change:** none.
**Referenced rules:** BR-01, 02, 04, 08.

**Main success scenario:** 1. Caller submits court and interval. 2. System validates court and interval. 3. System looks for a blocking reservation or facility block overlapping the interval. 4. System returns `available` or unavailable with cause.

**Alternative / failure outcomes:** unknown or inactive court → `NOT_FOUND`; invalid interval → `INVALID_INPUT`.

**Verification examples:** VE-02.1 – VE-02.6 as in v0.1. **New: VE-02.7** — a `PENDING_APPROVAL` request makes its interval unavailable; once it is `REJECTED`, `EXPIRED` or `CANCELLED` the interval is available again. **v0.3: VE-02.8** — an interval outside the venue's opening hours → `INVALID_INPUT`.

### OP-03 — Confirm Reservation — *Changed*

**Goal / user value:** The player's held slot becomes the accepted allocation of the court — **immediately on a normal court; as a request for a manager's decision on an approval-required court.**
**Trigger:** The owner (or a Venue Manager of the court's venue, v0.3) requests confirmation of reservation X. Interface: `POST /reservations/{id}/confirm` (unchanged).

**Observable requirements**
- **REQ-04** *(changed)* — The system shall accept a Confirm only for a `PENDING` reservation whose hold is not expired and whose court is active, from its owner or a Venue Manager of the court's venue (v0.3). The outcome depends on the court: on a court that does **not** require approval the reservation becomes `CONFIRMED`; on an **approval-required** court it becomes `PENDING_APPROVAL` and receives an approval deadline (BR-12) — it does not become `CONFIRMED`. In both cases the reservation keeps blocking its court, so BR-02 remains true.
- **REQ-05** — *Unchanged.* An unconfirmed `PENDING` hold whose deadline passed shall become `EXPIRED` and stop blocking within one background cycle; until then it cannot be confirmed.
- **REQ-07** *(changed: list extended)* — Concurrent state-changing requests on the *same* reservation (Confirm, Cancel, **Approve, Reject**, hold expiry, **approval expiry**) shall take effect one after the other in some order; the later one is evaluated against the earlier one's result; a terminal state is never overwritten.

**Preconditions:** reservation exists; `state = PENDING`; `hold_deadline ≥ now`; court active; caller owner or manager.
**Success postcondition:**
- *normal court:* `CONFIRMED`; hold cleared; audit event `CONFIRMED`; owner notified "Reservation confirmed" — exactly as v0.1;
- ***approval-required court (new):*** `PENDING_APPROVAL`; hold cleared; `approval_deadline` set (BR-12); audit event `SUBMITTED`; owner notified "Approval requested"; **every Venue Manager of the court's venue and every Admin notified (v0.3)** "Approval needed". Still blocking.
**State change:** `PENDING → CONFIRMED` *or* `PENDING → PENDING_APPROVAL`.
**Referenced rules:** BR-02, 06, 09, 10, **11, 12**.

**Main success scenario:** 1. Player asks to confirm X. 2. System loads X and serialises against other changes to X. 3. System checks ownership, that X is `PENDING`, hold valid, court active. 4. System reads the court's `requires_approval`. 5a. *(normal)* System sets `CONFIRMED`. 5b. *(approval-required)* System sets `PENDING_APPROVAL`, computes the approval deadline, notifies the managers. 6. System records event and notifications and returns the reservation with its new state.

**Alternative / failure outcomes** (state unchanged): as v0.1 — unknown reservation `NOT_FOUND`, not owner/manager `FORBIDDEN`, no token `UNAUTHENTICATED`, not `PENDING` `CONFLICT` (repeat is not idempotent, D-06), hold expired `CONFLICT`, court deactivated `CONFLICT`; Confirm cannot fail on overlap (D-08). Races as v0.1 (Confirm‖Cancel → always `CANCELLED` while `now < start − 2 h` (outside the cutoff); inside that cutoff the first writer wins: Cancel first → `CANCELLED`, Confirm first → `CONFIRMED` and the player's Cancel is refused by BR-03 item 4, VE-03.6b; Confirm vs hold expiry → the deadline decides).

**Verification examples:** VE-03.1 – VE-03.7 as in v0.1 (normal court: unchanged results). **New:**
| ID | Setup → action | Expected |
|---|---|---|
| VE-03.6b *(CR-01b, 2026-12-08)* | as VE-03.6, but the slot starts in 60 min (inside the 2 h cutoff), repeated 20× | exactly one consistent outcome: Cancel 200 and `CANCELLED`, or Confirm 200, Cancel `CONFLICT` and `CONFIRMED` |
| VE-03.8 | approval-required court; `PENDING` hold; owner confirms | `PENDING_APPROVAL` (**not** `CONFIRMED`); hold cleared; deadline ≈ now + 24 h; slot still unavailable; every manager has a notification; owner has one |
| VE-03.8b | the same on a court that does **not** require approval | `CONFIRMED` immediately, exactly as in v0.1 |
| VE-03.8c *(v0.3)* | as VE-03.8, with a manager of the court's venue, a manager of another venue, and an admin | the venue's manager and the admin are notified; the other venue's manager is not |
| VE-03.9 | same as VE-03.8, but the manager confirms on the player's behalf | still `PENDING_APPROVAL` (manager Confirm is not an approval) |
| VE-03.10 | the owner confirms their own `PENDING_APPROVAL` (or `REJECTED`) reservation again | `CONFLICT`, state unchanged — Confirm is not an approval |

**Rationale:** Splitting Confirm per Resource keeps the endpoint and OP-01 stable while making the approver's decision the only door to `CONFIRMED` (D-10…D-12). **Assumption / TBD:** A-01, A-02, A-05.

### OP-04 — Cancel Reservation — *Changed (`PENDING_APPROVAL` cancellable)*

**Goal / user value:** An eligible reservation can be withdrawn and stops blocking the court.
**Trigger:** The owner (or a Venue Manager of the court's venue, v0.3) requests cancellation of X. Interface: `POST /reservations/{id}/cancel`.

**Observable requirement**
- **REQ-06** *(changed; v0.4)* — The system shall cancel a reservation iff BR-03 holds (state `PENDING`, **`PENDING_APPROVAL`** or `CONFIRMED`; `now < start`; caller owner or manager; **for a player's `CONFIRMED` reservation `now < start − 2 h`**); the cancelled reservation no longer blocks and is retained as `CANCELLED`.

**Preconditions:** X exists; `state ∈ {PENDING, PENDING_APPROVAL, CONFIRMED}`; `now < start`; caller owner or manager; **(v0.4)** if `state = CONFIRMED` and the caller is not a manager of the court's venue: `now < start − 2 h`.
**Success postcondition:** `CANCELLED` (row retained); interval available again; audit event `CANCELLED`; owner notified; a waitlisted player for exactly that slot is offered it.
**State change:** `PENDING | PENDING_APPROVAL | CONFIRMED → CANCELLED`. **Referenced rules:** BR-02, 03, 09, 10.

**Main success scenario:** 1. Player asks to cancel X. 2. System loads X and serialises. 3. System checks ownership, state, `now < start`, and **(v0.4)** for a `CONFIRMED` reservation cancelled by someone other than a manager of the court's venue (or an Admin) `now < start − 2 h` (BR-03 item 4). 4. System sets `CANCELLED`, records event and notification. 5. System returns `CANCELLED`.

**Alternative / failure outcomes** (state unchanged): unknown `NOT_FOUND`; not owner/manager `FORBIDDEN`; no token `UNAUTHENTICATED`; any other state (`CANCELLED`, `EXPIRED`, **`REJECTED`**, `CHECKED_IN`, `COMPLETED`, `NO_SHOW`) `CONFLICT`; `now ≥ start` `CONFLICT`; **(v0.4)** a player's `CONFIRMED` reservation with `now ≥ start − 2 h` `CONFLICT` (reason `CANCEL_CUTOFF_PASSED`; state, payment and audit unchanged); races → REQ-07.

**Verification examples:** VE-04.1 – VE-04.7 as in v0.1 (since v0.4 VE-04.4's boundary `now < start` is checked for a Venue Manager). **New: VE-04.8** — the owner cancels a `PENDING_APPROVAL` request before start → `CANCELLED`, interval available; a later Approve on it is `CONFLICT`.
**New in v0.4:**
- **VE-04.9** — owner, `CONFIRMED`: at `start − 2 h − 1 s` allowed; at `start − 2 h` `CONFLICT` (`CANCEL_CUTOFF_PASSED`). Through the API, a paid booking cancelled 2 h 10 min before start → `CANCELLED`, payment `REFUND_PENDING`.
- **VE-04.10** — owner cancels a paid `CONFIRMED` booking 1 h before start → `CONFLICT`; it stays `CONFIRMED`, the payment `PAID`, the interval blocked, no audit event.
- **VE-04.11** — a Venue Manager of the venue cancels that same booking 1 h before start → `CANCELLED`, payment `REFUND_PENDING`.
- **VE-04.12** — the owner withdraws a `PENDING` hold or a `PENDING_APPROVAL` request 1 h before start → `CANCELLED`.

### OP-05 — Approve Reservation — *New*

**Goal / user value:** A Venue Manager accepts a player's request, turning it into the court's accepted allocation.
**Trigger:** A Venue Manager requests approval of reservation X. Interface: `POST /reservations/{id}/approve`.

**Observable requirements**
- **REQ-08** — The system shall let a Venue Manager **of the court's venue (v0.3)** approve a reservation only if it is `PENDING_APPROVAL`, its approval deadline has not passed (BR-12) and its court is active; the reservation then becomes `CONFIRMED`. It keeps blocking its court, so BR-02 remains true. Any other caller is `FORBIDDEN`.
- **REQ-10** — An undecided `PENDING_APPROVAL` request whose deadline passed shall become `EXPIRED` and stop blocking within one background cycle; until then it can be neither approved nor rejected. The player is notified.
- **REQ-11** — For an approval-required Resource no reservation shall reach `CONFIRMED` except through this operation (BR-11): Confirm, waitlist acceptance and manager-on-behalf Confirm yield `PENDING_APPROVAL`; a `CONFIRMED` reservation on such a court cannot be rescheduled.

**Preconditions:** X exists; `state = PENDING_APPROVAL`; `approval_deadline ≥ now`; court active; caller is a manager of the court's venue or an Admin (v0.3, BR-10).
**Success postcondition:** `state = CONFIRMED`; approval deadline cleared; still blocking; audit event `CONFIRMED` with the approving manager as actor; the owner notified "Reservation approved". BR-02 holds.
**State change:** `PENDING_APPROVAL → CONFIRMED`. **Referenced rules:** BR-02, 09, 10, 11, 12.

**Main success scenario:** 1. Manager opens the pending requests and asks to approve X. 2. System checks the caller manages the court's venue or is an Admin (v0.3). 3. System loads X and serialises against other changes to X. 4. System checks state, deadline, court active. 5. System sets `CONFIRMED`, clears the deadline, records event and notification. 6. System returns `CONFIRMED`.

**Alternative / failure outcomes** (state unchanged): no token `UNAUTHENTICATED`; caller not a Venue Manager of the court's venue — including the reservation's owner, and a manager of another venue (v0.3) — `FORBIDDEN`; unknown `NOT_FOUND`; not `PENDING_APPROVAL` (already decided, cancelled, a mere `PENDING` hold, …) `CONFLICT`; approval deadline passed `CONFLICT` (the reservation stays `PENDING_APPROVAL` until the system expires it, then `EXPIRED`); court deactivated `CONFLICT`. **Approve races Cancel/Reject/expiry:** one order wins, the other is `CONFLICT` (Approve‖Reject: exactly one succeeds; Approve‖Cancel: final state `CANCELLED`, as for Confirm‖Cancel — while `now < start − 2 h`; inside it the first writer wins by the same argument as VE-03.6b; not separately tested for Approve).

**Verification examples**
| ID | Setup → action | Expected |
|---|---|---|
| VE-05.1 | `PENDING_APPROVAL`; manager approves | `CONFIRMED`; deadline cleared; still unavailable; event `CONFIRMED` with the manager as actor; owner notified |
| VE-05.2 | the owner (a player) approves own request | `FORBIDDEN`; still `PENDING_APPROVAL` |
| VE-05.3 | approve a `PENDING` hold / a `CONFIRMED` / a `REJECTED` reservation | `CONFLICT`, state unchanged |
| VE-05.4 | deadline in the past, sweep not yet run → approve | `CONFLICT`, still `PENDING_APPROVAL` (VE-07.1 for what happens next) |
| VE-05.4b | court deactivated after submission → approve | `CONFLICT`, still `PENDING_APPROVAL` |
| VE-05.5 | a manager approves a request that this same manager submitted | allowed (A-06) |
| VE-05.6 | manager approves and manager rejects concurrently, repeated 20× | exactly one succeeds; final state is `CONFIRMED` or `REJECTED` accordingly; never both |
| VE-05.7 | approval-required court's `CONFIRMED` reservation cannot be rescheduled; a normal court's can; a `PENDING` hold on it can | `CONFLICT` / success / success (REQ-11) |
| VE-05.7b | a reschedule sent while a Confirm/Approve of the same reservation is in flight | it waits for that decision and is evaluated against its result (a request submitted meanwhile can no longer be moved) |
| VE-05.8 | approve and the owner's cancel concurrently, repeated 20× | the cancel always succeeds and the final state is always `CANCELLED` (same rule as Confirm‖Cancel; here `now < start − 2 h` — inside it the first writer wins by the same argument as VE-03.6b, not separately tested for Approve) |
| VE-05.9 *(v0.3)* | a manager of another venue approves | `FORBIDDEN`; still `PENDING_APPROVAL` |
| VE-05.10 *(v0.3)* | a manager of another venue approves **their own** request at this venue | `FORBIDDEN` — owning the request doesn't make them an approver here |

**Rationale:** The approver's explicit decision is the whole point of the change; requiring a venue manager's decision and a deadline keeps a request from blocking a slot indefinitely.
**Assumption / TBD:** A-05 (24 h), A-06 (no separation of duties).

### OP-06 — Reject Reservation — *New*

**Goal / user value:** A Venue Manager declines a request; the slot is released and the player learns the outcome.
**Trigger:** A Venue Manager requests rejection of X. Interface: `POST /reservations/{id}/reject`.

**Observable requirement**
- **REQ-09** — The system shall let a Venue Manager **of the court's venue (v0.3)** reject a reservation only if it is `PENDING_APPROVAL` and its approval deadline has not passed; the reservation then becomes `REJECTED` (terminal), no longer blocks its court, and its owner is notified. Any other caller is `FORBIDDEN`.

**Preconditions:** X exists; `state = PENDING_APPROVAL`; `approval_deadline ≥ now`; caller is a manager of the court's venue or an Admin (v0.3, BR-10).
**Success postcondition:** `state = REJECTED`; the interval is available again (OP-02); audit event `REJECTED` (manager as actor); owner notified "Request rejected"; a waitlisted player for exactly that slot is offered it (§9).
**State change:** `PENDING_APPROVAL → REJECTED`. **Referenced rules:** BR-02, 09, 10, 12.

**Main success scenario:** 1. Manager asks to reject X. 2. System checks the caller manages the court's venue or is an Admin (v0.3). 3. System loads X and serialises. 4. System checks state and deadline. 5. System sets `REJECTED`, records event and notification, offers the slot to the waitlist. 6. System returns `REJECTED`.

**Alternative / failure outcomes** (state unchanged): no token `UNAUTHENTICATED`; not a Venue Manager `FORBIDDEN`; unknown `NOT_FOUND`; not `PENDING_APPROVAL` `CONFLICT`; deadline passed `CONFLICT`; races as OP-05.

**Verification examples**
| ID | Setup → action | Expected |
|---|---|---|
| VE-06.1 | `PENDING_APPROVAL`; manager rejects | `REJECTED`; interval available; event `REJECTED`; owner notified; a waitlisted player is offered the slot |
| VE-06.2 | a player (owner or not) rejects | `FORBIDDEN`; unchanged |
| VE-06.3 | reject a `PENDING` / `CONFIRMED` / already `REJECTED` reservation | `CONFLICT`, unchanged |
| VE-06.4 | deadline in the past → reject | `CONFLICT`, still `PENDING_APPROVAL` |
| VE-06.5 | after `REJECTED`, the same player creates the same slot again | succeeds (released) |
| VE-06.6 *(v0.3)* | a manager of another venue rejects | `FORBIDDEN`; unchanged |

**Rationale:** Reject is a goal of its own, not a side effect: the player must be told, and the slot must reach the waitlist. **Assumption / TBD:** a free-text reason for the player is *not* specified (future).

### System behaviour — approval expiry (REQ-10) — *New*

| ID | Setup → action | Expected |
|---|---|---|
| VE-07.1 | request with deadline in the past; run one background cycle | `EXPIRED`; interval available; owner notified; event `EXPIRED`; a waitlisted player offered the slot; a late Approve/Reject is `CONFLICT` |
| VE-07.2 | *delay:* request with a valid deadline; run a cycle | untouched: still `PENDING_APPROVAL`, still blocking; not confirmed by the passage of time |
| VE-07.3 | deadline rule | `approval_deadline = min(submission + 24 h, start)`: exactly `start` when the slot is closer than 24 h; submission + 24 h otherwise (boundary tested with injected clock) |

### Approval-required Resources without bypass (REQ-11) — *New*

| ID | Setup → action | Expected |
|---|---|---|
| VE-08.1 | approval-required court; the waitlisted player accepts an offer | reservation is `PENDING_APPROVAL`, **not** `CONFIRMED`; managers notified |
| VE-08.2 | the state machine is asked directly for `PENDING → CONFIRMED` on an approval-required court | `CONFLICT` (guard in the lifecycle, independent of the endpoint) |
| VE-08.3 | *grandfathering:* a `CONFIRMED` reservation exists, the flag is switched on | it stays `CONFIRMED`; a `PENDING` hold created before the switch, confirmed after it, becomes `PENDING_APPROVAL` |
| VE-08.4 | only a Venue Manager can switch `requires_approval`; players can read it | manager succeeds; player `FORBIDDEN`; the court read model exposes the flag |

## 5. Behaviour views

### 5.1 Use case diagram — *Changed (two use cases for an existing actor)*

```mermaid
flowchart LR
    P(["Player"]):::actor
    M(["Venue Manager"]):::actor

    subgraph SYS["Courtly reservation system"]
        direction TB
        UC1(["OP-01 Create Reservation"])
        UC2(["OP-02 Check Availability"])
        UC3(["OP-03 Confirm Reservation"])
        UC4(["OP-04 Cancel Reservation"])
        UC5(["OP-05 Approve Reservation"]):::new
        UC6(["OP-06 Reject Reservation"]):::new
    end

    P --- UC1
    P --- UC2
    P --- UC3
    P --- UC4
    M --- UC2
    M --- UC3
    M --- UC4
    M --- UC5
    M --- UC6

    classDef actor fill:#fff,stroke:#333,stroke-width:2px;
    classDef new stroke:#c60,stroke-width:2px;
```

Orange use cases are new in v0.2. **No new actor** — the Venue Manager is the approver — and **no external actor**: notifications remain in-app. (Outside this baseline the in-app notifications are also sent as browser Web Push through an outbox, ADR-005; the push service is not an actor of these use cases.) Hold and approval expiry are system-triggered behaviour and appear in the activity diagrams, not as an actor goal.

**(v0.3)** An Admin acts as a Venue Manager of every venue (§1, BR-10) and performs the same use cases as the Venue Manager; it is a scope of that actor, not a separate actor with its own goals.

### 5.2 State diagram — *Changed*

```mermaid
stateDiagram-v2
    [*] --> PENDING : create [valid slot, no overlap, limits ok]
    PENDING --> CONFIRMED : confirm [hold valid, court active, no approval needed]
    PENDING --> PENDING_APPROVAL : confirm [hold valid, court active, approval required]
    PENDING --> CANCELLED : cancel [now before start]; or facility block (manager)
    PENDING --> EXPIRED : hold deadline passed (system)

    PENDING_APPROVAL --> CONFIRMED : approve [manager, deadline not passed, court active]
    PENDING_APPROVAL --> REJECTED : reject [manager, deadline not passed]
    PENDING_APPROVAL --> CANCELLED : cancel [now before start]; or facility block (manager)
    PENDING_APPROVAL --> EXPIRED : approval deadline passed (system)

    CONFIRMED --> CANCELLED : cancel [now before start; player: before start - 2 h]; or facility block (manager)

    CONFIRMED --> CHECKED_IN : check-in
    CONFIRMED --> NO_SHOW : slot ended, never checked in (system)
    CHECKED_IN --> COMPLETED : slot ended (system)
    CHECKED_IN --> CANCELLED : facility block (manager)

    CANCELLED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
    COMPLETED --> [*]
    NO_SHOW --> [*]

    classDef outside stroke-dasharray:4 3,fill:#f2f2f2,stroke:#888
    classDef added stroke:#c60,stroke-width:3px
    class CHECKED_IN,COMPLETED,NO_SHOW outside
    class PENDING_APPROVAL,REJECTED added
```

Orange states are new in v0.2; dashed states are fulfilment, outside this baseline (§9). States that block the court: `PENDING`, `PENDING_APPROVAL`, `CONFIRMED`, `CHECKED_IN`. This diagram and the table in BR-09 say the same thing.

### 5.3 Activity diagrams

*(Errata 2026-12-08 (3).)* The order of the authorisation, existence and lock nodes is illustrative where the check needs X: for OP-03, OP-04 and the venue scope of OP-05/OP-06 (and step 2 of their main scenarios), X is loaded and locked first, because the court's venue is only known from X; only the role check (Venue Manager or Admin) of OP-05/OP-06 runs before X is loaded. Which rejection is reported when several apply is unspecified (§1).

**OP-01 Create Reservation** — *Unchanged*
```mermaid
flowchart TD
    S([Player submits court and interval]) --> A{Authenticated?}
    A -- no --> R1[/Reject: UNAUTHENTICATED/]
    A -- yes --> B{Court exists and active?}
    B -- no --> R2[/Reject: NOT_FOUND/]
    B -- yes --> C{"Valid interval? BR-01, BR-04"}
    C -- no --> R3[/Reject: INVALID_INPUT/]
    C -- yes --> D{"Within booking window? BR-05"}
    D -- no --> R4[/Reject: CONFLICT/]
    D -- yes --> E{"No facility block, within limits? BR-07, BR-08"}
    E -- no --> R4
    E -- yes --> F["Insert reservation as PENDING with 5 min hold"]
    F --> G{"Overlaps a blocking reservation? BR-02, enforced by the database"}
    G -- yes --> R4
    G -- no --> H["Record CREATED event, notify owner"]
    H --> I([Return id, state PENDING, hold deadline])
```

**OP-02 Check Availability** — *Unchanged (blocking set follows BR-02)*
```mermaid
flowchart TD
    S([Caller submits court and interval]) --> B{Court exists and active?}
    B -- no --> R1[/Reject: NOT_FOUND/]
    B -- yes --> C{"Valid interval? BR-01, BR-04"}
    C -- no --> R2[/Reject: INVALID_INPUT/]
    C -- yes --> D{"Overlaps a facility block?"}
    D -- yes --> U1([Return unavailable: FACILITY_BLOCK])
    D -- no --> E{"Overlaps a PENDING, PENDING_APPROVAL, CONFIRMED or CHECKED_IN reservation?"}
    E -- yes --> U2([Return unavailable: RESERVATION_OVERLAP])
    E -- no --> OK([Return available])
```

**OP-03 Confirm Reservation** — *Changed: branches on the court*
```mermaid
flowchart TD
    S([Owner or manager confirms X]) --> A{Authenticated, owner or manager?}
    A -- no --> R1[/Reject: UNAUTHENTICATED or FORBIDDEN/]
    A -- yes --> L["Load X and lock it against concurrent changes"]
    L --> B{"X exists and is PENDING?"}
    B -- no --> R2[/Reject: NOT_FOUND or CONFLICT/]
    B -- yes --> C{"Hold not expired? BR-06"}
    C -- no --> R3[/Reject: CONFLICT/]
    C -- yes --> D{Court active?}
    D -- no --> R3
    D -- yes --> Q{"Court requires approval? BR-11"}
    Q -- no --> E["Set CONFIRMED, clear hold, record event, notify owner"]
    E --> F([Return CONFIRMED])
    Q -- yes --> G["Set PENDING_APPROVAL, clear hold, set approval deadline BR-12"]
    G --> H["Record SUBMITTED event, notify owner, the managers of the court's venue and every Admin (v0.3)"]
    H --> I([Return PENDING_APPROVAL])
```

**OP-04 Cancel Reservation** — *Changed: PENDING_APPROVAL added; cancellation cutoff (v0.4)*
```mermaid
flowchart TD
    S([Owner or manager cancels X]) --> A{Authenticated, owner or manager?}
    A -- no --> R1[/Reject: UNAUTHENTICATED or FORBIDDEN/]
    A -- yes --> L["Load X and lock it against concurrent changes"]
    L --> B{"X exists?"}
    B -- no --> R2[/Reject: NOT_FOUND/]
    B -- yes --> C{"State is PENDING, PENDING_APPROVAL or CONFIRMED?"}
    C -- no --> R3[/Reject: CONFLICT/]
    C -- yes --> D{"now before start? BR-03"}
    D -- no --> R3
    D -- yes --> K{"(v0.4) CONFIRMED and caller is not a manager of the court's venue or an Admin?"}
    K -- yes --> K2{"now before start - 2 h? BR-03 item 4"}
    K2 -- no --> R5[/Reject: CONFLICT, CANCEL_CUTOFF_PASSED/]
    K2 -- yes --> E
    K -- no --> E["Set CANCELLED, record event, notify owner, offer slot to waitlist"]
    E --> F([Return CANCELLED, slot is free again])
```

**OP-05 Approve Reservation** — *New*
```mermaid
flowchart TD
    S([Manager approves X]) --> A{Authenticated?}
    A -- no --> R1[/Reject: UNAUTHENTICATED/]
    A -- yes --> M{"Manager of the court's venue, or Admin? (v0.3, BR-10)"}
    M -- no --> R2[/Reject: FORBIDDEN/]
    M -- yes --> L["Load X and lock it against concurrent changes"]
    L --> B{"X exists?"}
    B -- no --> R3[/Reject: NOT_FOUND/]
    B -- yes --> C{"State is PENDING_APPROVAL?"}
    C -- no --> R4[/Reject: CONFLICT/]
    C -- yes --> D{"Approval deadline not passed? BR-12"}
    D -- no --> R4
    D -- yes --> E{Court active?}
    E -- no --> R4
    E -- yes --> F["Set CONFIRMED, clear deadline, record event with manager as actor, notify owner"]
    F --> G([Return CONFIRMED])
```

**OP-06 Reject Reservation** — *New*
```mermaid
flowchart TD
    S([Manager rejects X]) --> A{Authenticated?}
    A -- no --> R1[/Reject: UNAUTHENTICATED/]
    A -- yes --> M{"Manager of the court's venue, or Admin? (v0.3, BR-10)"}
    M -- no --> R2[/Reject: FORBIDDEN/]
    M -- yes --> L["Load X and lock it against concurrent changes"]
    L --> B{"X exists?"}
    B -- no --> R3[/Reject: NOT_FOUND/]
    B -- yes --> C{"State is PENDING_APPROVAL and deadline not passed?"}
    C -- no --> R4[/Reject: CONFLICT/]
    C -- yes --> F["Set REJECTED, record event, notify owner, offer slot to waitlist"]
    F --> G([Return REJECTED, slot is free again])
```

**System sweep — hold expiry (REQ-05) and approval expiry (REQ-10)** — *the second half is new*
```mermaid
flowchart TD
    T([Timer tick, every cycle]) --> Q1["Lock PENDING reservations with hold deadline before now, skipping rows a request currently holds"]
    Q1 --> X1["Set EXPIRED, record event, notify owner, offer slot to waitlist"]
    T --> Q2["Lock PENDING_APPROVAL requests with approval deadline before now, skipping locked rows"]
    Q2 --> X2["Set EXPIRED with note undecided, record event, notify owner, offer slot to waitlist"]
```

## 6. Requirement acceptance review

Each accepted requirement went through the nine questions. Feasibility and consistency were checked jointly across all requirements in §7.

| REQ | Meaning made precise | Need — why | Observable? | Verified by | State / time | Concurrency | Uncertainty |
|---|---|---|---|---|---|---|---|
| **REQ-01** Create | "Valid" = BR-01/04/05; "blocking" = BR-02 | Book without phoning the venue | Outcome as reservations existing/not; hold length is the only number | VE-01.1 – 01.12 (incl. 01.2b) | `now` (BR-05), existing reservations | → REQ-02 (overlap only); the BR-07 limit and the BR-08 block are checked without a lock and are not guaranteed under concurrent Create (accepted risk R-10) | A-01 |
| **REQ-02** Create races | "At most one" among overlapping intervals of one court | Friday-18:00 rush (Project Frame Q) | Count of successes only; the mechanism is ADR-001 | VE-01.9 | arrival order irrelevant | *is* the requirement | — |
| **REQ-03** Availability | Overlap with a blocking reservation or facility block; user rules excluded | See what is free before booking | Verdict + cause, no state change | VE-02.1 – 02.8 | snapshot; touching = free | may be stale by Create — stated | — |
| **REQ-04** Confirm *(changed)* | Preconditions enumerated; result depends on the court | Player commitment; the change: some courts need a decision | Result state per court type | VE-03.1 – 03.10 | hold deadline (strict `<`) | serialised, REQ-07 | A-01 |
| **REQ-05** Hold expiry | `created_at + 5 min`; release within one cycle | Abandoned holds must not block | Court available again; `EXPIRED` | VE-03.3, 03.7 | asynchronous by ≤ 1 cycle | → REQ-07 | A-01, A-02 |
| **REQ-06** Cancel *(changed; v0.4)* | BR-03 incl. `PENDING_APPROVAL`; item 4 for a player's `CONFIRMED` | Free a slot early; withdraw a request; the venue keeps late slots | Result state + slot free; a refusal changes nothing | VE-04.1 – 04.12 | strict `now < start`; player on `CONFIRMED` strict `now < start − 2 h` | → REQ-07 | A-03, A-07 |
| **REQ-07** Serialisation *(extended)* | One-after-the-other; terminal states absorbing | Race outcomes defined, not accidental | Final state well-defined | VE-03.6, 03.6b, 05.6, 05.7b, 05.8 | — | *is* the requirement | — |
| **REQ-08** Approve *(new)* | Manager-only; `PENDING_APPROVAL`; deadline; court active | The change itself | Result state + who may | VE-05.1 – 05.6, 05.8 – 05.10 | approval deadline `≥ now` | Approve‖Reject/Cancel → REQ-07 | A-05, A-06 |
| **REQ-09** Reject *(new)* | Manager-only; `PENDING_APPROVAL`; releases the slot | "Approval may be rejected" | Result state, slot free, owner told | VE-06.1 – 06.6 | approval deadline `≥ now` | → REQ-07 | reason text: future |
| **REQ-10** Approval expiry *(new)* | `min(submission + 24 h, start)`; released within one cycle | "Approval may expire"; a request must not block a slot forever | Court available again; `EXPIRED`; owner told | VE-07.1 – 07.3 | time-driven; the "delay" case VE-07.2 | → REQ-07 | 24 h: A-05; ≤ 30 s: A-02 |
| **REQ-11** No bypass *(new)* | On an approval-required court, `CONFIRMED` only via Approve | The change is worthless if any path skips it | Outcome per path | VE-05.7, 08.1 – 08.4 | grandfathering rule | — | — |

*Not accepted as requirements:* "use a scheduler/queue for expiry", "use an exclusion constraint / row locks" (design — C03, ADR-001); "the manager must be notified within N seconds" (no measurable threshold, would be invented precision — notification *existence* is specified, latency is not); "send an e-mail to the manager" (external boundary that does not exist, U-01).

## 7. Consistency review

| Check | Result |
|---|---|
| Create vs. Confirm | Create still allocates via a hold; Confirm branches per court. Consistent. |
| Availability vs. Confirm | Both use BR-02's set, now with `PENDING_APPROVAL`. **Found while extending it:** the constraint's `WHERE`, the "active statuses" tuple and the availability check are separate definitions (AD-2). All three updated and covered by VE-02.7; the per-user limit (BR-07), the fourth place AD-2 names, is covered by VE-01.10. |
| Cancel vs. state diagram | Text and diagram both allow `PENDING`, `PENDING_APPROVAL`, `CONFIRMED` → `CANCELLED` before start (for a player's `CONFIRMED`: before `start − 2 h`, v0.4), and nothing else by OP-04; a facility block (§9) is the only other way in. Consistent. |
| *(v0.4, added 2026-12-08)* Cancel cutoff vs. state diagram / REQ-07 | The §5.2 `CONFIRMED` → `CANCELLED` guard and BR-03 item 4 agree. The race outcome inside the cutoff was not checked when v0.4 was written; found 2026-12-08 (CR-01b, VE-03.6b). |
| Interval semantics | BR-01 unchanged; approval adds no new time semantics except BR-12's `min(...)`. |
| Use case diagram vs. text | Every OP-01…06 has an actor and a goal in §5.1; every goal has an OP. No orphan. |
| State diagram vs. text | Every transition in §5.2 appears in BR-09 and is caused by an operation (OP-01…OP-06), a system rule (BR-06, BR-12), or the facility-block action (§9, the → `CANCELLED` edges); the fulfilment edges are outside the baseline. *(Reworded 2026-12-08: it said "in exactly one operation or system rule", which errata (2) had made untrue.)* |
| **Found — other doors to `CONFIRMED`** | Tracing the code showed the waitlist acceptance created `CONFIRMED` directly and reschedule moved an approved booking. Both would have bypassed approval; REQ-11 and BR-11 close them (`change-c02-impact.md` §3). |
| Requirement vs. design | Row locks, worker, constraint are design, not requirements (§6, last paragraph). |
| Uncertainty vs. invented precision | 24 h approval window (A-05) and the separation-of-duties stance (A-06) are labelled assumptions, not facts. |
| Project Frame vs. this spec | The Frame's open Unknown ("does confirmation need manager approval?") is answered: per court, by flag (U-02 resolved). |

## 8. Decisions, assumptions, unknowns

### Decisions (v0.1's D-01…D-09 stand, except: D-03 is extended by D-16; D-04 holds only for a cancel before `start − 2 h` since v0.4 (CR-01b, VE-03.6b; inside the cutoff the first writer wins); D-09 is scoped to the court's venue by D-21 (v0.3))
| ID | Decision | Alternative rejected | Why |
|---|---|---|---|
| D-10 | Approval is a property of the **Resource** (`requires_approval`), decided at Confirm time | A property of the user, or of the reservation at Create | The change card says "some Resources"; Create stays stable |
| D-11 | Create is unchanged; approval starts at Confirm | Create goes straight to `PENDING_APPROVAL` on such courts | Smallest change surface; the player still gets the private 5-minute hold to decide |
| D-12 | Confirm on an approval-required court is a **submission** (`PENDING → PENDING_APPROVAL`); one endpoint, the server decides | A separate "submit" endpoint the client must choose | Clients cannot pick the wrong door; the invariant lives on the server |
| D-13 | `PENDING_APPROVAL` **blocks** the Resource | Non-blocking until approved | No conflict-resolution after a human decision; same reasoning as D-01 |
| D-14 | Any Venue Manager may approve or reject, including the requester's own request | Separate approver role; approver ≠ requester | Single small venue; a stuck-request risk outweighs the gain (A-06) |
| D-15 | BR-11 is enforced in the lifecycle itself, and waitlist acceptance / reschedule are closed | Enforce in the confirm endpoint only | A guard in one endpoint is bypassed by the next path (found: waitlist, reschedule) |
| D-16 | A `PENDING_APPROVAL` request can be cancelled (withdrawn) before start | Only the manager can end it | The player must be able to retract a request |
| D-17 | An undecided request ends as `EXPIRED`; `REJECTED` is a separate terminal state | New `APPROVAL_EXPIRED`; fold `REJECTED` into `CANCELLED` | Same effect and meaning as a hold timeout; a manager's decision is not a withdrawal |
| D-18 | Notifications are in-app: managers on submission; the player on approve/reject/expiry (the same notifications also go out as browser Web Push, outside this baseline, ADR-005) | E-mail | U-01 |
| D-19 | Switching the flag is grandfathered (BR-11) | Re-approve everything | Existing confirmed bookings were valid when made |
| D-20 | Approve does not re-check overlap | Re-check | It cannot fail: the request already blocks (D-13) |
| D-22 *(v0.4)* | The cancellation cutoff binds the player on a `CONFIRMED` booking only; a manager of the venue may cancel until start; no grandfathering of bookings made before the change | Forfeit the payment instead of refusing (option B); a cutoff per venue (option D, deferred); cutoff on `PENDING_APPROVAL` too | B moves risk into refunds without stopping the late cancel; a hold or request is not a commitment yet; bookings are at most 14 days ahead (BR-05), so the effect on old bookings ends after 14 days (`intent-and-change.md` § "C08 / CR-01") |
| D-21 *(v0.3)* | The approver (and Confirm/Cancel on someone else's behalf) is scoped to the court's **venue**; an Admin covers every venue. D-14 still holds *within* a venue | Keep any manager approving anywhere | D-14's premise "single small venue" no longer holds once courts belong to several venues (ADR-008) |

### Assumptions (A-01…A-03 as in v0.1; A-04 since v0.3: several venues, all in one time zone, Europe/Prague)
| ID | Assumption | Note |
|---|---|---|
| A-05 | Approval window is **24 h**, capped at the slot start | Product value, no external source; tunable (`rules.APPROVAL_WINDOW_HOURS`); to be confirmed with the venue. |
| A-06 | No separation of duties: a manager may decide on their own request | See D-14. |
| A-07 *(v0.4)* | The cancellation cutoff is **2 h** | Product value, no external source; challenged by the CR-01 peer review (2026-12-07) and kept by the team on 2026-12-08 (`intent-and-change.md` § "Team response to the peer review"), with a trigger to revisit; tunable (`rules.CANCEL_CUTOFF_HOURS`, mirrored in the frontend's `lib/slots.ts`); to be confirmed with a real venue. The reminder (`rules.REMINDER_LEAD`) also fires 2 h before start, i.e. when cancelling ends. |

### Unknowns
| ID | Unknown | Resolution |
|---|---|---|
| U-01 | E-mail / external notification to managers and players | Open; in-app only. Driver AD-5 for C03. |
| U-02 | Manager approval needed? | **Resolved by this change**: per court. |
| U-03 | Should a rejection carry a reason shown to the player? | Open; not specified in v0.2. |
| U-04 | Should moving a `CONFIRMED` booking on an approval court trigger re-approval instead of being refused? | Open; refusing is the safe minimum (D-15). |

## 9. Outside this baseline
As in v0.1: check-in/completion/no-show; facility blocks (they also cancel `PENDING` holds and `PENDING_APPROVAL` requests they overlap); waitlist (offered after a Cancel, Reject or either expiry; **on an approval-required court an accepted offer becomes `PENDING_APPROVAL`, REQ-11**); rescheduling (**refused for a `CONFIRMED` reservation on an approval-required court, REQ-11**); recurring series (each occurrence is confirmed individually, so each is approved individually); guests, join requests, cost split; reviews, favourites, achievements; calendar export; admin reports; the day-view availability read model (G-01, closed: it now shows facility blocks); the community layer (chat, teams, follows and player profiles, the activity feed, skill ratings, challenges and the leaderboard) and Web Push subscriptions; the UI and i18n. The UI change for C02 (badges, the manager's approval queue, the court flag) is implemented but not specified here. **v0.3:** court pricing (rates by weekday and time, the price quoted when booking — ADR-009) is outside the baseline like the cost split it feeds. So are payments (ADR-010): paying never changes a reservation's state, and a released reservation's online payment is refunded.

## 10. Verification traceability
Every `VE-*` is executable: VE-01…VE-04 in `backend/tests/test_spec_baseline.py` (v0.1, still green under v0.2; including VE-01.2b and VE-03.6b, CR-01b, 2026-12-08), VE-01.10, VE-02.7, VE-03.8, 03.8b, 03.9, 03.10, VE-04.8 and VE-05…VE-08 in `backend/tests/test_approval_api.py`, including the v0.3 examples VE-03.8c, VE-05.9, VE-05.10 and VE-06.6; the v0.3 opening-hours examples VE-01.11, VE-01.12 and VE-02.8 are in `backend/tests/test_opening_hours_api.py`; the v0.4 examples VE-04.9…VE-04.12 are in `backend/tests/test_cancel_cutoff_api.py`. Tests carry the VE id as the start of their name. Two further tests in `test_approval_api.py` are guards rather than examples: the exclusion constraint must block exactly the states in `ACTIVE_RESERVATION_STATUSES` (mechanising known pitfall #4 / driver AD-2), and a `PENDING_APPROVAL` reservation must be `TENTATIVE` in the calendar export. The live run of the operations is recorded in `evidence-and-evolution.md`.

## 11. Approval

**v0.4** becomes approved by the team when every member below has reviewed the parts marked **(v0.4)** (the table at the top lists them) and ticks their line; approving the pull request that introduces them counts.

- [x] Adam Vrána (merged PR #102, 2026-11-30)
- [x] Marek Tyl (author)
- [x] Josef Glogar
- [x] Adam Mikoláš

Date of approval: 2026-12-05

Recorded on 2026-12-05: team member Marek Tyl stated in a Claude Code session that Josef Glogar and Adam Mikoláš had approved v0.4 verbally; their ticks and the date were entered on that statement. No written review comment exists for it.

*Errata 2026-12-08 (CR-01b, the specified race outcome inside the cutoff; code behaviour unchanged):* reviewed and accepted by Adam Vrána on 2026-12-08.

*Errata 2026-12-08 (2) and (3)* (facility-block cancel named on every → `CANCELLED` edge; the clarifications listed in the table at the top; code unchanged): no separate team review recorded.

*Written approval 2026-12-08:* Adam Mikoláš approved v0.4 including the CR-01b errata in writing on PR #100 (comment by M1ko20, 2026-12-08 07:30 UTC, https://github.com/tylmarek1/C01/pull/100#issuecomment-7509612900). Josef Glogar approved the same in writing on PR #100 (comment by Pepanoss, 2026-12-08 08:09 UTC, https://github.com/tylmarek1/C01/pull/100#issuecomment-7510486383). The 2026-12-05 verbal approvals are thereby confirmed in writing; Marek Tyl (author of v0.4) has not separately re-approved the errata.

The v0.3 record follows unchanged.

v0.2's approval is recorded in `specification-v0.2.md` §11 (approved 2026-10-12). v0.3 becomes **approved by the team** when every member below has reviewed the parts marked **(v0.3)** (the table at the top lists them) and ticks their line; approving the pull request that introduces them counts.

- [x] Adam Vrána
- [x] Marek Tyl
- [x] Josef Glogar
- [x] Adam Mikoláš

Date of approval: 2026-10-12

Recorded on 2026-10-12: team member Vrána (the repository's git user) stated in a Claude Code session that the whole team had approved every specification baseline; the ticks and the date above were entered on that statement.
