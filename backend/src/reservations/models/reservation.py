"""`Reservation`, `ReservationStatus`, `ACTIVE_RESERVATION_STATUSES` and
`REAL_BOOKING_STATUSES`.

The core aggregate of the system. Its table carries the PostgreSQL exclusion
constraint `no_overlapping_active_reservations` that enforces BR-02 (no two
blocking reservations of one court overlap) under concurrency (ADR-001,
REQ-02). Status changes go only through `lifecycle.transition()` (BR-09)."""

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    func,
    literal_column,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from reservations.db import Base
from reservations.models.court import Court
from reservations.models.user import User


class ReservationStatus(enum.StrEnum):
    """The reservation lifecycle states (BR-09). PENDING, PENDING_APPROVAL,
    CONFIRMED and CHECKED_IN block the court (`ACTIVE_RESERVATION_STATUSES`);
    CANCELLED, EXPIRED, REJECTED, COMPLETED and NO_SHOW are absorbing."""

    PENDING = "PENDING"  # temporary hold; must be confirmed before it expires
    # Submitted on a court that requires approval; waiting for a venue manager
    # to approve or reject it before approval_expires_at.
    PENDING_APPROVAL = "PENDING_APPROVAL"
    CONFIRMED = "CONFIRMED"
    CHECKED_IN = "CHECKED_IN"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"  # a PENDING hold or a PENDING_APPROVAL request that timed out
    REJECTED = "REJECTED"  # a venue manager declined a PENDING_APPROVAL request
    NO_SHOW = "NO_SHOW"  # confirmed but never checked in before the slot ended


# Statuses that still occupy the court — the exclusion constraint below and
# every "is this slot free" check must agree on this set.
ACTIVE_RESERVATION_STATUSES = (
    ReservationStatus.PENDING,
    ReservationStatus.PENDING_APPROVAL,
    ReservationStatus.CONFIRMED,
    ReservationStatus.CHECKED_IN,
)

# Statuses of a booking that really took the court in reporting (popularity,
# busiest hours, utilization): confirmed, then played or no-showed. A still-
# pending hold/request or a released reservation never held the slot for real.
REAL_BOOKING_STATUSES = (
    ReservationStatus.CONFIRMED,
    ReservationStatus.CHECKED_IN,
    ReservationStatus.COMPLETED,
    ReservationStatus.NO_SHOW,
)


class Reservation(Base):
    """One player's booking of one court for a half-open interval
    [start_time, end_time) (BR-01). `user_id` is the owner.

    Database constraints:

    - `no_overlapping_active_reservations` — GiST exclusion constraint: no two
      reservations of one court in a blocking status may have overlapping
      `tstzrange(start, end, '[)')`. This is the enforcement of BR-02 and the
      reason concurrent creates cannot double-book (ADR-001, REQ-02); its
      status list must equal `ACTIVE_RESERVATION_STATUSES`.
    - `reservation_time_order` — `end_time > start_time` (BR-01).
    - `reservation_pending_approval_has_deadline` — a PENDING_APPROVAL row
      always has `approval_expires_at` (BR-12, risk R-07).

    `hold_expires_at` is the BR-06 hold deadline and `approval_expires_at`
    the BR-12 approval deadline; `lifecycle.transition()` clears the hold on
    entering CONFIRMED/PENDING_APPROVAL and the approval deadline on leaving
    PENDING_APPROVAL."""

    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint("end_time > start_time", name="reservation_time_order"),
        # R-07: a request awaiting approval always has its BR-12 deadline,
        # otherwise the worker never expires it and it blocks the court.
        CheckConstraint(
            "status <> 'PENDING_APPROVAL' OR approval_expires_at IS NOT NULL",
            name="reservation_pending_approval_has_deadline",
        ),
        # Half-open ranges '[)' so back-to-back slots (10:00-11:00, 11:00-12:00)
        # are allowed. Any status that still holds the court — including a
        # PENDING hold, not just CONFIRMED — must not overlap another.
        ExcludeConstraint(
            (literal_column("court_id"), "="),
            (literal_column("tstzrange(start_time, end_time, '[)')"), "&&"),
            name="no_overlapping_active_reservations",
            using="gist",
            where=text(
                "status IN ('PENDING', 'PENDING_APPROVAL', 'CONFIRMED', 'CHECKED_IN')"
            ),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    court_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courts.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(ReservationStatus, name="reservation_status"),
        default=ReservationStatus.PENDING,
    )
    # Set while PENDING; the background worker expires the hold once this
    # passes. Cleared (NULL) once confirmed.
    hold_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    # Set while PENDING_APPROVAL: min(submission + APPROVAL_WINDOW, start_time).
    # The worker expires the request once this passes; cleared when decided.
    approval_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    reminder_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    series_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reservation_series.id"), default=None
    )
    # "Find a partner": the booker can open their own slot up for other
    # players to request a guest spot on, instead of inviting people by email.
    open_to_join: Mapped[bool] = mapped_column(default=False)
    open_note: Mapped[str | None] = mapped_column(String(200), default=None)
    # The price quoted from the court's rates when the slot was booked (or
    # last moved) — a later price change doesn't reprice it (ADR-009).
    # Null: the court publishes no price for (part of) that slot.
    price_total: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    court: Mapped[Court] = relationship()
    user: Mapped[User] = relationship()
