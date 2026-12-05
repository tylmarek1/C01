"""CR-01a: reschedule is bound by the same BR-03 rule as a
cancel (amendment to C08 CR-01, `docs/intent-and-change.md`).

Moving a booking gives up its current slot, so for that slot it is a cancel.
Found by the pre-submission review: a player could move a CONFIRMED booking
1 h before start to a later day and then cancel it with a full refund, which
is the late cancellation CR-01 exists to stop.

Times near "now" come from the real clock relative to the start (risk R-03);
the new slot is a whole hour 3 days ahead, inside the default opening hours.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from test_c08_cancel_baseline import payment_statuses
from test_cancel_cutoff_api import paid_confirmed_booking
from test_spec_baseline import at, bearer, make_court, make_user

from reservations import payment_gateway, rules
from reservations.main import app
from reservations.models import PaymentStatus, Reservation, UserRole
from reservations.payment_gateway import MockGateway


@pytest.fixture(autouse=True)
def _mock_gateway():
    payment_gateway.set_gateway(MockGateway())
    yield
    payment_gateway.set_gateway(MockGateway())


def reschedule(client: TestClient, token: str, reservation_id, start: datetime):
    return client.patch(
        f"/reservations/{reservation_id}/reschedule",
        json={
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(hours=1)).isoformat(),
        },
        headers=bearer(token),
    )


def start_of(session_factory: sessionmaker, reservation_id) -> datetime:
    with session_factory() as session:
        return session.get(Reservation, reservation_id).start_time


def test_cr01a_1_the_owner_cannot_move_a_confirmed_booking_inside_the_cutoff(
    session_factory: sessionmaker,
) -> None:
    """1 h before start: 409 that says why; the booking keeps its slot and
    its payment, so a later cancel can't turn it into a full refund."""
    client = TestClient(app)
    owner_id, owner_token = make_user(session_factory, "owner@example.com")
    court_id = make_court(session_factory)
    reservation_id, start, _ = paid_confirmed_booking(
        session_factory, client, owner_id, owner_token, court_id, timedelta(hours=1)
    )

    response = reschedule(client, owner_token, reservation_id, at(18))

    assert response.status_code == 409
    assert f"{rules.CANCEL_CUTOFF_HOURS} hours" in response.json()["detail"]
    assert "moved" in response.json()["detail"]
    assert start_of(session_factory, reservation_id) == start
    assert payment_statuses(session_factory, reservation_id) == [PaymentStatus.PAID]


def test_cr01a_2_outside_the_cutoff_or_as_the_venue_manager_a_move_works(
    session_factory: sessionmaker,
) -> None:
    """Before the cutoff the owner may move it; inside it, the venue's
    manager still may (the same compensation path as for a cancel)."""
    client = TestClient(app)
    owner_id, owner_token = make_user(session_factory, "owner@example.com")
    _, manager_token = make_user(
        session_factory, "manager@example.com", UserRole.VENUE_MANAGER
    )
    court_id = make_court(session_factory)
    early_id, _, _ = paid_confirmed_booking(
        session_factory,
        client,
        owner_id,
        owner_token,
        court_id,
        rules.CANCEL_CUTOFF + timedelta(minutes=30),
    )
    late_id, _, _ = paid_confirmed_booking(
        session_factory, client, owner_id, owner_token, court_id, timedelta(hours=1)
    )

    assert reschedule(client, owner_token, early_id, at(18)).status_code == 200
    assert reschedule(client, manager_token, late_id, at(20)).status_code == 200

    assert start_of(session_factory, early_id) == at(18)
    assert start_of(session_factory, late_id) == at(20)


def test_cr01a_3_a_started_booking_cannot_be_moved_by_anyone(
    session_factory: sessionmaker,
) -> None:
    client = TestClient(app)
    owner_id, owner_token = make_user(session_factory, "owner@example.com")
    _, manager_token = make_user(
        session_factory, "manager@example.com", UserRole.VENUE_MANAGER
    )
    court_id = make_court(session_factory)
    reservation_id, start, _ = paid_confirmed_booking(
        session_factory, client, owner_id, owner_token, court_id, timedelta(minutes=-10)
    )

    for token in (owner_token, manager_token):
        response = reschedule(client, token, reservation_id, at(18))
        assert response.status_code == 409
        assert "already started" in response.json()["detail"]
    assert start_of(session_factory, reservation_id) == start
    assert start < datetime.now(timezone.utc)
