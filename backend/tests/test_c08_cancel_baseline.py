"""C08 TC-C08-01 / TC-C08-02: the *before* behaviour of Cancel (OP-04,
BR-03 in specification v0.3) that the C08 change request CR-01 (cancellation
cutoff, `docs/intent-and-change.md` § "C08 / CR-01") starts from. C09
implemented CR-01: TC-C08-01 is unchanged (a regression check), TC-C08-02
now carries the AC-02 oracle (see its docstring).

Each oracle comes from the accepted rule, not from what the code returns:
BR-03 v0.3 allows a cancel while `now < start`, by the owner or a venue
manager, from PENDING, PENDING_APPROVAL or CONFIRMED; the cancelled row is
kept as CANCELLED and stops blocking (BR-02); a paid reservation that leaves
for CANCELLED is owed a refund (ADR-010, `payments.REFUNDED_ON`).

The numbered comments are the steps of the test-case tables in
`docs/evidence-and-evolution.md` § "C08 — Controlled Change evidence".
Every state check reads the committed row in a fresh session, independently
of the API response. The `session_factory` fixture truncates the tables after
each test, so each run starts from the same empty database (step 5).
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import and_, func, select
from sqlalchemy.orm import sessionmaker
from test_spec_baseline import (
    add_reservation,
    at,
    bearer,
    cancel,
    check,
    confirm,
    create,
    make_court,
    make_user,
    status_of,
)

from reservations import payment_gateway
from reservations.models.reservation import ACTIVE_RESERVATION_STATUSES
from reservations.main import app
from reservations.models import (
    Payment,
    PaymentStatus,
    Reservation,
    ReservationStatus,
)
from reservations.payment_gateway import MockGateway


@pytest.fixture(autouse=True)
def _mock_gateway():
    payment_gateway.set_gateway(MockGateway())
    yield
    payment_gateway.set_gateway(MockGateway())


def blocking_overlaps(
    session_factory: sessionmaker, court_id: uuid.UUID, start: datetime, end: datetime
) -> int:
    """How many committed reservations in a blocking state overlap [start, end)
    on the court (BR-01 overlap, BR-02 blocking set)."""
    with session_factory() as session:
        return session.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(
                and_(
                    Reservation.court_id == court_id,
                    Reservation.status.in_(ACTIVE_RESERVATION_STATUSES),
                    Reservation.start_time < end,
                    start < Reservation.end_time,
                )
            )
        )


def payment_statuses(
    session_factory: sessionmaker, reservation_id: uuid.UUID
) -> list[PaymentStatus]:
    with session_factory() as session:
        return list(
            session.scalars(
                select(Payment.status).where(Payment.reservation_id == reservation_id)
            )
        )


def test_tc_c08_01_cancel_well_before_start_frees_the_slot_for_another_player(
    session_factory: sessionmaker,
) -> None:
    client = TestClient(app)
    # 1. Prepare: court R1, players A and B, B1 = A's CONFIRMED [18:00, 19:00) in 3 days.
    a_id, a_token = make_user(session_factory, "a@example.com")
    _, b_token = make_user(session_factory, "b@example.com")
    court_id = make_court(session_factory, name="R1")
    start, end = at(18), at(19)
    b1 = add_reservation(
        session_factory, court_id, a_id, start, end, ReservationStatus.CONFIRMED
    )

    # 2. Independent read: exactly one blocking reservation, the slot is unavailable.
    assert status_of(session_factory, b1) == ReservationStatus.CONFIRMED
    assert blocking_overlaps(session_factory, court_id, start, end) == 1
    assert check(client, court_id, start, end).json()["available"] is False

    # 3. A cancels B1 through the real API.
    response = cancel(client, a_token, b1)
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"

    # 4. Committed state: B1 kept as CANCELLED, nothing blocks the slot.
    assert status_of(session_factory, b1) == ReservationStatus.CANCELLED
    assert blocking_overlaps(session_factory, court_id, start, end) == 0

    # 5. B books and confirms the same slot; BR-02 still holds afterwards.
    b2 = create(client, b_token, court_id, start, end)
    assert b2.status_code == 201
    assert confirm(client, b_token, b2.json()["id"]).status_code == 200
    assert status_of(session_factory, uuid.UUID(b2.json()["id"])) == (
        ReservationStatus.CONFIRMED
    )
    assert blocking_overlaps(session_factory, court_id, start, end) == 1


def test_tc_c08_02_paid_cancel_one_hour_before_start_is_refused(
    session_factory: sessionmaker,
) -> None:
    """C09 re-run with the AC-02 oracle (spec v0.4, BR-03 item 4). On the
    before baseline (`v4.1.2`) the same steps ended CANCELLED with a full
    refund, which was the limitation CR-01 removes: that result is recorded
    in `docs/evidence-and-evolution.md` § "C08 — Controlled Change evidence"."""
    client = TestClient(app)
    # 1. Prepare: A's CONFIRMED B1 starting in 1 h, priced 400 and paid online.
    #    Inserted directly: Create would apply the slot-shape and opening-hour
    #    rules to "now + 1 h", which depend on when the suite runs.
    a_id, a_token = make_user(session_factory, "a@example.com")
    court_id = make_court(session_factory, name="R1")
    start = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(hours=1)
    end = start + timedelta(hours=1)
    b1 = add_reservation(
        session_factory, court_id, a_id, start, end, ReservationStatus.CONFIRMED
    )
    with session_factory() as session:
        session.get(Reservation, b1).price_total = 400
        session.commit()
    paid = client.post(
        f"/reservations/{b1}/payments", json={"decline": False}, headers=bearer(a_token)
    )
    assert paid.status_code in (200, 201)

    # 2. Independent read: B1 CONFIRMED, one PAID payment.
    assert status_of(session_factory, b1) == ReservationStatus.CONFIRMED
    assert payment_statuses(session_factory, b1) == [PaymentStatus.PAID]

    # 3. A cancels 1 h before start: inside the 2 h cutoff (BR-03 item 4).
    response = cancel(client, a_token, b1)
    assert response.status_code == 409

    # 4. Committed state unchanged: CONFIRMED, the slot still blocked, still PAID.
    assert status_of(session_factory, b1) == ReservationStatus.CONFIRMED
    assert blocking_overlaps(session_factory, court_id, start, end) == 1
    assert payment_statuses(session_factory, b1) == [PaymentStatus.PAID]
