import csv
import io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from support import default_venue_id, make_venue_manager

from reservations.main import app
from reservations.models import Court, Reservation, ReservationStatus, SportType, User

PRAGUE = ZoneInfo("Europe/Prague")


def at(hour: int, minute: int = 0) -> str:
    day = (datetime.now(PRAGUE) + timedelta(days=3)).date()
    return datetime(
        day.year, day.month, day.day, hour, minute, tzinfo=PRAGUE
    ).isoformat()


def register_and_login(client: TestClient, email: str) -> str:
    client.post(
        "/auth/register",
        json={"name": "Player", "email": email, "password": "supersecret"},
    )
    response = client.post(
        "/auth/login", json={"email": email, "password": "supersecret"}
    )
    return response.json()["access_token"]


def promote_to_manager(session_factory: sessionmaker, email: str) -> None:
    with session_factory() as session:
        user = session.query(User).filter_by(email=email).one()
        make_venue_manager(session, user)
        session.commit()


def seed_court(session_factory: sessionmaker, name: str = "Report Court") -> str:
    with session_factory() as session:
        court = Court(
            venue_id=default_venue_id(session),
            name=name,
            sport_type=SportType.TENNIS,
            indoor=False,
        )
        session.add(court)
        session.commit()
        return str(court.id)


def test_reservations_csv_export_requires_manager(
    session_factory: sessionmaker,
) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    player_token = register_and_login(client, "csv-player@example.com")
    client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers={"Authorization": f"Bearer {player_token}"},
    )

    denied = client.get(
        "/admin/reservations/export.csv",
        headers={"Authorization": f"Bearer {player_token}"},
    )
    assert denied.status_code == 403

    promote_to_manager(session_factory, "csv-player@example.com")
    manager_token = client.post(
        "/auth/login",
        json={"email": "csv-player@example.com", "password": "supersecret"},
    ).json()["access_token"]
    response = client.get(
        "/admin/reservations/export.csv",
        headers={"Authorization": f"Bearer {manager_token}"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    lines = response.text.strip().splitlines()
    assert lines[0].startswith(
        "id,court,sport,booked_by,email,start_time,end_time,status,created_at"
    )
    assert len(lines) >= 2


def test_reservations_csv_export_respects_status_filter(
    session_factory: sessionmaker,
) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory, "CSV Filter Court")
    player_token = register_and_login(client, "csv-filter-player@example.com")
    booked = client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers={"Authorization": f"Bearer {player_token}"},
    ).json()

    manager_email = "csv-filter-mgr@example.com"
    register_and_login(client, manager_email)
    promote_to_manager(session_factory, manager_email)
    manager_token = client.post(
        "/auth/login", json={"email": manager_email, "password": "supersecret"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {manager_token}"}

    # The booking above is PENDING — filtering to CONFIRMED must exclude it.
    confirmed_only = client.get(
        "/admin/reservations/export.csv",
        params={"status": "CONFIRMED"},
        headers=headers,
    )
    assert confirmed_only.status_code == 200
    assert booked["id"] not in confirmed_only.text

    pending_only = client.get(
        "/admin/reservations/export.csv", params={"status": "PENDING"}, headers=headers
    )
    assert booked["id"] in pending_only.text


def test_admin_stats_window_days_changes_the_recent_count(
    session_factory: sessionmaker,
) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory, "Window Court")
    player_token = register_and_login(client, "window-player@example.com")
    client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers={"Authorization": f"Bearer {player_token}"},
    )

    manager_email = "window-mgr@example.com"
    register_and_login(client, manager_email)
    promote_to_manager(session_factory, manager_email)
    manager_token = client.post(
        "/auth/login", json={"email": manager_email, "password": "supersecret"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {manager_token}"}

    default_window = client.get("/admin/stats", headers=headers).json()
    assert default_window["window_days"] == 30
    assert default_window["reservations_in_window"] >= 1

    narrow_window = client.get(
        "/admin/stats", params={"days": 90}, headers=headers
    ).json()
    assert narrow_window["window_days"] == 90
    assert (
        narrow_window["reservations_in_window"]
        >= default_window["reservations_in_window"]
    )

    out_of_range = client.get("/admin/stats", params={"days": 200}, headers=headers)
    assert out_of_range.status_code == 422


def test_court_utilization_heatmap_shape(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory, "Utilization Court")
    manager_email = "util-mgr@example.com"
    register_and_login(client, manager_email)
    promote_to_manager(session_factory, manager_email)
    manager_token = client.post(
        "/auth/login", json={"email": manager_email, "password": "supersecret"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {manager_token}"}

    client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers=headers,
    )

    response = client.get(
        f"/admin/courts/{court_id}/utilization", params={"days": 30}, headers=headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["court_id"] == court_id
    assert body["days_analyzed"] == 30
    # 7 days x 15 opening hours (07:00-22:00)
    assert len(body["cells"]) == 7 * 15
    assert all(cell["possible_count"] > 0 for cell in body["cells"])


def _past_local(days_ago: int, hour: int, minute: int = 0) -> datetime:
    day = (datetime.now(PRAGUE) - timedelta(days=days_ago)).date()
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=PRAGUE)


def test_court_utilization_counts_every_hour_a_booking_touches(
    session_factory: sessionmaker,
) -> None:
    """Regression: the span used to be floored to whole hours from the start,
    so a 90-minute booking, or a 60-minute one starting at :30, missed the
    hour it ends in. A NO_SHOW held the court too (same set as the admin
    stats' busiest hours); a CANCELLED one did not."""
    client = TestClient(app)
    court_id = seed_court(session_factory, "Partial Hours Court")
    manager_email = "util-partial-mgr@example.com"
    register_and_login(client, manager_email)
    promote_to_manager(session_factory, manager_email)
    manager_token = client.post(
        "/auth/login", json={"email": manager_email, "password": "supersecret"}
    ).json()["access_token"]

    half_past = _past_local(2, 10, 30)  # 10:30-11:30 -> hours 10 and 11
    ninety = _past_local(3, 14)  # 14:00-15:30 -> hours 14 and 15
    no_show = _past_local(4, 18)  # 18:00-19:00 -> hour 18
    cancelled = _past_local(5, 8)  # not counted
    with session_factory() as session:
        user = session.query(User).filter_by(email=manager_email).one()
        for start, minutes, status in (
            (half_past, 60, ReservationStatus.COMPLETED),
            (ninety, 90, ReservationStatus.COMPLETED),
            (no_show, 60, ReservationStatus.NO_SHOW),
            (cancelled, 60, ReservationStatus.CANCELLED),
        ):
            session.add(
                Reservation(
                    court_id=court_id,
                    user_id=user.id,
                    start_time=start,
                    end_time=start + timedelta(minutes=minutes),
                    status=status,
                )
            )
        session.commit()

    body = client.get(
        f"/admin/courts/{court_id}/utilization",
        params={"days": 30},
        headers={"Authorization": f"Bearer {manager_token}"},
    ).json()
    booked = {
        (c["day_of_week"], c["hour"]): c["booked_count"]
        for c in body["cells"]
        if c["booked_count"]
    }
    assert booked == {
        (half_past.weekday(), 10): 1,
        (half_past.weekday(), 11): 1,
        (ninety.weekday(), 14): 1,
        (ninety.weekday(), 15): 1,
        (no_show.weekday(), 18): 1,
    }


def test_reservations_csv_export_neutralises_formula_cells(
    session_factory: sessionmaker,
) -> None:
    """A user-controlled cell starting with = + - @ (or tab/CR) would run as a
    formula when the export is opened in a spreadsheet (OWASP CSV injection);
    it gets a leading apostrophe instead."""
    client = TestClient(app)
    court_id = seed_court(session_factory, '=HYPERLINK("http://evil")')
    client.post(
        "/auth/register",
        json={
            "name": "@SUM(1+1)",
            "email": "csv-inject@example.com",
            "password": "supersecret",
        },
    )
    token = client.post(
        "/auth/login",
        json={"email": "csv-inject@example.com", "password": "supersecret"},
    ).json()["access_token"]
    client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(18), "end_time": at(19)},
        headers={"Authorization": f"Bearer {token}"},
    )
    promote_to_manager(session_factory, "csv-inject@example.com")
    token = client.post(
        "/auth/login",
        json={"email": "csv-inject@example.com", "password": "supersecret"},
    ).json()["access_token"]

    response = client.get(
        "/admin/reservations/export.csv",
        headers={"Authorization": f"Bearer {token}"},
    )
    rows = list(csv.reader(io.StringIO(response.text)))
    row = next(r for r in rows[1:] if r[1].endswith('HYPERLINK("http://evil")'))
    assert row[1] == '\'=HYPERLINK("http://evil")'
    assert row[3] == "'@SUM(1+1)"
    # Values that merely contain those characters (ISO times with a "+01:00"
    # offset) are left alone.
    assert "+" in row[5] and not row[5].startswith("'")
