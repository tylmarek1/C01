"""VE-04.9 … VE-04.12: the cancellation cutoff, BR-03 item 4 (specification
v0.4, C08 change request CR-01 in `docs/intent-and-change.md`).

A player may cancel their own CONFIRMED reservation only strictly before
`start - rules.CANCEL_CUTOFF`; a venue manager of the court's venue may
still cancel until start, and withdrawing a PENDING hold or a
PENDING_APPROVAL request is not affected. Oracles come from the spec and
the C08 acceptance conditions (AC-01 … AC-05), not from the code.

Times near "now" are built from the real clock relative to the start, with
minutes of margin, never from fixed dates (risk R-03). Every state check
reads the committed row in a fresh session.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from support import make_venue, make_venue_manager
from test_c08_cancel_baseline import blocking_overlaps, payment_statuses
from test_spec_baseline import (
    add_reservation,
    bearer,
    cancel,
    hold_in_future,
    make_court,
    make_user,
    status_of,
)

from reservations import payment_gateway, rules
from reservations.lifecycle import Rejection, TransitionRejected, check_cancellable
from reservations.main import app
from reservations.models import (
    PaymentStatus,
    Reservation,
    ReservationEvent,
    ReservationStatus,
    User,
    UserRole,
)
from reservations.payment_gateway import MockGateway


@pytest.fixture(autouse=True)
def _mock_gateway():
    payment_gateway.set_gateway(MockGateway())
    yield
    payment_gateway.set_gateway(MockGateway())


def paid_confirmed_booking(
    session_factory: sessionmaker,
    client: TestClient,
    owner_id: uuid.UUID,
    owner_token: str,
    court_id: uuid.UUID,
    starts_in: timedelta,
) -> tuple[uuid.UUID, datetime, datetime]:
    """A CONFIRMED reservation of `owner`, priced 400 and paid online.
    Inserted directly: Create would apply slot-shape and opening-hour rules
    to a time that depends on when the suite runs."""
    start = datetime.now(timezone.utc).replace(microsecond=0) + starts_in
    end = start + timedelta(hours=1)
    reservation_id = add_reservation(
        session_factory, court_id, owner_id, start, end, ReservationStatus.CONFIRMED
    )
    with session_factory() as session:
        session.get(Reservation, reservation_id).price_total = 400
        session.commit()
    paid = client.post(
        f"/reservations/{reservation_id}/payments",
        json={"decline": False},
        headers=bearer(owner_token),
    )
    assert paid.status_code == 201
    assert payment_statuses(session_factory, reservation_id) == [PaymentStatus.PAID]
    return reservation_id, start, end


def cancel_events(session_factory: sessionmaker, reservation_id: uuid.UUID) -> int:
    with session_factory() as session:
        return len(
            session.scalars(
                select(ReservationEvent).where(
                    ReservationEvent.reservation_id == reservation_id
                )
            ).all()
        )


# ----------------------------------------------------------------- VE-04.9


def test_ve_04_9_the_player_cutoff_boundary_is_strict() -> None:
    """AC-01 / AC-03: one tick before `start - cutoff` is allowed; the
    cutoff instant itself is refused, like BR-03's own `now < start`."""
    start = datetime(2030, 1, 1, 18, 0, tzinfo=timezone.utc)
    reservation = Reservation(
        start_time=start,
        end_time=start + timedelta(hours=1),
        status=ReservationStatus.CONFIRMED,
    )
    cutoff = start - rules.CANCEL_CUTOFF

    check_cancellable(reservation, now=cutoff - timedelta(seconds=1))  # allowed
    with pytest.raises(TransitionRejected) as refused:
        check_cancellable(reservation, now=cutoff)
    assert refused.value.reason == Rejection.CANCEL_CUTOFF_PASSED
    assert refused.value.status_code == 409


def test_ve_04_9_a_paid_booking_cancelled_before_the_cutoff_is_refunded(
    session_factory: sessionmaker,
) -> None:
    """AC-01 through the API: outside the cutoff nothing changed."""
    client = TestClient(app)
    owner_id, owner_token = make_user(session_factory, "owner@example.com")
    court_id = make_court(session_factory)
    reservation_id, start, end = paid_confirmed_booking(
        session_factory,
        client,
        owner_id,
        owner_token,
        court_id,
        rules.CANCEL_CUTOFF + timedelta(minutes=10),
    )

    assert cancel(client, owner_token, reservation_id).status_code == 200

    assert status_of(session_factory, reservation_id) == ReservationStatus.CANCELLED
    assert blocking_overlaps(session_factory, court_id, start, end) == 0
    assert payment_statuses(session_factory, reservation_id) == [
        PaymentStatus.REFUND_PENDING
    ]


# ----------------------------------------------------------------- VE-04.10


def test_ve_04_10_the_owner_cannot_cancel_inside_the_cutoff(
    session_factory: sessionmaker,
) -> None:
    """AC-02: 1 h before start the player's cancel is a 409 that says why,
    and nothing changes: still CONFIRMED, still PAID, the slot still blocked,
    no audit event."""
    client = TestClient(app)
    owner_id, owner_token = make_user(session_factory, "owner@example.com")
    court_id = make_court(session_factory)
    reservation_id, start, end = paid_confirmed_booking(
        session_factory, client, owner_id, owner_token, court_id, timedelta(hours=1)
    )
    events_before = cancel_events(session_factory, reservation_id)

    response = cancel(client, owner_token, reservation_id)

    assert response.status_code == 409
    assert f"{rules.CANCEL_CUTOFF_HOURS} hours" in response.json()["detail"]
    assert status_of(session_factory, reservation_id) == ReservationStatus.CONFIRMED
    assert payment_statuses(session_factory, reservation_id) == [PaymentStatus.PAID]
    assert blocking_overlaps(session_factory, court_id, start, end) == 1
    assert cancel_events(session_factory, reservation_id) == events_before


# ----------------------------------------------------------------- VE-04.11


def test_ve_04_11_a_venue_manager_can_still_cancel_inside_the_cutoff(
    session_factory: sessionmaker,
) -> None:
    """AC-04: the venue's manager is the compensation path (illness,
    weather); the refund follows as before."""
    client = TestClient(app)
    owner_id, owner_token = make_user(session_factory, "owner@example.com")
    _, manager_token = make_user(
        session_factory, "manager@example.com", UserRole.VENUE_MANAGER
    )
    court_id = make_court(session_factory)
    reservation_id, start, end = paid_confirmed_booking(
        session_factory, client, owner_id, owner_token, court_id, timedelta(hours=1)
    )

    assert cancel(client, manager_token, reservation_id).status_code == 200

    assert status_of(session_factory, reservation_id) == ReservationStatus.CANCELLED
    assert blocking_overlaps(session_factory, court_id, start, end) == 0
    assert payment_statuses(session_factory, reservation_id) == [
        PaymentStatus.REFUND_PENDING
    ]


def test_ve_04_11_a_manager_of_another_venue_is_bound_like_a_player(
    session_factory: sessionmaker,
) -> None:
    """The exemption is per venue (BR-03 item 4): a VENUE_MANAGER cancelling
    their own CONFIRMED booking at a venue they don't manage is refused
    inside the cutoff, and nothing changes."""
    client = TestClient(app)
    owner_id, owner_token = make_user(session_factory, "outsider@example.com")
    with session_factory() as session:
        make_venue_manager(
            session, session.get(User, owner_id), make_venue(session, "Elsewhere")
        )
        session.commit()
    court_id = make_court(session_factory)
    reservation_id, start, end = paid_confirmed_booking(
        session_factory, client, owner_id, owner_token, court_id, timedelta(hours=1)
    )

    assert cancel(client, owner_token, reservation_id).status_code == 409

    assert status_of(session_factory, reservation_id) == ReservationStatus.CONFIRMED
    assert blocking_overlaps(session_factory, court_id, start, end) == 1
    assert payment_statuses(session_factory, reservation_id) == [PaymentStatus.PAID]


# ----------------------------------------------------------------- VE-04.12


@pytest.mark.parametrize(
    "state", [ReservationStatus.PENDING, ReservationStatus.PENDING_APPROVAL]
)
def test_ve_04_12_withdrawing_a_hold_or_request_ignores_the_cutoff(
    session_factory: sessionmaker, state: ReservationStatus
) -> None:
    """AC-05: a hold or a request is not a commitment yet, so the owner may
    withdraw it until start, also inside the cutoff."""
    client = TestClient(app)
    owner_id, owner_token = make_user(session_factory, "owner@example.com")
    court_id = make_court(
        session_factory, requires_approval=state == ReservationStatus.PENDING_APPROVAL
    )
    start = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(hours=1)
    reservation_id = add_reservation(
        session_factory,
        court_id,
        owner_id,
        start,
        start + timedelta(hours=1),
        state,
        hold_expires_at=hold_in_future() if state == ReservationStatus.PENDING else None,
        approval_expires_at=start
        if state == ReservationStatus.PENDING_APPROVAL
        else None,
    )

    assert cancel(client, owner_token, reservation_id).status_code == 200
    assert status_of(session_factory, reservation_id) == ReservationStatus.CANCELLED
