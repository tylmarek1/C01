import io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import sessionmaker
from support import default_venue_id

from reservations.main import app
from reservations.models import Court, SportType


def _tiny_jpeg() -> io.BytesIO:
    buffer = io.BytesIO()
    Image.new("RGB", (400, 300), color=(60, 90, 200)).save(buffer, format="JPEG")
    buffer.seek(0)
    return buffer


PRAGUE = ZoneInfo("Europe/Prague")


def at(hour: int, minute: int = 0) -> str:
    day = (datetime.now(PRAGUE) + timedelta(days=3)).date()
    return datetime(
        day.year, day.month, day.day, hour, minute, tzinfo=PRAGUE
    ).isoformat()


def register_and_login(
    client: TestClient, email: str, name: str = "Player"
) -> tuple[str, str]:
    client.post(
        "/auth/register", json={"name": name, "email": email, "password": "supersecret"}
    )
    response = client.post(
        "/auth/login", json={"email": email, "password": "supersecret"}
    )
    body = response.json()
    return body["access_token"], body["user"]["id"]


def seed_court(session_factory: sessionmaker, name: str = "Chat Court") -> str:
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


def test_dm_round_trip_and_unread_count(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token_a, user_a = register_and_login(client, "amara@example.com")
    token_b, user_b = register_and_login(client, "bo@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    opened = client.post(f"/chat/dm/{user_b}", headers=headers_a)
    assert opened.status_code == 200
    conversation_id = opened.json()["id"]
    assert opened.json()["kind"] == "DM"
    assert {p["id"] for p in opened.json()["participants"]} == {user_a, user_b}

    # Re-opening the same DM from either side returns the same conversation.
    reopened = client.post(f"/chat/dm/{user_a}", headers=headers_b)
    assert reopened.json()["id"] == conversation_id

    sent = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "hey, still on for tennis?"},
        headers=headers_a,
    )
    assert sent.status_code == 201
    assert sent.json()["sender"]["id"] == user_a

    conversations_b = client.get("/conversations", headers=headers_b).json()
    assert len(conversations_b) == 1
    assert conversations_b[0]["unread_count"] == 1
    assert conversations_b[0]["last_message"]["body"] == "hey, still on for tennis?"

    messages = client.get(
        f"/conversations/{conversation_id}/messages", headers=headers_b
    ).json()
    assert len(messages) == 1

    conversations_b_after_read = client.get("/conversations", headers=headers_b).json()
    assert conversations_b_after_read[0]["unread_count"] == 0


def test_cannot_message_yourself(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token, user_id = register_and_login(client, "cass@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(f"/chat/dm/{user_id}", headers=headers)
    assert response.status_code == 400


def test_non_participant_cannot_read_or_send(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token_a, user_a = register_and_login(client, "dax@example.com")
    token_b, user_b = register_and_login(client, "ezra@example.com")
    token_c, _user_c = register_and_login(client, "finn@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_c = {"Authorization": f"Bearer {token_c}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]

    assert (
        client.get(
            f"/conversations/{conversation_id}/messages", headers=headers_c
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/conversations/{conversation_id}/messages",
            json={"body": "hi"},
            headers=headers_c,
        ).status_code
        == 403
    )


def test_reservation_chat_booker_and_guest_can_message_stranger_cannot(
    session_factory: sessionmaker,
) -> None:
    client = TestClient(app)
    court_id = seed_court(session_factory)
    booker_token, booker_id = register_and_login(client, "gia@example.com")
    guest_token, _guest_id = register_and_login(client, "hugo@example.com", "Hugo")
    stranger_token, _stranger_id = register_and_login(client, "iva@example.com")
    booker_headers = {"Authorization": f"Bearer {booker_token}"}
    guest_headers = {"Authorization": f"Bearer {guest_token}"}
    stranger_headers = {"Authorization": f"Bearer {stranger_token}"}

    reservation_id = client.post(
        "/reservations",
        json={"court_id": court_id, "start_time": at(17), "end_time": at(18)},
        headers=booker_headers,
    ).json()["id"]

    # Before the guest is invited, only the booker can open the chat.
    assert (
        client.get(
            f"/reservations/{reservation_id}/chat", headers=guest_headers
        ).status_code
        == 403
    )

    client.post(
        f"/reservations/{reservation_id}/guests",
        json={"email": "hugo@example.com"},
        headers=booker_headers,
    )

    booker_chat = client.get(
        f"/reservations/{reservation_id}/chat", headers=booker_headers
    )
    assert booker_chat.status_code == 200
    conversation_id = booker_chat.json()["id"]
    assert {p["email"] for p in booker_chat.json()["participants"]} == {
        "gia@example.com",
        "hugo@example.com",
    }

    guest_chat = client.get(
        f"/reservations/{reservation_id}/chat", headers=guest_headers
    )
    assert guest_chat.status_code == 200
    assert guest_chat.json()["id"] == conversation_id

    sent = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "bring your own racket"},
        headers=guest_headers,
    )
    assert sent.status_code == 201

    assert (
        client.get(
            f"/reservations/{reservation_id}/chat", headers=stranger_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/conversations/{conversation_id}/messages", headers=stranger_headers
        ).status_code
        == 403
    )


def test_message_body_validation(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token_a, _user_a = register_and_login(client, "jael@example.com")
    token_b, user_b = register_and_login(client, "kit@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]
    empty = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": ""},
        headers=headers_a,
    )
    assert empty.status_code == 422


def test_sender_can_delete_own_message_others_cannot(
    session_factory: sessionmaker,
) -> None:
    client = TestClient(app)
    token_a, _user_a = register_and_login(client, "nadia@example.com")
    token_b, user_b = register_and_login(client, "omar-c@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]
    message = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "oops typo"},
        headers=headers_a,
    ).json()

    forbidden = client.delete(
        f"/conversations/{conversation_id}/messages/{message['id']}", headers=headers_b
    )
    assert forbidden.status_code == 403

    deleted = client.delete(
        f"/conversations/{conversation_id}/messages/{message['id']}", headers=headers_a
    )
    assert deleted.status_code == 204

    messages = client.get(
        f"/conversations/{conversation_id}/messages", headers=headers_a
    ).json()
    assert messages[0]["deleted_at"] is not None
    assert messages[0]["body"] == ""


def test_delete_broadcasts_to_other_participant(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token_a, _user_a = register_and_login(client, "priya@example.com")
    token_b, user_b = register_and_login(client, "quan@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]
    message = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "temporary"},
        headers=headers_a,
    ).json()

    with client.websocket_connect("/ws/chat") as ws:
        ws.send_json({"type": "auth", "token": token_b})
        client.delete(
            f"/conversations/{conversation_id}/messages/{message['id']}",
            headers=headers_a,
        )
        frame = ws.receive_json()
        assert frame["type"] == "message_deleted"
        assert frame["conversation_id"] == conversation_id
        assert frame["message_id"] == message["id"]


def test_reaction_toggle_add_and_remove(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token_a, _user_a = register_and_login(client, "reza@example.com")
    token_b, user_b = register_and_login(client, "sana@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]
    message_id = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "nice shot"},
        headers=headers_a,
    ).json()["id"]

    reacted = client.post(
        f"/conversations/{conversation_id}/messages/{message_id}/reactions",
        json={"emoji": "🎉"},
        headers=headers_b,
    )
    assert reacted.status_code == 200
    # The reactor's own view (this response is as seen by headers_b, who
    # just reacted) shows reacted_by_me=True.
    assert reacted.json()["reactions"] == [
        {"emoji": "🎉", "count": 1, "reacted_by_me": True}
    ]

    # The message sender, who didn't react, sees reacted_by_me=False for
    # the same underlying reaction.
    from_sender = client.get(
        f"/conversations/{conversation_id}/messages", headers=headers_a
    ).json()
    assert from_sender[-1]["reactions"] == [
        {"emoji": "🎉", "count": 1, "reacted_by_me": False}
    ]

    messages = client.get(
        f"/conversations/{conversation_id}/messages", headers=headers_b
    ).json()
    assert messages[-1]["reactions"] == [
        {"emoji": "🎉", "count": 1, "reacted_by_me": True}
    ]

    toggled_off = client.post(
        f"/conversations/{conversation_id}/messages/{message_id}/reactions",
        json={"emoji": "🎉"},
        headers=headers_b,
    )
    assert toggled_off.json()["reactions"] == []


def test_reaction_rejects_unknown_emoji_and_deleted_message(
    session_factory: sessionmaker,
) -> None:
    client = TestClient(app)
    token_a, _user_a = register_and_login(client, "tibor@example.com")
    token_b, user_b = register_and_login(client, "ursula@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]
    message_id = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "gg"},
        headers=headers_a,
    ).json()["id"]

    unsupported = client.post(
        f"/conversations/{conversation_id}/messages/{message_id}/reactions",
        json={"emoji": "🤡"},
        headers=headers_b,
    )
    assert unsupported.status_code == 400

    client.delete(
        f"/conversations/{conversation_id}/messages/{message_id}", headers=headers_a
    )
    on_deleted = client.post(
        f"/conversations/{conversation_id}/messages/{message_id}/reactions",
        json={"emoji": "👍"},
        headers=headers_b,
    )
    assert on_deleted.status_code == 409


def test_send_image_message(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token_a, _user_a = register_and_login(client, "vera@example.com")
    token_b, user_b = register_and_login(client, "walt@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]

    sent = client.post(
        f"/conversations/{conversation_id}/messages/image",
        data={"body": "check this out"},
        files={"file": ("court.jpg", _tiny_jpeg(), "image/jpeg")},
        headers=headers_a,
    )
    assert sent.status_code == 201
    body = sent.json()
    assert body["image_url"].startswith("/static/chat/")
    assert body["body"] == "check this out"

    messages = client.get(
        f"/conversations/{conversation_id}/messages", headers=headers_b
    ).json()
    assert messages[0]["image_url"] == body["image_url"]


def test_non_participant_cannot_delete_or_react(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token_a, _user_a = register_and_login(client, "xena-c@example.com")
    token_b, user_b = register_and_login(client, "yara@example.com")
    outsider_token, _outsider_id = register_and_login(client, "zane-c@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_outsider = {"Authorization": f"Bearer {outsider_token}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]
    message_id = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "private chat"},
        headers=headers_a,
    ).json()["id"]

    forbidden_react = client.post(
        f"/conversations/{conversation_id}/messages/{message_id}/reactions",
        json={"emoji": "👍"},
        headers=headers_outsider,
    )
    assert forbidden_react.status_code == 403

    forbidden_delete = client.delete(
        f"/conversations/{conversation_id}/messages/{message_id}",
        headers=headers_outsider,
    )
    assert forbidden_delete.status_code == 403


def test_websocket_receives_a_broadcast_message(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    token_a, user_a = register_and_login(client, "liv@example.com")
    token_b, user_b = register_and_login(client, "milo@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]

    with client.websocket_connect("/ws/chat") as ws:
        ws.send_json({"type": "auth", "token": token_b})
        client.post(
            f"/conversations/{conversation_id}/messages",
            json={"body": "on my way"},
            headers=headers_a,
        )
        frame = ws.receive_json()
        assert frame["type"] == "message"
        assert frame["conversation_id"] == conversation_id
        assert frame["message"]["body"] == "on my way"
        assert frame["message"]["sender"]["id"] == user_a


def test_an_open_websocket_holds_no_database_connection(
    session_factory: sessionmaker,
) -> None:
    """Regression (multi-agent browser simulation, 2026-12-07): the socket used to keep its
    `get_db` session — and so a pooled connection, `idle in transaction` —
    for as long as it stayed open. Fifteen open browser tabs exhausted the
    pool (5 + 10 overflow) and every other request then hung for 30 s and
    failed with a 500. Once authenticated, an open socket must hold none."""
    from reservations import deps

    client = TestClient(app)
    token_a, user_a = register_and_login(client, "pool-a@example.com")
    token_b, user_b = register_and_login(client, "pool-b@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]

    with client.websocket_connect("/ws/chat") as ws:
        ws.send_json({"type": "auth", "token": token_b})
        # A frame arriving proves the socket finished authenticating (its user
        # lookup is done and it is registered in the hub).
        client.post(
            f"/conversations/{conversation_id}/messages",
            json={"body": "ping"},
            headers=headers_a,
        )
        assert ws.receive_json()["type"] == "message"
        assert deps._engine.pool.checkedout() == 0


def test_websocket_closes_on_invalid_auth(session_factory: sessionmaker) -> None:
    client = TestClient(app)
    with client.websocket_connect("/ws/chat") as ws:
        ws.send_json({"type": "auth", "token": "not-a-real-token"})
        try:
            ws.receive_json()
            raised = False
        except Exception:
            raised = True
        assert raised


def test_unread_count_ignores_deleted_messages(session_factory: sessionmaker) -> None:
    """A tombstoned message has no content to read, so it must not keep the
    unread badge up — in the list view and in the single-conversation view."""
    client = TestClient(app)
    token_a, user_a = register_and_login(client, "tomb-a@example.com")
    token_b, user_b = register_and_login(client, "tomb-b@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    conversation_id = client.post(f"/chat/dm/{user_b}", headers=headers_a).json()["id"]
    kept = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "kept"},
        headers=headers_a,
    )
    assert kept.status_code == 201
    doomed_id = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"body": "oops"},
        headers=headers_a,
    ).json()["id"]
    deleted = client.delete(
        f"/conversations/{conversation_id}/messages/{doomed_id}", headers=headers_a
    )
    assert deleted.status_code == 204

    listing = client.get("/conversations", headers=headers_b).json()
    assert listing[0]["unread_count"] == 1
    single = client.post(f"/chat/dm/{user_a}", headers=headers_b).json()
    assert single["unread_count"] == 1
