# Project State

This file is a **state index**, not a source of truth for requirements —
it exists so a new session doesn't have to re-derive "where are we" from
scratch. It records *what phase the project is in* and *what's evidenced*;
it does not define *what the rules are* (that's `docs/specification.md`)
or *what the course requires* (that's `docs/course/`).

**Keep this file current.** Any workflow in `.claude/workflows/` that
completes a phase, an operation, or a gate item updates this file as its
last step. If you finish work that changes the picture below and don't
update this file, the next session will start from a wrong premise.

---

## Current phase

**C01–C11: DONE (C07–C08 graded with the final submission; C08 peer review done 2026-12-07, after implementation). C12: DONE — method-A sessions with readback 2026-12-07 (P1, P4, P5 on `v4.2.4`) and 2026-12-08 (P6 and P7 on `v4.2.6`, P7 a stranger to the team; A1, A2 successful), after an exploratory session 2026-12-06 without readback. Final submission: READY — tag `final-submission` on release `v4.2.7` (behaviour identical to `v4.2.6`) + docs, ZIP per `SUBMISSION.md` §1; upload to LMS by the team** (`SUBMISSION.md`; CP1 and CP2 are graded from it, no oral defence). **C01: DONE.** **C02: DONE**: the team
approved specification baselines v0.1, v0.2 and v0.3 on 2026-10-12, which
was the last open gate. **C03: DONE**: Part A
(AS-IS trace) and B–M (drivers → ADR-005 → TO-BE views → outbox implementation
→ verification) for Confirm Reservation, evidence in `docs/evidence-and-evolution.md`.
**C04: does not exist.** C03 took its place in the course, so there is no
C04 assignment and nothing to track. **C05: DONE**: detailed design of the
Reservation Lifecycle. **C06: DONE**: we assessed another team's project
(team member Marek Tyl, GitLab MR `danielkodrla/swi!6`, 2026-10-19), and team HAH assessed
ours (`v4.1.0`). Both of HAH's verified findings are dispositioned and closed in `v4.1.1`.

| | |
|---|---|
| C01 | **DONE** — all 15 `docs/course/C01.md` §10 items evidence-backed complete |
| C02 | **DONE**. Baseline v0.1 and the "approval process" change (v0.2) are engineering-complete and evidenced, and both were approved by the team on 2026-10-12 (§11 of `docs/specification-v0.1.md` and `docs/specification-v0.2.md`) |
| Specification baseline | v0.4 — `docs/specification.md` (2026-11-29, C08 CR-01 cancellation cutoff), approved by all four members on 2026-12-05 (§11; the two verbal approvals confirmed in writing by Adam Mikoláš and Josef Glogar on PR #100 on 2026-12-08). Frozen: v0.1 `docs/specification-v0.1.md`, v0.2 `docs/specification-v0.2.md`, v0.3 `docs/specification-v0.3.md` (approved 2026-10-12) |
| C03 | **DONE** (assignment: `docs/course/C03.md`). Part A + B–L in `docs/architecture-and-decisions.md` (§ "C03 Part A", § "C03 — Architecture", ADR-005); evidence (M) in `docs/evidence-and-evolution.md` § "C03 — Architecture Evidence". Commit/tag: implementation merged to `main` in PR #71 (`da3158d`), tag `c03-architecture`. Follow-up 2026-10-08 (PR #76): waitlist accept, the one path that bypassed the Lifecycle, now goes through it (amendment at the end of `docs/architecture-and-decisions.md`). No C03 item open |
| C04 | **Does not exist**: C03 took its place in the course (stated by the team, 2026-10-12) |
| C06 | **DONE** (assignment: `docs/course/C06.md`). Assessed by HAH on `v4.1.0`; owner disposition (F1, F2 accepted and fixed, F3 rejected candidate) in `docs/evidence-and-evolution.md` § "C06 Internal Evidence Assessment"; fixes in tag `v4.1.1` |
| C07–C08 | **DONE, refreshed for the final submission** (assignment: `docs/course/C07-C08.md`). Presented on `v4.1.0` (report date 2026-11-01; the defence date is not recorded) from files outside the repo (kept unchanged in `docs/cp1-presented-2026-11-01/`; what they got wrong: `docs/evidence-and-evolution.md` § "Follow-up 2026-11-29"). CP1 is graded from the final submission (no defence), so A and C were rebuilt on `v4.2.3` in `docs/cp1-final-2026-12/` (A written, five steps; C the six-slide template). B: the register A and C were written against, § "Risk register at `v4.2.3`"; current at submission: § "Risk register at `v4.2.4`" with § "Follow-up 2026-12-08" (R-01…R-10, I-1…I-12) |
| C08 | **DONE; peer review 2026-12-07, after implementation; A-07 answered 2026-12-08 (kept at 2 h)** (assignment: `docs/course/C08.md`): CR-01 cancellation cutoff. Change Card `docs/intent-and-change.md` § "C08 / CR-01" (ACCEPT A); TC-C08-01/02 PASS on the before baseline (`docs/evidence-and-evolution.md` § "C08 — Controlled Change evidence"). PR #100 merged by Josef Glogar (non-author) 2026-11-30, without review comments; the Change Card's peer review (C08 DoD) was done 2026-12-07, after implementation (`docs/intent-and-change.md` § "Peer review (2026-12-07)") |
| C09 | **DONE; release decision CONDITIONAL from `v4.2.0` to `v4.2.6`, READY on 2026-12-08 once A-07 was answered** (assignment: `docs/course/C09.md`): CR-01 in PR #102 (merged by Adam Vrána), release `v4.2.0`. CI green; clean clone on a second machine (Windows) found and fixed two portability defects, then 515 passed. Spec v0.4 approved by all four (2026-12-05). Open: nothing for step 5 — the clean checkout by a member other than the author ran 2026-12-07 (Josef Glogar, macOS, 558 passed); repeated with a log 2026-12-08 on `cedf11a` (code `v4.2.6`), 562 passed (`docs/logs/clean-checkout-josef-2026-12-08.txt`, evidence § "Follow-up 2026-12-08 (10)"). Record: `docs/evidence-and-evolution.md` § "C09" and its follow-ups |
| C10 | **DONE** (assignment: `docs/course/C10.md`): protocol `docs/operations-trials.md`, executed 2026-11-29, record in `docs/evidence-and-evolution.md` § "C10". The run found that a database outage hung requests with no log line; fixed (connect timeout + logged 503) and re-run. Known remaining gap: `/health` does not check the database (accepted). The graceful-shutdown log, NOT VERIFIED on 2026-11-29, was run on 2026-12-05 with the app now logging its worker start/stop (`docs/logs/c10-restart-windows-2026-12-05.log`, evidence § "Follow-up 2026-12-05 (2) — one clock per comparison, the C10 restart re-run, CI history") |
| C11 | **DONE** (assignment: `docs/course/C11.md`): `docs/validation-plan.md`, a common base and protocols A–D (merged PR #101) |
| C12 | **DONE** (assignment: `docs/course/C12.md`): method A (tasks A1, A2 + questions B2, B3) as chosen before execution in `docs/validation-plan.md` § "C12", run 2026-12-07 with one participant outside the team who had never seen Courtly, on `d23d625` (code `v4.2.4`). A1 and A2 succeeded without help and the readback of stored state confirms both (`CONFIRMED`; `CANCELLED` + free slot); finding: cancelling is hard to find (I-7). Record: `docs/validation-plan.md` § "C12" table "Záznam", `docs/logs/c12-*-2026-12-07.*`, evidence § "Follow-up 2026-12-07 (5)"; two more participants the same evening (P4 new to the app, P5 not), all four tasks successful and matching the readback (§ "Follow-up 2026-12-07 (6)"); P6 on `v4.2.6` (behaviour identical to the submitted `v4.2.7`) 2026-12-08, both tasks successful and matching (§ "Follow-up 2026-12-08 (2)"); P7, a stranger to the team, on `v4.2.6` the same day, both tasks successful and matching (§ "Follow-up 2026-12-08 (9)", logs `docs/logs/c12-*-2026-12-08-p7.*`). Earlier: an exploratory session 2026-12-06 with three people outside the team, without readback (§ "Provedené sezení 2026-12-06"), and an AI pilot 2026-12-05 (not C12) |
| Final submission | **READY** (assignment: `docs/course/final-submission.md`, 45 points; CP1 and CP2 are graded from it, no further checkpoint or oral defence): `SUBMISSION.md` in the repo root (student IDs filled, C12 recorded; snapshot = tag `final-submission` on the commit containing this file; the LMS upload is done by a team member). Exercise group: C/04 (S. Štolfa, Monday 9:00). **Deadline: Wednesday 2026-12-09 00:00** (LMS assignment "Odevzdání projektu", S. Štolfa's section; read 2026-12-06), one ZIP per team. Open: only the LMS upload by a team member (tag `final-submission` and ZIP per `SUBMISSION.md` §1). Reader's guide to the documentation: `docs/wiki/` |
| C05 | **DONE** (assignment: `docs/course/C05.md`). Detailed design of the Reservation Lifecycle (C03 R2) in `docs/architecture-and-decisions.md` § "C05 Detailed Design"; tests DD-T1…DD-T9 in `backend/tests/test_lifecycle.py`; evidence (tests, design ↔ code comparison, remaining risk) in `docs/evidence-and-evolution.md` § "C05 DD Verification Evidence". Tag `c05-detailed-design`. No C05 item open |

## Completed gates

Evidence-backed only — each line names where the proof actually lives, not
just an assertion. Cross-referenced against `docs/course/C01.md` §10 and
`docs/course/C02.md`'s "Definice hotového" checklist; this table does not
restate those checklists, it tracks status against them.

**C01 (all 15 items, `docs/course/C01.md` §10):** complete. Evidence: PR
[#5](https://github.com/tylmarek1/C01/pull/5) merged 2026-09-14 (reviewed
by a non-author per the C01 review-cycle requirement),
`docs/evidence-and-evolution.md`'s "C01 Engineering Spike" section (all
four fields filled), `docs/intent-and-change.md` (Project Frame, all
fields filled including the Q future pressure). (Root `README.md` no
longer carries its own copy of this per-item checklist — the C01 course
checklist itself lives in `docs/course/C01.md` §10 and status against it
is tracked here, not duplicated in the product README.)

**C02 baseline v0.1 (`docs/course/C02.md`, "A. Baseline v0.1," items
1–11):** complete. Evidence: `docs/specification-v0.1.md` §1–10 (all four operations fully
specified, §6 requirement acceptance review, §7 consistency review, §5
use-case/state/activity diagrams); `backend/tests/test_spec_baseline.py`
(43 tests when C02 was closed, all VE-01…VE-04; 48 at `v4.2.3` after the C06 and C08 additions); `docs/evidence-and-evolution.md`'s "Evidence
C02" section (success + negative/boundary run of all four operations,
commit `76c99ba`).

**C02 change "approval process" (`docs/course/C02.md` items 12–16):**
complete. Evidence: `docs/change-c02-impact.md` (impact analysis, written
*before* the spec edit — item 10 — with affected/unaffected parts
explicit — item 11); `docs/specification.md` §4 OP-05/OP-06 (fully
specified — item 12), §5.1/§5.2 (updated diagrams — item 13);
`backend/tests/test_approval_api.py` (38 tests when C02 was closed, 48 at `v4.2.3`; VE-05…VE-08 — 37 from the
v0.2 change plus VE-06.2, added in this repository's own governance pass
to close a spec↔test gap);
`docs/evidence-and-evolution.md`'s "Evidence C02" section (live run,
`change-c02-impact.md` §3 architectural drivers AD-1…AD-6 — item 16).

**Team approval of the specification baselines** (`docs/course/C02.md`
"Definice hotového"; v0.3 as well): complete on 2026-10-12. Evidence: all
four members are ticked, with the date, in §11 of
`docs/specification-v0.1.md`, `docs/specification-v0.2.md` and
`docs/specification.md`. This was recorded on team member Vrána's
statement that the whole team approved. As a result, item 14 of
`docs/course/C02.md`'s DoD ("running app matches the *approved* baseline
v0.2") now holds formally, not just behaviourally.

**C03** (`docs/course/C03.md`): complete. Evidence:
`docs/evidence-and-evolution.md` § "C03 — Architecture Evidence", tag
`c03-architecture`.

**C05** (`docs/course/C05.md`, all 12 DoD items): complete. Evidence:
`docs/architecture-and-decisions.md` § "C05 Detailed Design",
`docs/evidence-and-evolution.md` § "C05 DD Verification Evidence"
(9 DD tests, 487 passed), PR #91, tag `c05-detailed-design`.

## Pending / open gates — needs human action, not more code

- **Final submission:** only the LMS upload remains (by a team member); the `final-submission` tag is on the commit containing this file and the ZIP is built from it (`SUBMISSION.md` §1).
- **A-07** challenged by the CR-01 peer review (2026-12-07), answered 2026-12-08: 2 h kept with a trigger; follow-ups I-10 (reminder before the cutoff) and I-11 (venue contact in the cutoff message) after submission.
- **Risks:** none NOT VERIFIED. R-09 closed by the C12 sessions of 2026-12-07; R-01 LOW (2) since 2026-12-08 (clean checkout by Josef Glogar with an output excerpt: commit, final pytest and build lines; macOS per his report; 562 passed); highest is R-05 MEDIUM (4); new R-10 LOW (2), accepted (`docs/evidence-and-evolution.md` § "Risk register at `v4.2.4`" + § "Follow-up 2026-12-08").
- R-07 (deadline guard for `PENDING_APPROVAL`) was treated on 2026-12-05: check
  constraint + migration 0007 + tests, residual LOW (1)
  (`docs/evidence-and-evolution.md` § "Follow-up 2026-12-05 — R-07 treated").
- The specification-baseline approval gate was closed on 2026-10-12 (see "Completed gates").

## Architectural drivers carried into C03

From `docs/change-c02-impact.md` §3 (full detail and code evidence there —
don't restate it here, it will drift). C03 refined them into DR-1…DR-4
(`docs/architecture-and-decisions.md` § "C03 — Architecture" B); ADR-005
addresses AD-5 for Web Push and narrows AD-3's lock scope.

AD-1 (long-lived persisted time-bounded process), AD-2 (blocking-state set
defined in four places — still open, see C05 "Remaining design risk"),
AD-3 (row-level serialisation is load-bearing), AD-4 (several doors to
`CONFIRMED`), AD-5 (notification delivery has no guarantees), AD-6
(approval authority was coarse — "any manager," not per-resource).

Status as of 2026-10-08: **AD-4 closed** — waitlist accept, the last path
around the Lifecycle, now goes through it (`docs/evidence-and-evolution.md`
§ "Follow-up 2026-10-08"; guarded by `test_only_the_lifecycle_changes_reservation_status`).
**AD-6 closed** — managers are scoped to their venues (ADR-008, spec v0.3
BR-10).

## Current assumptions and unknowns

Full register: `docs/specification.md` §8 (A-01…A-07, U-01…U-04). Not
restated here — this section exists only to flag that they exist and
where, so a session doesn't have to search for them.

## Latest verification

- **Latest:** release `v4.2.7` (2026-12-08; docstrings and tests only, behaviour identical to `v4.2.6`). `cd backend && uv run pytest -q` against real
  PostgreSQL 16 runs in CI on every PR, push to `main` and tag
  (`.github/workflows/ci.yml`; summaries kept in `docs/logs/ci-runs-summary.md`). The count and
  the run ids are in `docs/evidence-and-evolution.md` § "Release `v4.2.7`" and `docs/logs/ci-runs-summary.md`.
  `v4.2.7`: **563 passed** (tag run 48049505026, PR run 48048483109); `v4.2.6`: 562 passed (tag run 47942686737, PR run 47941637298; + VE-03.6b); `v4.2.5`: 561 passed (tag run 47925846362, PR run 47924737044; locally 561 passed on Linux); `v4.2.4`: 558 passed (tag run 47719899687, PR run 47718827563; locally 558 passed on Linux); `v4.2.3`: 526 passed (tag run 47529237420); `v4.2.2`: 523 passed (tag run 47526898147). The frontend `npm ci && npm run build && npm run lint`
  runs in the same CI. Lint shows only the known `only-export-components` warnings.
- Locally on Windows (Docker PostgreSQL on port 55432): `docs/logs/pytest-local-windows-2026-12-05.txt`.
- History of the counts, each true only for its tag and date:
  - 176 passed in the C02-baseline evidence; 177 the same day after one added regression test (VE-06.2) (2026-09-21);
  - 490 passed on `v4.1.1` (2026-11-02);
  - 498 passed on `v4.1.2` (first CI);
  - 515 passed on the C09 candidate;
  - 520 passed on `v4.2.1`;
  - 523 passed on `v4.2.2`.
  The suite grew with product features and with each course change. A count for `v4.1.0`
  (486 passed, 1 failed) is in C06 (F2).

## Latest evidence

`docs/evidence-and-evolution.md` is the durable, append-only evidence record; this section only
points to it. Newest sections:
- "Follow-up 2026-12-05 (2) — one clock per comparison, the C10 restart re-run, CI history" (with the
  audit-listener defect) and "Follow-up 2026-12-05 (2) — further corrections to earlier entries";
- "Follow-up 2026-12-05 (3)": CR-01a and corrections; "Follow-up 2026-12-05 (4)" and "(5)":
  documentation corrections, the AC-07 UI check;
- "Risk register at `v4.2.3`": R-01…R-09 + open issues I-1…I-6 (history); "Risk register at `v4.2.4`": the current one, I-1…I-7, with the changes in "Follow-up 2026-12-08" (R-01, R-05, R-10, I-8, I-9) and "(4)", "(6)" (I-10…I-12), "(7)" (I-2 closed), "(10)" (R-01 LOW, I-3);
- "Release `v4.2.2`" and "Release `v4.2.3`";
- "Follow-up 2026-12-06": LMS cross-check (course copies, deadline), a local re-run, the documentation wiki;
- "Follow-up 2026-12-06 (2)": G-01 closure recorded;
- "Follow-up 2026-12-07": every function documented, the code audit; "Release `v4.2.4`";
- "Follow-up 2026-12-07 (2)"…"(6)": C12 sessions, clean checkout, CR-01 peer review; "Release `v4.2.5`";
- "Release `v4.2.6`" and "Follow-up 2026-12-08": the independent review, the team walk-through on `v4.2.5`, register changes; "Follow-up 2026-12-08 (2)": C12 with P6 on `v4.2.6`; "(3)": C10 situation 3 re-run on `v4.2.6`; "(4)": A-07 answered, release READY; "(5)": retrospective code review of PR #102; "(6)": logged clean checkout of `f611852` (code = `v4.2.6`, 562 passed), I-12; "(7)": written approvals of spec v0.4, PR #102 review posted; "(8)": P6 guardian consent; "(9)": C12 with P7 (a stranger to the team) on `v4.2.6`; "(10)": Josef Glogar's logged clean checkout, R-01 LOW.

Earlier sections cover C01 … C10 in course order. The C08 Change Card, its amendments
CR-01a and CR-01b, the peer review (2026-12-07) and the team response (2026-12-08) are in
`docs/intent-and-change.md`.

## Latest relevant commit

Release **v4.2.7** (2026-12-08): backend 0.5.7, frontend 4.2.4 (docstrings and tests corrected after the final independent review; no behaviour change; § "Release `v4.2.7`"). Before it, release **v4.2.6** (2026-12-08): frontend 4.2.4, backend 0.5.6 (the misleading "no longer available" toast after confirming, VE-03.6b, spec errata; § "Release `v4.2.6`"). Before it, release **v4.2.5** (2026-12-07): backend 0.5.5, frontend 4.2.3 (defects from a multi-agent browser simulation: chat WebSocket exhausting the DB pool, CORS-less 500s, sign-out on an outage), schema `0007` (`docs/evidence-and-evolution.md` § "Release `v4.2.5`"). Before it, release **v4.2.4** (2026-12-07): backend 0.5.4, frontend 4.2.2 (defects from the code audit, every function documented), schema `0007`. Before that, release **v4.2.3** (2026-12-05): backend 0.5.3, frontend 4.2.1 (C08 CR-01a: reschedule bound by the cancellation cutoff). Before that, release **v4.2.2** (2026-12-05): backend 0.5.2 (one clock per comparison, the audit-listener fix, worker start/stop log). Before that, release **v4.2.1** (2026-12-05): backend 0.5.1 (R-07 guard, schema `0007`). Before that, release **v4.2.0** (2026-12-05): frontend 4.2.0, backend 0.5.0, tag `v4.2.0`
(the C09 release of C08 CR-01, plus the C10 database-outage fix; see
`CHANGELOG.md`). Before it, release **v4.1.2** (2026-11-02) was the C07–C08
reporting baseline. `v4.1.1` holds the C06 fixes. The C06 assessed baseline was `v4.1.0` (`4a23dc1`).
Course milestones:
- C02 engineering: PR [#9](https://github.com/tylmarek1/C01/pull/9) (`ede421d`).
- C03 architecture: PR [#71](https://github.com/tylmarek1/C01/pull/71)
  (`da3158d`), tag `c03-architecture`.
- C05 detailed design: PR [#91](https://github.com/tylmarek1/C01/pull/91)
  (`93af6a7`), tag `c05-detailed-design`.

---

## How to add the next course phase

Paste the assignment verbatim into a new `C0N.md` file under `docs/course/`, with the source
header used by `C03.md`/`C05.md`. Root `CLAUDE.md` §0's rule against
copying course text applies to every other file, not this one. Then add a
row to "Current phase" and, once its DoD items have evidence, an entry
under "Completed gates". The numbering skips C04: C03 took its place in
the course. Don't add content for a part the course hasn't handed out yet.

---

## How to update this file

A workflow updates the specific section its work affects — don't rewrite
the whole file for a small change. If a gate moves from pending to
complete, move its line and add the evidence pointer. If a new phase
starts, update "Current phase" and add a "Completed gates" entry for the
phase that just finished. Don't let this file accumulate historical
narrative — that belongs in `docs/evidence-and-evolution.md` or commit
history; this file only describes *now*.
