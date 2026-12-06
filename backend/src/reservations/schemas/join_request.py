"""Request/response schemas for requests to join another player's open game."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from reservations.models import JoinRequestStatus
from reservations.schemas.auth import UserOut


class JoinRequestCreate(BaseModel):
    """Body of a request to join a reservation that is open to join, with an optional
    short note to the booker."""

    note: str | None = Field(default=None, max_length=200)


class JoinRequestOut(BaseModel):
    """A join request as the reservation's booker sees it: who asked, with what note,
    and its status."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    user: UserOut
    status: JoinRequestStatus
    note: str | None
    created_at: datetime


class JoinRequestReservationOut(JoinRequestOut):
    """Same as JoinRequestOut, plus which reservation it's for — used on the
    requester's own "my join requests" listing."""

    reservation_id: uuid.UUID
