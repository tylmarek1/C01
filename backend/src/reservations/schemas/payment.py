"""Request/response schemas for reservation payments and refunds (ADR-010)."""

import uuid
from datetime import datetime

from pydantic import BaseModel

from reservations.models import PaymentMethod, PaymentStatus, ReservationStatus
from reservations.schemas.auth import UserOut
from reservations.schemas.court import CourtOut


class PaymentCreate(BaseModel):
    """Body of an online payment for a reservation (ADR-010).

    The amount isn't sent: the reservation's quoted `price_total` is charged.
    """

    # Mock gateway only (ADR-010): ask it to decline the charge, to try the
    # failure path end to end.
    decline: bool = False


class PaymentOut(BaseModel):
    """One payment of a reservation, online or cash (ADR-010).

    `status` follows the payment's own lifecycle (PENDING, PAID, FAILED, the
    refund states); `failure_reason` is set for a declined charge; `paid_at`
    and `refunded_at` record when money moved.
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    reservation_id: uuid.UUID
    amount: float
    currency: str
    method: PaymentMethod
    status: PaymentStatus
    provider: str | None
    failure_reason: str | None
    created_at: datetime
    paid_at: datetime | None
    refunded_at: datetime | None


class PaymentReservationOut(BaseModel):
    """Just enough of the reservation to recognise it in a payments list."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    court: CourtOut
    user: UserOut
    start_time: datetime
    end_time: datetime
    status: ReservationStatus


class PaymentAdminOut(PaymentOut):
    """A payment as listed to venue managers: the payment, its reservation, and
    how many automatic refund attempts the worker has made so far.
    """

    reservation: PaymentReservationOut
    refund_attempts: int
