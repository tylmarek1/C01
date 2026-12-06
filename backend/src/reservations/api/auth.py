"""HTTP API for accounts and authentication: `/auth/...`.

Registration and login issue a stateless JWT bearer token (ADR-003;
passwords hashed with bcrypt). Both are rate-limited in-process
(`rate_limit.py`) against automated abuse. The `/auth/me` endpoints let the
signed-in user read and edit their own profile, upload an avatar and issue
the token for their personal calendar feed.
"""

import secrets

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from reservations.deps import get_current_user, get_db
from reservations.images import compress_and_store_avatar
from reservations.models import User
from reservations.rate_limit import enforce_rate_limit, reset as reset_rate_limit
from reservations.schemas.auth import (
    CalendarTokenOut,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
    UserUpdate,
)
from reservations.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

# Deliberately generous — this guards against automated abuse (credential
# stuffing, mass account creation), not against a legitimate user who
# mistypes a password a couple of times. See docs/capability-map.md.
_LOGIN_MAX_ATTEMPTS = 10
_LOGIN_WINDOW_SECONDS = 300
_REGISTER_MAX_ATTEMPTS = 10
_REGISTER_WINDOW_SECONDS = 3600


def _client_ip(request: Request) -> str:
    """The caller's IP address as seen by the server (`"unknown"` if unavailable); used as the per-IP rate-limit key for registration."""
    return request.client.host if request.client else "unknown"


@router.post(
    "/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED
)
def register(
    payload: RegisterRequest, request: Request, db: Session = Depends(get_db)
) -> TokenResponse:
    """Create a player account and sign it in immediately (201 with a token and
    the user).

    Public. Rate-limited per client IP (429 after `_REGISTER_MAX_ATTEMPTS`
    attempts per hour); 409 if the email is already registered; 422 for an
    invalid payload. New accounts always get the default `PLAYER` role.
    """
    enforce_rate_limit(
        f"register:{_client_ip(request)}",
        max_attempts=_REGISTER_MAX_ATTEMPTS,
        window_seconds=_REGISTER_WINDOW_SECONDS,
    )

    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest, request: Request, db: Session = Depends(get_db)
) -> TokenResponse:
    """Exchange email and password for a JWT bearer token and the user.

    Public. 401 for an unknown email or a wrong password (deliberately the same
    message for both). Rate-limited per email address — 429 after
    `_LOGIN_MAX_ATTEMPTS` attempts in `_LOGIN_WINDOW_SECONDS` — and the counter
    is reset by a successful login.
    """
    # Keyed by email, not IP: the threat this stops is guessing one
    # account's password, which is exactly as effective distributed across
    # many source IPs. A generous per-IP register limit above separately
    # covers mass account creation.
    rate_key = f"login:{payload.email.lower()}"
    enforce_rate_limit(
        rate_key, max_attempts=_LOGIN_MAX_ATTEMPTS, window_seconds=_LOGIN_WINDOW_SECONDS
    )

    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    reset_rate_limit(rate_key)
    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> UserOut:
    """The signed-in user's profile (401 without a valid token)."""
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserOut:
    """Change the signed-in user's display name; returns the updated profile."""
    current_user.name = payload.name
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/me/avatar", response_model=UserOut)
def upload_avatar(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserOut:
    """Upload a new profile picture for the signed-in user. The image is
    validated and re-compressed by `images.compress_and_store_avatar` (400 for
    a non-image, an unsupported type, or a file over the size limit); the
    returned profile carries the new `avatar_url`.
    """
    raw = file.file.read()
    current_user.avatar_url = compress_and_store_avatar(file, raw)
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/me/calendar-token", response_model=CalendarTokenOut)
def issue_calendar_token(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CalendarTokenOut:
    """(Re)issues the opaque token used to authenticate the personal .ics
    calendar feed URL — regenerating invalidates any link handed out before."""
    current_user.calendar_token = secrets.token_urlsafe(32)
    db.commit()
    return CalendarTokenOut(calendar_token=current_user.calendar_token)
