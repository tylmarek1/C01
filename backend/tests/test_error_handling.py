import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from reservations.main import app


def test_unhandled_exception_is_logged_and_returns_a_generic_500(
    session_factory: sessionmaker,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A genuine bug (not an intentional HTTPException) used to produce no
    application-level log line anywhere — see docs/capability-map.md.

    `raise_server_exceptions=False`: Starlette's ServerErrorMiddleware sends
    our handler's response to the client *and* re-raises the original
    exception up the ASGI stack (so a real deployment's server-level
    logging still sees it too) — TestClient re-raises that into the test
    process by default, precisely so a 500 can't pass silently. Here we
    want to inspect the response our handler actually built, so we opt out.
    """
    client = TestClient(app, raise_server_exceptions=False)
    client.post(
        "/auth/register",
        json={"name": "Quinn", "email": "quinn@example.com", "password": "supersecret"},
    )

    def _boom(password: str, password_hash: str) -> bool:
        raise RuntimeError("simulated bug, not an HTTPException")

    # Patch where it's used (auth.py imported the name directly), not where
    # it's defined.
    monkeypatch.setattr("reservations.api.auth.verify_password", _boom)

    with caplog.at_level(logging.ERROR, logger="reservations.api"):
        response = client.post(
            "/auth/login",
            json={"email": "quinn@example.com", "password": "supersecret"},
        )

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert any("Unhandled exception" in record.message for record in caplog.records)


def test_an_intentional_http_exception_is_untouched_by_the_handler(
    session_factory: sessionmaker,
) -> None:
    """The catch-all handler must not swallow deliberate HTTPExceptions —
    their normal status code and message still have to come through."""
    response = TestClient(app).post(
        "/auth/login", json={"email": "nobody@example.com", "password": "wrong"}
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


def test_an_unreachable_database_is_a_logged_503_not_a_silent_hang(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """C10 situation 3: with the database down, a request must fail fast and
    leave one diagnosable ERROR line (operation + driver error), and the
    client gets a 503, not a generic 500. A real connection to a closed port,
    not a mocked exception."""
    from reservations.db import make_engine, make_session_factory
    from reservations.deps import get_db

    dead = make_session_factory(
        make_engine("postgresql+psycopg://nobody:nothing@127.0.0.1:1/nothing")
    )

    def _dead_db():
        db = dead()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _dead_db
    try:
        with caplog.at_level(logging.ERROR, logger="reservations.api"):
            response = TestClient(app, raise_server_exceptions=False).post(
                "/auth/login",
                json={"email": "quinn@example.com", "password": "supersecret"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 503
    assert response.json() == {"detail": "Service temporarily unavailable"}
    lines = [r.message for r in caplog.records if r.levelno == logging.ERROR]
    # The driver error differs by OS (refused on Linux, ConnectionTimeout on
    # Windows); both are psycopg OperationalErrors and both must be named.
    assert any(
        m.startswith("Database unavailable on POST /auth/login: ") for m in lines
    )
    assert not any("nothing@" in m for m in lines)  # no credentials in the log


def test_an_unhandled_500_still_carries_cors_headers(
    session_factory: sessionmaker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression (multi-agent browser simulation, 2026-12-07): the catch-all handler ran in
    Starlette's ServerErrorMiddleware, outside CORSMiddleware, so a 500 had no
    `Access-Control-Allow-Origin`. The browser then reported a CORS error, the
    frontend never saw the response, and forms silently reset with no message."""
    client = TestClient(app, raise_server_exceptions=False)
    client.post(
        "/auth/register",
        json={"name": "Cora", "email": "cora@example.com", "password": "supersecret"},
    )

    def _boom(password: str, password_hash: str) -> bool:
        raise RuntimeError("simulated bug")

    monkeypatch.setattr("reservations.api.auth.verify_password", _boom)
    response = client.post(
        "/auth/login",
        json={"email": "cora@example.com", "password": "supersecret"},
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_an_exhausted_connection_pool_is_a_503_with_cors_headers(
    session_factory: sessionmaker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Waiting for a pooled connection timed out (SQLAlchemy `TimeoutError`):
    the database is overloaded, not the request wrong — a 503 the frontend
    can read, like an unreachable database, not an anonymous 500."""
    from sqlalchemy.exc import TimeoutError as PoolTimeout

    client = TestClient(app, raise_server_exceptions=False)
    client.post(
        "/auth/register",
        json={"name": "Pia", "email": "pia@example.com", "password": "supersecret"},
    )

    def _pool_timeout(password: str, password_hash: str) -> bool:
        raise PoolTimeout("QueuePool limit of size 5 overflow 10 reached")

    monkeypatch.setattr("reservations.api.auth.verify_password", _pool_timeout)
    response = client.post(
        "/auth/login",
        json={"email": "pia@example.com", "password": "supersecret"},
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 503
    assert response.json() == {"detail": "Service temporarily unavailable"}
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
