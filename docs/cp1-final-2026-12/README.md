# CP1 (C07–C08) refreshed for the final submission, baseline `v4.2.3`

CP1 is graded from the final submission, with no further defence
(`docs/course/final-submission.md` §3). So parts A and C are rebuilt here from the
repository on release `v4.2.3`, the current release on 2026-12-05 (the submission itself is
`v4.2.7`, behaviour identical to `v4.2.6`; see § "Stav po 2026-12-07" below). The originals presented at the CP1 defence
(report date 2026-11-01, the defence date is not recorded; baseline `v4.1.0`) stay unchanged in `docs/cp1-presented-2026-11-01/`, because
§4 of the assignment asks for the original C07 status report. What those originals got
wrong is analysed in `docs/evidence-and-evolution.md` § "Follow-up 2026-11-29 — what the
CP1 defence actually showed".

| Part | File | Note |
|---|---|---|
| A Technical Design Review | `A-technical-design-review.md` | The five steps of `docs/course/C07-C08.md` § A as one written line (Confirm Reservation + BR-02), each with its evidence locator; the step 4 run on `v4.2.3` is in `docs/logs/cp1-confirm-thread-v4.2.3.txt` |
| B Risk Assessment | `docs/evidence-and-evolution.md` § "Risk register at `v4.2.3` (2026-12-05)" | R-01…R-09 + open issues, the register A and C were written against. Not copied here, so that only one register exists per date; the register current at submission is § "Risk register at `v4.2.4`" with § "Follow-up 2026-12-08" |
| C Six-slide Status Report | `C-status-report.pptx` | The team's filled course template (`SWI_C08_Project_Status_NEW_CLEAN.pptx`) with the same layout; every text updated to `v4.2.3`, report date 2026-12-05 |

The owners of actions P1–P4 on slide 05 are the team's proposal on 2026-12-05. On 2026-12-05
the submission deadline was not in the repository, so the action dates were relative ("before
the submission") and slide 03 reported a planning gap. On 2026-12-06 the deadline was read from
the LMS assignment "Odevzdání projektu" (group of S. Štolfa: due Wednesday 2026-12-09 00:00), and
the report was re-dated 6.12.2026 with concrete dates (actions due 8.12.2026). The same
revision removed leftover template markers ("EDITABLE TEMPLATE", bracketed placeholders); no
status, owner or evidence changed (`docs/evidence-and-evolution.md` § "Follow-up 2026-12-06").

**Revision 2026-12-08 (after an independent review of the submission):** four texts changed, each
already true on 6.12.2026. Slide 05: the due date of P4 is a date (8.12.2026). Slides 01 and 06:
the requested decision is a decision for the team as management (accept the submission as
CONDITIONAL for the scope of `SUBMISSION.md` §2 and fix the date of the C12 session), not the team
confirming its own owners. Slide 02: Create and Check availability are Designed **PARTLY** (only an
activity diagram and ADR-001; the dedicated sequence and DD exist for Confirm only), as in
`SUBMISSION.md` §2. Nothing else on the slides changed; they still report the state at `v4.2.3` on
6.12.2026, consistently with part A and with part B as the register at `v4.2.3`. The date in the
table above is the first version (2026-12-05); the slides say 6.12.2026 since the re-dating described above.

## Stav po 2026-12-07 (what changed after the report date)

A and C stay at baseline `v4.2.3`, so they still show the actions P1–P3 as open. They were carried
out afterwards; the current state is in `SUBMISSION.md` §5 and the register at `v4.2.4` with its
changes in § "Follow-up 2026-12-08" of `docs/evidence-and-evolution.md`.

| Report (6.12.2026) | Now | Evidence |
|---|---|---|
| P1 C12 NOT RUN, R-09 HIGH (6) | **Done**: method A with five participants outside the team and readback (2026-12-07 on `v4.2.4`, 2026-12-08 two on `v4.2.6`, one of them a stranger to the team); R-09 closed | `docs/validation-plan.md` § "C12"; evidence § "Follow-up 2026-12-07 (5)", "(6)", "Follow-up 2026-12-08 (2)", "(9)" |
| P2 clean checkout by another member NOT RUN, R-01 NOT VERIFIED | **Done** 2026-12-07 (Josef Glogar, macOS, 558 passed, reported), repeated 2026-12-08 on `v4.2.6` with an output excerpt (commit, final pytest and build lines; 562 passed); R-01 LOW (2) | § "Follow-up 2026-12-07 (3)", "Follow-up 2026-12-08 (10)" |
| P3 peer review CR-01 PENDING (I-1) | **Done** 2026-12-07, after implementation; A-07 challenged, answered 2026-12-08 (kept at 2 h) | `docs/intent-and-change.md` § "Peer review (2026-12-07)" |
| P4 tag `final-submission` + ZIP | done with the submission | `SUBMISSION.md` §1 |
| Release decision CONDITIONAL (open conditions P1–P3) | **READY** on 2026-12-08, after P1–P3 and the answer to A-07 | evidence § "Follow-up 2026-12-08 (4)" |
| Release `v4.2.3` | `v4.2.7` (code-audit fixes, concurrent-session fixes, one booking-page fix up to `v4.2.6`; `v4.2.7` docstrings and tests only, behaviour identical to `v4.2.6`) | evidence § "Release `v4.2.4`" … "Release `v4.2.7`" |
