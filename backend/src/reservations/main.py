"""The FastAPI application: lifespan (background worker + push dispatcher),
CORS and request-context middleware, the cached `/static` upload mount,
every router, and the app-wide error handling (503 for a database outage or
an exhausted connection pool, logged 500 for an unhandled bug — produced
inside CORSMiddleware so the browser can read it)."""

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from reservations.api import (
    activity,
    admin,
    auth,
    challenges,
    chat,
    courts,
    facility_blocks,
    favorites,
    notifications,
    payments,
    push,
    ratings,
    reservations,
    reviews,
    social,
    stats,
    teams,
    venues,
    waitlist,
)
from reservations.config import settings
from reservations.deps import session_factory
from reservations.observability import RequestContextMiddleware, configure_logging
from reservations.worker import run_forever, run_push_dispatcher

logger = logging.getLogger("reservations.api")
worker_logger = logging.getLogger("reservations.worker")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Start the background worker loop and the Web Push dispatcher (ADR-005)
    as asyncio tasks for the server's lifetime, and cancel them on shutdown.

    Also configures structured logging. All of it is skipped when
    `PYTEST_CURRENT_TEST` is set, so tests never run a second worker.
    """
    # Skipped under pytest (TestClient(app) without `with` never triggers
    # lifespan anyway, but `uv run pytest` also sets this so a `with`-style
    # test client wouldn't accidentally spin up a second worker loop either).
    tasks: list[asyncio.Task] = []
    if os.environ.get("PYTEST_CURRENT_TEST") is None:
        configure_logging(settings.log_format, settings.log_level)
        tasks.append(asyncio.create_task(run_forever(session_factory)))
        tasks.append(asyncio.create_task(run_push_dispatcher(session_factory)))
        # C10 situation 4: a restart should be visible in the app's own log,
        # not only in uvicorn's lines.
        worker_logger.info("Background worker and push dispatcher started")
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        if tasks:
            worker_logger.info("Background worker and push dispatcher stopped")


app = FastAPI(title="Sports Court Reservations", lifespan=lifespan)


class UnhandledErrorMiddleware:
    """Turn an unhandled exception into the generic logged 500 *inside*
    CORSMiddleware.

    FastAPI runs an `exception_handler(Exception)` in ServerErrorMiddleware,
    the outermost layer, so its 500 never passed through CORSMiddleware and
    had no `Access-Control-Allow-Origin`: the browser reported a CORS error,
    the frontend never saw the response, and a form silently reset (multi-agent
    browser simulation, 2026-12-07). Added before CORSMiddleware, so it sits inside
    it. If the response has already started the exception is re-raised —
    nothing valid can be sent any more."""

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the downstream ASGI `app`."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass the connection through; on an exception before the response
        started, log it and send `500 {"detail": "Internal server error"}`."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def send_tracking(message: Message) -> None:
            """Remember whether the response has started, then forward."""
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, send_tracking)
        except Exception:
            if started:
                raise
            logger.exception(
                "Unhandled exception on %s %s", scope.get("method"), scope.get("path")
            )
            response = JSONResponse(
                status_code=500, content={"detail": "Internal server error"}
            )
            await response(scope, receive, send)


# Inside CORSMiddleware (middleware added earlier runs further in).
app.add_middleware(UnhandledErrorMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    # Vite auto-increments the port when 5173 is taken, so also allow any
    # localhost port in dev instead of forcing FRONTEND_ORIGIN to be updated.
    allow_origin_regex=r"http://localhost:\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
# Added last, so it's the outermost user middleware: the request id and the
# access log line cover CORS preflights too.
app.add_middleware(RequestContextMiddleware)


class _CachedStaticFiles(StaticFiles):
    """images.py always writes a fresh UUID filename (never overwrites an
    existing one), so a URL under /static never changes its content — safe
    to tell the browser to cache it indefinitely instead of revalidating
    with the server on every page view."""

    def file_response(self, *args, **kwargs) -> Response:
        """Serve the file as StaticFiles does, adding a one-year `immutable`
        Cache-Control header."""
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


settings.upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", _CachedStaticFiles(directory=settings.upload_dir), name="static")

app.include_router(auth.router)
app.include_router(venues.router)
app.include_router(courts.router)
app.include_router(reservations.router)
app.include_router(payments.router)
app.include_router(waitlist.router)
app.include_router(notifications.router)
app.include_router(facility_blocks.router)
app.include_router(reviews.router)
app.include_router(favorites.router)
app.include_router(admin.router)
app.include_router(stats.router)
app.include_router(push.router)
app.include_router(social.router)
app.include_router(chat.router)
app.include_router(teams.router)
app.include_router(ratings.router)
app.include_router(challenges.router)
app.include_router(activity.router)


@app.exception_handler(OperationalError)
async def database_unavailable(request: Request, exc: OperationalError) -> JSONResponse:
    """The database could not be reached or dropped the connection: an
    outage of a dependency, not a bug, so a 503 and one ERROR line naming the
    operation and the driver's error (its text has host and port, never the
    password), without a traceback. Found missing in C10 situation 3."""
    reason = str(exc.orig).strip().splitlines()[0] if exc.orig else str(exc)
    logger.error(
        "Database unavailable on %s %s: %s: %s",
        request.method,
        request.url.path,
        type(exc.orig or exc).__name__,
        reason,
    )
    return JSONResponse(
        status_code=503, content={"detail": "Service temporarily unavailable"}
    )


@app.exception_handler(PoolTimeoutError)
async def connection_pool_exhausted(
    request: Request, exc: PoolTimeoutError
) -> JSONResponse:
    """No pooled database connection became free in time: the database side
    is overloaded, a dependency outage like `database_unavailable`, so the
    same 503 the frontend can show, and one ERROR line without a traceback."""
    logger.error(
        "Database connection pool exhausted on %s %s",
        request.method,
        request.url.path,
    )
    return JSONResponse(
        status_code=503, content={"detail": "Service temporarily unavailable"}
    )


@app.exception_handler(Exception)
async def log_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    """Routers raise HTTPException deliberately (handled by FastAPI's own
    default handler, untouched by this); this only catches genuine bugs —
    previously an unhandled exception produced no application-level log
    line anywhere. Not a logging platform, just the minimum that makes an
    unexpected 500 visible instead of silent."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness probe. Public, no authentication; always returns `{"status": "ok"}`
    while the process is serving requests. Does not touch the database.
    """
    return {"status": "ok"}
