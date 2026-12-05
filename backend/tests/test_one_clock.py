"""One clock per comparison (found 2026-12-05 on a Windows PC whose Docker VM
clock ran ahead of the host's).

When a value written by PostgreSQL's `now()` is compared with one from the
application's `datetime.now()`, any drift between the two clocks decides the
result. Each test below moves the application's clock one hour back, as a
large stand-in for that drift, and checks that the comparison still holds."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from reservations.main import app
from reservations.models import PushDelivery, User

SKEW = timedelta(hours=1)


class _AppClockBehind(datetime):
    @classmethod
    def now(cls, tz=None):  # type: ignore[override]
        return datetime.now(tz) - SKEW


def _login(client: TestClient, email: str) -> tuple[dict[str, str], str]:
    client.post(
        "/auth/register",
        json={"name": email.split("@")[0], "email": email, "password": "supersecret"},
    )
    body = client.post(
        "/auth/login", json={"email": email, "password": "supersecret"}
    ).json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]["id"]


def test_reading_a_conversation_marks_it_read_whatever_the_app_clock_says(
    session_factory: sessionmaker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`last_read_at` is compared with `Message.created_at` (database clock),
    so it has to come from the database clock too."""
    client = TestClient(app)
    headers_a, _ = _login(client, "clock-a@example.com")
    headers_b, user_b = _login(client, "clock-b@example.com")
    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]
    client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "see you at six"},
        headers=headers_a,
    )
    assert client.get("/conversations", headers=headers_b).json()[0]["unread_count"] == 1

    monkeypatch.setattr("reservations.api.chat.datetime", _AppClockBehind)
    client.get(f"/conversations/{conversation_id}/messages", headers=headers_b)

    assert client.get("/conversations", headers=headers_b).json()[0]["unread_count"] == 0


def test_a_queued_push_is_due_by_the_clock_that_dispatches_it(
    session_factory: sessionmaker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`dispatch_due()` compares `next_attempt_at` with the application's
    clock, so a new delivery's first attempt time is taken from that clock."""
    monkeypatch.setattr("reservations.models.push_delivery.datetime", _AppClockBehind)
    before = datetime.now(timezone.utc) - SKEW
    with session_factory() as session:
        user = User(name="Clock", email="clock-push@example.com", password_hash="x")
        session.add(user)
        session.flush()
        delivery = PushDelivery(user_id=user.id, title="t", message="m")
        session.add(delivery)
        session.flush()
        after = datetime.now(timezone.utc) - SKEW
        assert before <= delivery.next_attempt_at <= after
