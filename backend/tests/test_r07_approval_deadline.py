"""Risk R-07 (docs/evidence-and-evolution.md § "Risk Assessment"): a request
awaiting approval must always carry its BR-12 decision deadline, otherwise
the worker never expires it and it blocks the court.

The treatment is a database guard, check constraint
`reservation_pending_approval_has_deadline` (migration 0007). Setting the
deadline stays with the Approval Workflow (`approval_service.submit_for_approval`,
C05 DD table D, row "approval deadline value"); the constraint makes a call
site that forgets it fail loudly instead of leaving a request that never expires.

Oracle: BR-12 in docs/specification.md (a request has a deadline,
min(submission + 24 h, start)) and R-07's expected residual ("a violating
write fails").
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from test_spec_baseline import (
    add_reservation,
    at,
    hold_in_future,
    make_court,
    make_user,
)

from reservations import approval_service
from reservations.lifecycle import transition
from reservations.models import Reservation, ReservationStatus

S = ReservationStatus
CONSTRAINT = "reservation_pending_approval_has_deadline"


def test_r07_the_database_refuses_a_request_without_a_deadline(
    session_factory: sessionmaker,
) -> None:
    court_id = make_court(session_factory, requires_approval=True)
    user_id, _ = make_user(session_factory, "r07-db@example.com")

    with pytest.raises(IntegrityError) as error:
        add_reservation(
            session_factory, court_id, user_id, at(18), at(19), S.PENDING_APPROVAL
        )
    assert CONSTRAINT in str(error.value)


def test_r07_a_call_site_that_skips_the_deadline_fails_and_writes_nothing(
    session_factory: sessionmaker,
) -> None:
    """The path R-07 feared: a new call site moves a hold to PENDING_APPROVAL
    with transition() directly, without submit_for_approval(). The commit
    fails and the hold stays as it was."""
    court_id = make_court(session_factory, requires_approval=True)
    user_id, _ = make_user(session_factory, "r07-direct@example.com")
    hold = add_reservation(
        session_factory,
        court_id,
        user_id,
        at(10),
        at(11),
        S.PENDING,
        hold_expires_at=hold_in_future(),
    )

    with session_factory() as session:
        transition(
            session,
            session.get(Reservation, hold),
            S.PENDING_APPROVAL,
            actor_id=user_id,
        )
        with pytest.raises(IntegrityError) as error:
            session.commit()
        assert CONSTRAINT in str(error.value)

    with session_factory() as session:
        row = session.get(Reservation, hold)
        assert row.status == S.PENDING
        assert row.approval_expires_at is None


def test_r07_the_real_submission_path_still_commits_with_its_deadline(
    session_factory: sessionmaker,
) -> None:
    court_id = make_court(session_factory, requires_approval=True)
    user_id, _ = make_user(session_factory, "r07-submit@example.com")
    hold = add_reservation(
        session_factory,
        court_id,
        user_id,
        at(14),
        at(15),
        S.PENDING,
        hold_expires_at=hold_in_future(),
    )

    before = datetime.now(timezone.utc)
    with session_factory() as session:
        approval_service.submit_for_approval(
            session, session.get(Reservation, hold), actor_id=user_id
        )
        session.commit()
    after = datetime.now(timezone.utc)

    with session_factory() as session:
        row = session.get(Reservation, hold)
        assert row.status == S.PENDING_APPROVAL
        # starts in DAYS_AHEAD days, so the 24 h window is the earlier bound
        assert (
            before + timedelta(hours=24)
            <= row.approval_expires_at
            <= after + timedelta(hours=24)
        )


def test_r07_leaving_pending_approval_clears_the_deadline(
    session_factory: sessionmaker,
) -> None:
    """The constraint does not get in the way of the exits: a cancelled
    request drops its deadline as before."""
    court_id = make_court(session_factory, requires_approval=True)
    user_id, _ = make_user(session_factory, "r07-clear@example.com")
    request = add_reservation(
        session_factory,
        court_id,
        user_id,
        at(12),
        at(13),
        S.PENDING_APPROVAL,
        approval_expires_at=datetime.now(timezone.utc) + timedelta(hours=20),
    )

    with session_factory() as session:
        transition(
            session, session.get(Reservation, request), S.CANCELLED, actor_id=user_id
        )
        session.commit()

    with session_factory() as session:
        row = session.get(Reservation, request)
        assert row.status == S.CANCELLED
        assert row.approval_expires_at is None
