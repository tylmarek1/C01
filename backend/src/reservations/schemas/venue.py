"""Request/response schemas for venues, their managers and opening hours (ADR-008,
ADR-009)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from reservations.schemas.auth import UserOut
from reservations.schemas.time_of_day import TimeOfDay, to_minute


class VenueOut(BaseModel):
    """A venue with its number of active courts; `active` False hides it from the public
    list."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    address: str | None = None
    description: str | None = None
    active: bool
    # Active courts only — filled in by the list/detail endpoints.
    court_count: int = 0


class VenueCreate(BaseModel):
    """Body of `POST /venues` (admin only); the name must be unique."""

    name: str = Field(min_length=1, max_length=100)
    address: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=500)


class VenueUpdate(BaseModel):
    """Body of `PATCH /venues/{id}` — every field optional; only fields sent change."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    address: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=500)
    active: bool | None = None


class VenueManagerOut(BaseModel):
    """A user assigned to manage a venue, and when the assignment was made."""

    model_config = {"from_attributes": True}

    user: UserOut
    created_at: datetime


class OpeningHoursDay(BaseModel):
    """One open weekday. A weekday missing from the list is closed."""

    weekday: int = Field(ge=0, le=6, description="0 = Monday … 6 = Sunday")
    opens_at: TimeOfDay
    closes_at: TimeOfDay

    @model_validator(mode="after")
    def opens_before_it_closes(self) -> "OpeningHoursDay":
        """Reject a day whose `opens_at` is not before its `closes_at` (422)."""
        if to_minute(self.opens_at) >= to_minute(self.closes_at):
            raise ValueError("opens_at must be before closes_at")
        return self


class OpeningHoursUpdate(BaseModel):
    """Body of `PUT /venues/{id}/opening-hours` — the whole new week (BR-04).

    At most one entry per weekday; a weekday left out is closed.
    """

    days: list[OpeningHoursDay] = Field(max_length=7)

    @model_validator(mode="after")
    def one_entry_per_weekday(self) -> "OpeningHoursUpdate":
        """Reject a week that lists the same weekday twice (422)."""
        weekdays = [day.weekday for day in self.days]
        if len(weekdays) != len(set(weekdays)):
            raise ValueError("each weekday may appear only once")
        return self
