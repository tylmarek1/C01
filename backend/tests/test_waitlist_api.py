import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from support import default_venue_id

from reservations import rules
from reservations.main import app
from reservations.models import (
    Court,
    FacilityBlock,
    Reservation,
    ReservationEvent,
    ReservationEventType,
    ReservationStatus,
    SportType,
    User,
    UserRole,
    WaitlistEntry,
    WaitlistStatus,
)

PRAGUE = ZoneInfo("Europe/Prague")


def at(hour: int, minute: int = 0) -> str:
    day = (datetime.now(PRAGUE) + timedelta(days=3)).date()
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=PRAGUE).isoformat()


def register_and_login(client: TestClient, email: str) -> str:
    client.post("/auth/register", json={"name": "Player", "email": email, "password": "supersecret"})
    response = client.post("/auth/login", json={"email": email, "password": "supersecret"})
    return response.json()["access_token"]


def seed_court(session_factory: sessionmaker, name: str = "Tennis 1") -> str:
    with session_factory() as session:
        court = Court(venue_id=default_venue_id(session), name=name, sport_type=SportType.TENNIS, indoor=False)
        session.add(court)
        session.commit()
        return str(court.id)


def test_cannot_join_waitlist_for_a_free_slot(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "ana@example.com")

    response = client.post(
        "/waitlist",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400


def test_join_and_get_offered_when_slot_frees_up(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    holder_token = register_and_login(client, "bob@example.com")
    waiter_token = register_and_login(client, "cleo@example.com")

    holder_headers = {"Authorization": f"Bearer {holder_token}"}
    created = client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers=holder_headers,
    ).json()

    join = client.post(
        "/waitlist",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers={"Authorization": f"Bearer {waiter_token}"},
    )
    assert join.status_code == 201
    entry_id = join.json()["id"]
    assert join.json()["status"] == "WAITING"

    client.post(f"/reservations/{created['id']}/cancel", headers=holder_headers)

    mine = client.get("/waitlist/mine", headers={"Authorization": f"Bearer {waiter_token}"})
    entry = next(e for e in mine.json() if e["id"] == entry_id)
    assert entry["status"] == "OFFERED"

    accept = client.post(f"/waitlist/{entry_id}/accept", headers={"Authorization": f"Bearer {waiter_token}"})
    assert accept.status_code == 200
    assert accept.json()["status"] == "CONFIRMED"


def test_cannot_join_same_waitlist_twice(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    holder_token = register_and_login(client, "dave@example.com")
    waiter_token = register_and_login(client, "ella@example.com")

    client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers={"Authorization": f"Bearer {holder_token}"},
    )
    headers = {"Authorization": f"Bearer {waiter_token}"}
    payload = {"court_id": court_id, "start_time": at(18), "end_time": at(19)}
    first = client.post("/waitlist", json=payload, headers=headers)
    assert first.status_code == 201

    second = client.post("/waitlist", json=payload, headers=headers)
    assert second.status_code == 409


def test_cancel_waitlist_entry(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    holder_token = register_and_login(client, "finn@example.com")
    waiter_token = register_and_login(client, "gwen@example.com")

    client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers={"Authorization": f"Bearer {holder_token}"},
    )
    headers = {"Authorization": f"Bearer {waiter_token}"}
    entry = client.post(
        "/waitlist",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers=headers,
    ).json()

    response = client.post(f"/waitlist/{entry['id']}/cancel", headers=headers)

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def _offer(session_factory: sessionmaker, court_id: str, email: str) -> str:
    """An OFFERED entry for 18:00-19:00, as offer_next() would leave it."""
    with session_factory() as session:
        user = session.scalar(select(User).where(User.email == email))
        entry = WaitlistEntry(
            court_id=uuid.UUID(court_id),
            user_id=user.id,
            start_time=datetime.fromisoformat(at(18)),
            end_time=datetime.fromisoformat(at(19)),
            status=WaitlistStatus.OFFERED,
            offer_expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        session.add(entry)
        session.commit()
        return str(entry.id)


def test_accepted_offer_is_confirmed_through_the_lifecycle(session_factory: sessionmaker) -> None:
    """Hold first, then the Lifecycle's PENDING -> CONFIRMED — the same audit
    trail a normal Book + Confirm leaves, and no hold deadline left behind."""
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "hana@example.com")
    entry_id = _offer(session_factory, court_id, "hana@example.com")

    response = client.post(f"/waitlist/{entry_id}/accept", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "CONFIRMED"
    assert body["hold_expires_at"] is None
    with session_factory() as session:
        events = session.scalars(
            select(ReservationEvent.event_type)
            .where(ReservationEvent.reservation_id == uuid.UUID(body["id"]))
            .order_by(ReservationEvent.created_at)
        ).all()
    assert events == [ReservationEventType.CREATED, ReservationEventType.CONFIRMED]


def test_offer_on_a_court_deactivated_meanwhile_cannot_be_accepted(session_factory: sessionmaker) -> None:
    """The Lifecycle's court-active guard (BR-06) now covers this path too."""
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "ivan@example.com")
    entry_id = _offer(session_factory, court_id, "ivan@example.com")
    with session_factory() as session:
        session.get(Court, uuid.UUID(court_id)).active = False
        session.commit()

    response = client.post(f"/waitlist/{entry_id}/accept", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 409
    with session_factory() as session:
        assert session.get(WaitlistEntry, uuid.UUID(entry_id)).status == WaitlistStatus.OFFERED


def _add_reservations(
    session_factory: sessionmaker, email: str, count: int, status: ReservationStatus, days_ago: int = -1
) -> None:
    """`count` one-hour reservations on a separate court; days_ago < 0 is the future."""
    with session_factory() as session:
        user = session.scalar(select(User).where(User.email == email))
        court = Court(venue_id=default_venue_id(session), name="Other court", sport_type=SportType.TENNIS, indoor=False)
        session.add(court)
        session.flush()
        base = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(days=days_ago)
        for i in range(count):
            start = base + timedelta(hours=i)
            session.add(
                Reservation(
                    court_id=court.id, user_id=user.id, start_time=start, end_time=start + timedelta(hours=1), status=status
                )
            )
        session.commit()


def test_offer_cannot_be_accepted_over_the_active_reservation_limit(session_factory: sessionmaker) -> None:
    """Accepting is booking — the per-player active limit applies, and the
    refused offer stays open so the player can free a slot and retry."""
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "jana@example.com")
    entry_id = _offer(session_factory, court_id, "jana@example.com")
    _add_reservations(session_factory, "jana@example.com", rules.max_active_reservations(UserRole.PLAYER), ReservationStatus.CONFIRMED)

    response = client.post(f"/waitlist/{entry_id}/accept", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 409
    assert "active reservations" in response.json()["detail"]
    with session_factory() as session:
        assert session.get(WaitlistEntry, uuid.UUID(entry_id)).status == WaitlistStatus.OFFERED


def test_offer_cannot_be_accepted_during_a_no_show_penalty(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "karel@example.com")
    entry_id = _offer(session_factory, court_id, "karel@example.com")
    _add_reservations(session_factory, "karel@example.com", rules.NO_SHOW_LIMIT, ReservationStatus.NO_SHOW, days_ago=2)

    response = client.post(f"/waitlist/{entry_id}/accept", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 409
    assert "missed" in response.json()["detail"]


def test_offer_cannot_be_accepted_once_a_facility_block_covers_the_slot(session_factory: sessionmaker) -> None:
    """Accepting is booking — BR-08 applies: a block added on the slot after
    the offer went out refuses the accept (409) and books nothing."""
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "lena@example.com")
    entry_id = _offer(session_factory, court_id, "lena@example.com")
    with session_factory() as session:
        creator = session.scalar(select(User).where(User.email == "lena@example.com"))
        session.add(
            FacilityBlock(
                court_id=uuid.UUID(court_id),
                created_by_id=creator.id,
                start_time=datetime.fromisoformat(at(17)),
                end_time=datetime.fromisoformat(at(20)),
                reason="Resurfacing",
            )
        )
        session.commit()

    response = client.post(f"/waitlist/{entry_id}/accept", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 409
    assert "Resurfacing" in response.json()["detail"]
    with session_factory() as session:
        assert session.scalar(select(Reservation).where(Reservation.court_id == uuid.UUID(court_id))) is None


def test_offer_for_a_slot_that_already_started_cannot_be_accepted(session_factory: sessionmaker) -> None:
    """Accepting is booking — BR-05's lead time applies: a slot that has
    already started (or starts inside the lead time) can't be booked from the
    waitlist any more than directly."""
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "milan@example.com")
    with session_factory() as session:
        user = session.scalar(select(User).where(User.email == "milan@example.com"))
        start = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=10)
        entry = WaitlistEntry(
            court_id=uuid.UUID(court_id),
            user_id=user.id,
            start_time=start,
            end_time=start + timedelta(hours=1),
            status=WaitlistStatus.OFFERED,
            offer_expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        session.add(entry)
        session.commit()
        entry_id = str(entry.id)

    response = client.post(f"/waitlist/{entry_id}/accept", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 409
    assert "minutes from now" in response.json()["detail"]
    with session_factory() as session:
        assert session.scalar(select(Reservation).where(Reservation.court_id == uuid.UUID(court_id))) is None


def test_join_waitlist_rejects_end_before_start(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "nora@example.com")

    response = client.post(
        "/waitlist",
        json={"court_id": court_id, "start_time": at(19), "end_time": at(18)},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


def test_join_waitlist_rejects_a_naive_end_time(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    token = register_and_login(client, "oto@example.com")

    response = client.post(
        "/waitlist",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)[:19]},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
