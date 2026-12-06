"""Request/response schemas for the slot waitlist."""

import uuid
from datetime import datetime

from pydantic import BaseModel, field_validator

from reservations.models import WaitlistStatus
from reservations.schemas.court import CourtOut


class WaitlistJoin(BaseModel):
    """Body of `POST /waitlist` — the exact taken slot to wait for.

    Matched exactly against court, start and end; `start_time` must carry a UTC
    offset.
    """

    court_id: uuid.UUID
    start_time: datetime
    end_time: datetime

    @field_validator("start_time")
    @classmethod
    def start_time_must_be_aware(cls, value: datetime) -> datetime:
        """Reject a `start_time` without a UTC offset (BR-01), answered as 422."""
        if value.tzinfo is None:
            raise ValueError("start_time must include a timezone offset")
        return value


class WaitlistEntryOut(BaseModel):
    """A waitlist entry as its owner sees it.

    `offer_expires_at` is set while the entry is OFFERED: the deadline to accept
    before the slot goes to the next player.
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    court: CourtOut
    start_time: datetime
    end_time: datetime
    status: WaitlistStatus
    offer_expires_at: datetime | None
    created_at: datetime
