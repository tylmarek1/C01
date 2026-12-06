"""Request/response schemas for registration, login and the caller's own account."""

import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from reservations.models import UserRole
from reservations.security import BCRYPT_MAX_BYTES


class RegisterRequest(BaseModel):
    """Body of `POST /auth/register`.

    The password cap mirrors bcrypt's 72-byte input limit (ADR-003): at most
    72 characters *and* 72 UTF-8 bytes, so non-ASCII passwords get a 422
    instead of a bcrypt error; the email must be well-formed.
    """

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def _password_fits_bcrypt(cls, value: str) -> str:
        """Reject a password longer than BCRYPT_MAX_BYTES once UTF-8 encoded."""
        if len(value.encode("utf-8")) > BCRYPT_MAX_BYTES:
            raise ValueError(
                f"Password must be at most {BCRYPT_MAX_BYTES} bytes (UTF-8)"
            )
        return value


class LoginRequest(BaseModel):
    """Body of `POST /auth/login` — email and password, checked against the stored
    bcrypt hash."""

    email: EmailStr
    password: str


class UserOut(BaseModel):
    """Public representation of a user account — never includes the password hash.

    Nested in most responses that name a person (booker, sender, reviewer…).
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    email: EmailStr
    role: UserRole
    avatar_url: str | None = None


class UserUpdate(BaseModel):
    """Body of `PATCH /auth/me` — the caller's new display name."""

    name: str = Field(min_length=1, max_length=100)


class TokenResponse(BaseModel):
    """Successful login/registration: a JWT bearer token (ADR-003) and the user.

    The client sends `access_token` as `Authorization: Bearer <token>`.
    """

    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CalendarTokenOut(BaseModel):
    """A freshly issued personal calendar-feed token.

    Used in the URL of the caller's `calendar.ics` subscription; issuing a new
    one replaces (and so revokes) the previous token.
    """

    calendar_token: str
