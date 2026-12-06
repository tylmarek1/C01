"""Request/response schemas for reservations, plus the slot-shape check shared
by every endpoint that accepts an interval (BR-01, BR-04).
"""

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from reservations.models import PaymentStatus, ReservationEventType, ReservationStatus
from reservations.schemas.auth import UserOut
from reservations.schemas.court import CourtOut
from reservations.schemas.reservation_guest import ReservationGuestOut

ALLOWED_DURATIONS_MINUTES = {60, 90, 120}
# Opening hours are a wall-clock rule at the venue, not at whatever UTC
# offset a client happens to send — always check them in the venue's own
# zone. The hours themselves live in the database per venue (ADR-009,
# booking_validation.check_within_opening_hours), not here.
VENUE_TZ = ZoneInfo("Europe/Prague")

_durations = sorted(ALLOWED_DURATIONS_MINUTES)
# "60, 90 or 120" — built from the set so the message can't drift from it.
_ALLOWED_DURATIONS_TEXT = (
    f"{', '.join(map(str, _durations[:-1]))} or {_durations[-1]}"
    if len(_durations) > 1
    else str(_durations[0])
)


def validate_slot_shape(start_time: datetime, end_time: datetime) -> None:
    """Check that `[start_time, end_time)` is a bookable slot shape (BR-01, BR-04).

    Both ends must carry a UTC offset, the interval must be non-empty and last
    one of `ALLOWED_DURATIONS_MINUTES` (60, 90 or 120 minutes), and it must
    start on :00 or :30 in venue-local time (Europe/Prague — known pitfall #1). Shared by new bookings, reschedules,
    recurring-series occurrences and the availability check. Opening hours need
    the court's venue, so they're checked against the database in
    `booking_validation.check_within_opening_hours`.

    Raises:
        ValueError: on the first violated rule; inside a schema validator
            Pydantic turns it into a 422.
    """
    if start_time.tzinfo is None or end_time.tzinfo is None:
        raise ValueError("start_time and end_time must include a timezone offset")
    if end_time <= start_time:
        raise ValueError("end_time must be after start_time")

    duration_minutes = (end_time - start_time).total_seconds() / 60
    if duration_minutes not in ALLOWED_DURATIONS_MINUTES:
        raise ValueError(f"reservation must be {_ALLOWED_DURATIONS_TEXT} minutes long")

    local_start = start_time.astimezone(VENUE_TZ)

    if local_start.minute not in (0, 30):
        raise ValueError("reservation must start on the hour or half hour")


class ReservationCreate(BaseModel):
    """Body of `POST /reservations` (OP-01 Create) — court and interval.

    Only the slot shape is validated here (BR-01, BR-04); the booking window,
    opening hours, per-user limits and overlap are checked by the service.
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


class ReservationOpenUpdate(BaseModel):
    """Body of `PATCH /reservations/{id}/open` — whether other players may ask to
    join this game, and an optional note shown to them.
    """

    open_to_join: bool
    open_note: str | None = Field(default=None, max_length=200)


class ReservationReschedule(BaseModel):
    """Body of `PATCH /reservations/{id}/reschedule` — the new interval.

    Validated for slot shape like a new booking (BR-01, BR-04).
    """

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


class ReservationSeriesCreate(BaseModel):
    """Body of `POST /reservations/series` — the same slot every week for
    `weeks` (2–26) weeks, starting with the given interval.
    """

    court_id: uuid.UUID
    start_time: datetime
    end_time: datetime
    weeks: int = Field(ge=2, le=26)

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
        """Validate the first occurrence's shape once `end_time` is known.

        Same checks as a single booking (BR-01, BR-04); the other weeks repeat
        this interval.

        Skipped when `start_time` itself failed validation.
        """
        start_time: datetime | None = info.data.get("start_time")
        if start_time is None:
            return end_time
        validate_slot_shape(start_time, end_time)
        return end_time


class ReservationOut(BaseModel):
    """A reservation as its owner sees it.

    `hold_expires_at` is set while it is a PENDING hold (BR-06),
    `approval_expires_at` while it is PENDING_APPROVAL (BR-12); `series_id`
    links the occurrences of a weekly series.
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    court: CourtOut
    start_time: datetime
    end_time: datetime
    status: ReservationStatus
    hold_expires_at: datetime | None
    approval_expires_at: datetime | None
    series_id: uuid.UUID | None
    open_to_join: bool
    open_note: str | None
    # Quoted when booked (ADR-009); None when the court publishes no price.
    price_total: float | None = None
    # Status of the most recent payment (ADR-010); None = never paid. Filled
    # in by the list endpoints only.
    payment_status: PaymentStatus | None = None
    created_at: datetime


class ReservationAdminOut(ReservationOut):
    """Same as ReservationOut, plus who booked it — for venue-manager views only."""

    user: UserOut
    guests: list[ReservationGuestOut] = []


class OpenGameOut(ReservationOut):
    """A reservation browsed via GET /reservations/open — includes the
    booker (so you know who you'd be playing with) and remaining capacity."""

    user: UserOut
    spots_left: int


class ReservationSplitParticipant(BaseModel):
    """One participant's even share of a reservation's quoted price."""

    user: UserOut
    share: float


class ReservationSplit(BaseModel):
    """A cost-split calculation for a reservation — nothing is charged.

    Divides the price quoted at booking time (`price_total`, ADR-009) evenly
    between the booker and their guests; `total_cost` and `per_person` are None
    when the court published no price.
    """

    total_cost: float | None
    currency_note: str = "The price quoted when the slot was booked."
    duration_hours: float
    participant_count: int
    per_person: float | None
    participants: list[ReservationSplitParticipant]


class ReservationEventOut(BaseModel):
    """One entry of a reservation's history (`GET /reservations/{id}/history`).

    `actor` is the user who caused it, None for the system (e.g. hold or
    approval expiry).
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    event_type: ReservationEventType
    actor_id: uuid.UUID | None
    actor: UserOut | None
    note: str | None
    created_at: datetime


class ReservationSeriesOut(BaseModel):
    """Result of booking a weekly series.

    `booked` holds the occurrences that were created; `failed_weeks` lists the
    1-based week numbers that couldn't be booked (e.g. the slot was taken), so
    a series can succeed partially.
    """

    series_id: uuid.UUID
    requested_occurrences: int
    booked: list[ReservationOut]
    failed_weeks: list[int]
