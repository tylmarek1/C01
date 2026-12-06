"""Request/response schemas for the slot waitlist."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ValidationInfo, field_validator

from reservations.models import WaitlistStatus
from reservations.schemas.court import CourtOut
from reservations.schemas.reservation import validate_slot_shape


class WaitlistJoin(BaseModel):
    """Body of `POST /waitlist` — the exact taken slot to wait for.

    Matched exactly against court, start and end, so the interval must be a
    bookable slot shape like any reservation's (BR-01, BR-04; 422 otherwise).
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

    @field_validator("end_time")
    @classmethod
    def validate_slot(cls, end_time: datetime, info: ValidationInfo) -> datetime:
        """Validate the whole interval's shape once `end_time` is known (BR-01, BR-04).

        Skipped when `start_time` itself failed validation.
        """
        start_time: datetime | None = info.data.get("start_time")
        if start_time is None:
            return end_time
        validate_slot_shape(start_time, end_time)
        return end_time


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
