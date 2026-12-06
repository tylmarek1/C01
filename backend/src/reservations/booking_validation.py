"""Checks shared by new bookings, reschedules, and recurring-series
occurrences — kept out of the route handlers so they stay easy to read."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from reservations import opening_hours, rules
from reservations.models import (
    ACTIVE_RESERVATION_STATUSES,
    Court,
    FacilityBlock,
    Reservation,
    ReservationStatus,
    User,
)
from reservations.schemas.reservation import VENUE_TZ
from reservations.schemas.time_of_day import minute_label

# Causes reported by the availability verdict (schemas/availability.py mirrors them as a Literal).
AVAILABILITY_RESERVATION_OVERLAP = "RESERVATION_OVERLAP"
AVAILABILITY_FACILITY_BLOCK = "FACILITY_BLOCK"


def _overlapping_facility_block(
    db: Session, court_id: uuid.UUID, start_time: datetime, end_time: datetime
) -> FacilityBlock | None:
    """Return one FacilityBlock on `court_id` overlapping `[start_time, end_time)`
    (half-open, BR-01), or None."""
    stmt = (
        select(FacilityBlock)
        .where(FacilityBlock.court_id == court_id)
        .where(FacilityBlock.start_time < end_time)
        .where(FacilityBlock.end_time > start_time)
    )
    return db.scalar(stmt.limit(1))


def check_within_opening_hours(
    db: Session, court: Court, start_time: datetime, end_time: datetime
) -> None:
    """BR-04: the whole slot lies within the venue's opening hours on the
    venue-local day it starts (ADR-009). INVALID_INPUT (422) like the rest
    of the slot shape."""
    day = start_time.astimezone(VENUE_TZ).date()
    minutes = opening_hours.weekly_hours(db, court.venue_id).get(day.weekday())
    if minutes is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The venue is closed on that day"
        )
    opens_at, closes_at = opening_hours.instants(day, minutes)
    if start_time < opens_at or end_time > closes_at:
        label = "-".join(minute_label(m) for m in minutes)
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"reservation must lie within opening hours {label}",
        )


def check_facility_available(
    db: Session, court_id: uuid.UUID, start_time: datetime, end_time: datetime
) -> None:
    """BR-08: reject a slot that overlaps a facility block on the court.

    Raises:
        HTTPException: 409 "Court unavailable: <block reason>".
    """
    block = _overlapping_facility_block(db, court_id, start_time, end_time)
    if block is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Court unavailable: {block.reason}"
        )


def find_availability_conflict(
    db: Session, court_id: uuid.UUID, start_time: datetime, end_time: datetime
) -> str | None:
    """OP-02 / REQ-03: what, if anything, makes the interval unavailable —
    occupancy only. User-specific rules (booking window, limits) are Create's."""
    if _overlapping_facility_block(db, court_id, start_time, end_time) is not None:
        return AVAILABILITY_FACILITY_BLOCK
    stmt = (
        select(Reservation.id)
        .where(Reservation.court_id == court_id)
        .where(Reservation.status.in_(ACTIVE_RESERVATION_STATUSES))
        .where(Reservation.start_time < end_time)
        .where(Reservation.end_time > start_time)
    )
    if db.scalar(stmt.limit(1)) is not None:
        return AVAILABILITY_RESERVATION_OVERLAP
    return None


def check_within_booking_window(
    start_time: datetime, now: datetime | None = None
) -> None:
    """BR-05: the start must be at least MIN_LEAD_MINUTES and at most
    MAX_ADVANCE_DAYS from `now` (default: current UTC instant). Both bounds are
    inclusive.

    Raises:
        HTTPException: 409 when the start is too soon or too far ahead.
    """
    now = now or datetime.now(timezone.utc)
    if start_time < now + timedelta(minutes=rules.MIN_LEAD_MINUTES):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Reservations must start at least {rules.MIN_LEAD_MINUTES} minutes from now",
        )
    if start_time > now + timedelta(days=rules.MAX_ADVANCE_DAYS):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Reservations can only be made up to {rules.MAX_ADVANCE_DAYS} days in advance",
        )


def check_active_reservation_limit(db: Session, user: User) -> None:
    """BR-07 active limit: reject when `user` already owns as many reservations
    in a blocking status (ACTIVE_RESERVATION_STATUSES) as their role allows.

    Raises:
        HTTPException: 409 when the limit is reached.
    """
    limit = rules.max_active_reservations(user.role)
    stmt = (
        select(func.count())
        .select_from(Reservation)
        .where(Reservation.user_id == user.id)
        .where(Reservation.status.in_(ACTIVE_RESERVATION_STATUSES))
    )
    count = db.scalar(stmt) or 0
    if count >= limit:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"You already have {limit} active reservations — cancel one before booking another",
        )


def check_no_show_penalty(db: Session, user: User) -> None:
    """BR-07 no-show pause: reject when `user` has NO_SHOW_LIMIT or more NO_SHOW
    reservations that started within the last NO_SHOW_WINDOW_DAYS.

    Raises:
        HTTPException: 409 with a message explaining the pause.
    """
    since = datetime.now(timezone.utc) - timedelta(days=rules.NO_SHOW_WINDOW_DAYS)
    stmt = (
        select(func.count())
        .select_from(Reservation)
        .where(Reservation.user_id == user.id)
        .where(Reservation.status == ReservationStatus.NO_SHOW)
        .where(Reservation.start_time >= since)
    )
    count = db.scalar(stmt) or 0
    if count >= rules.NO_SHOW_LIMIT:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"You've missed {count} reservations in the last {rules.NO_SHOW_WINDOW_DAYS} days without checking in — "
            f"new bookings are paused until fewer than {rules.NO_SHOW_LIMIT} of your no-shows fall within "
            f"the last {rules.NO_SHOW_WINDOW_DAYS} days. Contact the venue if this is a mistake.",
        )
