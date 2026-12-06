"""Request/response schemas for the back-office endpoints in `api/admin.py`."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from reservations.models import AuditAction, UserRole
from reservations.schemas.auth import UserOut
from reservations.schemas.court import CourtOut


class UserAdminOut(UserOut):
    """A user as listed in the admin user table.

    Adds the account's creation time, its count of reservations in a blocking
    state (BR-02 — what the BR-07 active limit counts) and its all-time NO_SHOW
    count.
    """

    created_at: datetime
    active_reservation_count: int
    no_show_count: int


class UserRoleUpdate(BaseModel):
    """Body of `PATCH /admin/users/{id}/role` — the new role.

    Who may grant which role is decided in the route handler, not here.
    """

    role: UserRole


class CourtPopularity(BaseModel):
    """One entry of the dashboard's most-booked courts: the court and how many real
    bookings it has had."""

    court: CourtOut
    reservation_count: int


class HourlyDemand(BaseModel):
    """Number of real bookings starting in one venue-local hour of the day (0–23)."""

    hour: int
    count: int


class AdminStats(BaseModel):
    """Dashboard figures returned by `GET /admin/stats`.

    Reservation and court figures are scoped to the caller's venues
    (ADR-008); `total_users` is global. `status_breakdown` maps each status
    name to its count; `reservations_in_window` counts bookings created in the
    last `window_days` days; `no_show_rate` is NO_SHOW / (COMPLETED + NO_SHOW),
    rounded to 3 places.
    """

    total_reservations: int
    status_breakdown: dict[str, int]
    no_show_rate: float
    reservations_in_window: int
    window_days: int
    total_users: int
    total_courts: int
    top_courts: list[CourtPopularity]
    busiest_hours: list[HourlyDemand]


class AuditLogOut(BaseModel):
    """One audit-log entry (ADR-007): who changed which row, how, and what changed.

    `entity_type` is the table name; `actor` is None for changes by the
    background worker, the seed, or an anonymous request (registration);
    `changes` holds the recorded field values written by `audit.py`.
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    created_at: datetime
    actor: UserOut | None
    request_id: str | None
    action: AuditAction
    entity_type: str
    entity_id: uuid.UUID
    changes: dict[str, Any]
