"""Response and query schemas for court availability: the day view (outside
the spec baseline) and the OP-02 interval check (REQ-03)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, model_validator

from reservations.models import ReservationStatus
from reservations.schemas.reservation import validate_slot_shape


class BusySlot(BaseModel):
    """One interval on a day's availability grid during which the court is taken.

    `source` says why: a reservation in a blocking state (BR-02, with its
    `status`) or a facility block (BR-08, with the manager's `reason`).
    """

    start_time: datetime
    end_time: datetime
    source: Literal["RESERVATION", "FACILITY_BLOCK"]
    # Only set when source=RESERVATION.
    status: ReservationStatus | None = None
    # Only set when source=FACILITY_BLOCK — the manager's free-text reason
    # (e.g. "Court maintenance").
    reason: str | None = None


class CourtAvailability(BaseModel):
    """A court's availability for one venue-local day (`GET /courts/{id}/availability`).

    `opens_at`/`closes_at` are that weekday's opening hours from the venue
    (ADR-009, BR-04); `closed` is True when the venue is closed that day.
    `busy` lists the taken intervals; everything else inside the opening hours
    is free.
    """

    court_id: str
    date: str
    opens_at: str
    closes_at: str
    # The venue's opening hours for that weekday come from the database
    # (ADR-009); on a closed day opens_at == closes_at (local midnight).
    closed: bool = False
    busy: list[BusySlot]


class AvailabilityCheckQuery(BaseModel):
    """Query string of GET /courts/{id}/availability/check — the interval must
    be a valid slot (BR-01, BR-04)."""

    start_time: datetime
    end_time: datetime

    @model_validator(mode="after")
    def validate_interval(self) -> "AvailabilityCheckQuery":
        """Reject an interval that isn't a valid slot shape (BR-01, BR-04).

        Raises ValueError, answered as 422, via `validate_slot_shape`; opening
        hours are checked later against the venue.
        """
        validate_slot_shape(self.start_time, self.end_time)
        return self


class AvailabilityVerdict(BaseModel):
    """Answer to "is this exact interval free?" (OP-02, REQ-03).

    `reason` is set only when `available` is False and names the cause: an
    overlapping blocking reservation or a facility block. A verdict changes no
    state.
    """

    court_id: uuid.UUID
    start_time: datetime
    end_time: datetime
    available: bool
    reason: Literal["RESERVATION_OVERLAP", "FACILITY_BLOCK"] | None = None
