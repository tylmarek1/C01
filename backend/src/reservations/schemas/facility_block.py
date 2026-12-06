"""Request/response schemas for facility blocks (BR-08)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from reservations.schemas.court import CourtOut


class FacilityBlockCreate(BaseModel):
    """Body of `POST /facility-blocks` — close a court for an interval (BR-08).

    Both times must carry a UTC offset (BR-01) and the interval must be
    non-empty. `weeks` (2–26) repeats the block weekly; leave it out for a
    one-off block.
    """

    court_id: uuid.UUID
    start_time: datetime
    end_time: datetime
    reason: str = Field(min_length=1, max_length=300)
    # Omitted/None = a single one-off block (today's behaviour, unchanged).
    # Set = create this many weekly occurrences, same weekday/time each week.
    weeks: int | None = Field(default=None, ge=2, le=26)

    @field_validator("start_time")
    @classmethod
    def start_time_must_be_aware(cls, value: datetime) -> datetime:
        """Reject a `start_time` without a UTC offset (BR-01), answered as 422."""
        if value.tzinfo is None:
            raise ValueError("start_time must include a timezone offset")
        return value

    @field_validator("end_time")
    @classmethod
    def end_time_after_start(cls, end_time: datetime, info) -> datetime:
        """Reject an `end_time` without a UTC offset or not after `start_time`
        (BR-01), answered as 422.

        The ordering check is skipped when `start_time` itself failed validation.
        """
        if end_time.tzinfo is None:
            raise ValueError("end_time must include a timezone offset")
        start_time = info.data.get("start_time")
        if start_time is not None and end_time <= start_time:
            raise ValueError("end_time must be after start_time")
        return end_time


class FacilityBlockOut(BaseModel):
    """A facility block as listed to everyone.

    `series_id` is shared by every occurrence of a weekly block and is None for
    a one-off block.
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    court: CourtOut
    start_time: datetime
    end_time: datetime
    reason: str
    created_at: datetime
    series_id: uuid.UUID | None
