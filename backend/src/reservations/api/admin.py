"""Back-office endpoints for venue managers and admins: dashboard stats, user
list and role changes, CSV export, a court-utilization heatmap and the audit
log.

Reservation and court figures are scoped to the venues the caller manages
(every venue for an admin, ADR-008); user listings are global. The audit log
is admin-only (ADR-007).
"""

import csv
import io
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from reservations import opening_hours
from reservations.deps import get_current_admin, get_current_manager, get_db
from reservations.models import (
    ACTIVE_RESERVATION_STATUSES,
    AuditAction,
    AuditLog,
    Court,
    Reservation,
    ReservationStatus,
    User,
    UserRole,
    VenueManager,
)
from reservations.models.reservation import REAL_BOOKING_STATUSES
from reservations.schemas.admin import (
    AdminStats,
    AuditLogOut,
    CourtPopularity,
    HourlyDemand,
    UserAdminOut,
    UserRoleUpdate,
)
from reservations.schemas.court import CourtOut
from reservations.schemas.reservation import VENUE_TZ
from reservations.schemas.stats import CourtUtilization, CourtUtilizationCell
from reservations.venue_access import (
    managed_courts_filter,
    managed_venue_ids,
    require_court_manager,
)

router = APIRouter(prefix="/admin", tags=["admin"])

# A cell a spreadsheet would evaluate as a formula (OWASP "CSV injection").
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_safe(value: object) -> object:
    """Prefix a string cell that starts like a formula with an apostrophe, so a
    spreadsheet opening the export shows it as text instead of running it
    (OWASP CSV injection). Non-string values pass through unchanged."""
    if isinstance(value, str) and value.startswith(_CSV_FORMULA_PREFIXES):
        return "'" + value
    return value


@router.get("/stats", response_model=AdminStats)
def get_stats(
    days: int = Query(default=30, ge=1, le=180),
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> AdminStats:
    """Return the dashboard statistics for the caller's venues (ADR-008).

    Requires a venue manager or admin (403 otherwise). Reservation figures —
    total, per-status breakdown, no-show rate, bookings created in the last
    `days` days, the five most-booked courts, and bookings per venue-local start
    hour — cover only courts of the venues the caller manages (all of them for
    an admin); `total_courts` is scoped the same way, `total_users` is global.

    The no-show rate is `NO_SHOW / (COMPLETED + NO_SHOW)`, 0 when neither has
    happened. "Most-booked" and "busiest hours" count only bookings that really
    took the court: CONFIRMED, CHECKED_IN, COMPLETED and NO_SHOW.
    """
    # Reservation figures cover only the venues this manager manages (all of
    # them for an admin); the user count stays global (ADR-008).
    in_scope = managed_courts_filter(db, manager, Reservation.court_id)
    total_reservations = (
        db.scalar(select(func.count()).select_from(Reservation).where(in_scope)) or 0
    )

    status_rows = db.execute(
        select(Reservation.status, func.count())
        .where(in_scope)
        .group_by(Reservation.status)
    ).all()
    status_breakdown = {row[0].value: row[1] for row in status_rows}

    completed = status_breakdown.get(ReservationStatus.COMPLETED.value, 0)
    no_shows = status_breakdown.get(ReservationStatus.NO_SHOW.value, 0)
    no_show_rate = (
        round(no_shows / (completed + no_shows), 3)
        if (completed + no_shows) > 0
        else 0.0
    )

    since = datetime.now(timezone.utc) - timedelta(days=days)
    reservations_in_window = (
        db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(in_scope)
            .where(Reservation.created_at >= since)
        )
        or 0
    )

    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    total_courts = (
        db.scalar(
            select(func.count())
            .select_from(Court)
            .where(managed_courts_filter(db, manager, Court.id))
        )
        or 0
    )

    booking_count = func.count(Reservation.id)
    top_rows = db.execute(
        select(Court, booking_count)
        .join(Reservation, Reservation.court_id == Court.id)
        .where(in_scope)
        .where(Reservation.status.in_(REAL_BOOKING_STATUSES))
        .group_by(Court.id)
        .order_by(booking_count.desc())
        .limit(5)
    ).all()
    top_courts = [
        CourtPopularity(court=CourtOut.model_validate(court), reservation_count=count)
        for court, count in top_rows
    ]

    hour_expr = func.extract(
        "hour", Reservation.start_time.op("AT TIME ZONE")(VENUE_TZ.key)
    )
    hour_rows = db.execute(
        select(hour_expr, func.count())
        .where(in_scope)
        .where(Reservation.status.in_(REAL_BOOKING_STATUSES))
        .group_by(hour_expr)
        .order_by(hour_expr)
    ).all()
    busiest_hours = [HourlyDemand(hour=int(row[0]), count=row[1]) for row in hour_rows]

    return AdminStats(
        total_reservations=total_reservations,
        status_breakdown=status_breakdown,
        no_show_rate=no_show_rate,
        reservations_in_window=reservations_in_window,
        window_days=days,
        total_users=total_users,
        total_courts=total_courts,
        top_courts=top_courts,
        busiest_hours=busiest_hours,
    )


@router.get("/users", response_model=list[UserAdminOut])
def list_users(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _manager: User = Depends(get_current_manager),
) -> list[UserAdminOut]:
    """List user accounts, newest first, with their reservation counters.

    Requires a venue manager or admin (403 otherwise). Not venue-scoped — every
    account is listed, paginated by `limit`/`offset`. Each row carries the
    user's count of reservations in a blocking state (BR-02, the statuses the
    BR-07 active limit counts) and their all-time NO_SHOW count, computed with
    two grouped queries for the whole page.
    """
    stmt = select(User).order_by(User.created_at.desc()).offset(offset).limit(limit)
    users = list(db.scalars(stmt))
    if not users:
        return []

    user_ids = [u.id for u in users]
    active_counts = dict(
        db.execute(
            select(Reservation.user_id, func.count())
            .where(Reservation.user_id.in_(user_ids))
            .where(Reservation.status.in_(ACTIVE_RESERVATION_STATUSES))
            .group_by(Reservation.user_id)
        ).all()
    )
    no_show_counts = dict(
        db.execute(
            select(Reservation.user_id, func.count())
            .where(Reservation.user_id.in_(user_ids))
            .where(Reservation.status == ReservationStatus.NO_SHOW)
            .group_by(Reservation.user_id)
        ).all()
    )

    return [
        UserAdminOut(
            id=u.id,
            name=u.name,
            email=u.email,
            role=u.role,
            avatar_url=u.avatar_url,
            created_at=u.created_at,
            active_reservation_count=active_counts.get(u.id, 0),
            no_show_count=no_show_counts.get(u.id, 0),
        )
        for u in users
    ]


@router.patch("/users/{user_id}/role", response_model=UserAdminOut)
def update_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdate,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> UserAdminOut:
    """Change a user's role (PLAYER, VENUE_MANAGER or ADMIN).

    Requires a venue manager or admin. A venue manager may only toggle
    PLAYER <-> VENUE_MANAGER: granting ADMIN, or changing an existing admin's
    role, is 403 for anyone but an admin. Nobody can change their own role
    (409); 404 for an unknown user.

    Any role other than VENUE_MANAGER drops all of the user's venue
    assignments, so a re-promoted manager regains no venue silently — an admin
    assigns venues afresh (ADR-008). A non-admin may only demote a manager whose
    every assignment is at a venue they themselves manage (403 otherwise).
    Returns the user with fresh reservation counters.
    """
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.id == manager.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You can't change your own role")
    # Granting/revoking ADMIN, or touching an existing admin's role at all,
    # is reserved to admins themselves — a venue manager keeps the existing
    # PLAYER <-> VENUE_MANAGER toggle only.
    if manager.role != UserRole.ADMIN and (
        payload.role == UserRole.ADMIN or user.role == UserRole.ADMIN
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")

    assignments = list(
        db.scalars(select(VenueManager).where(VenueManager.user_id == user.id))
    )
    own_venues = managed_venue_ids(db, manager)
    if (
        payload.role != UserRole.VENUE_MANAGER
        and own_venues is not None
        and any(a.venue_id not in own_venues for a in assignments)
    ):
        # Demoting drops the assignments below; a manager may only do that
        # to staff of their own venues, never to another venue's (ADR-008).
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "That manager also manages a venue you don't"
        )

    user.role = payload.role
    if payload.role != UserRole.VENUE_MANAGER:
        # A demoted manager keeps no venue assignment to silently regain
        # if promoted again later — an admin assigns venues afresh.
        for assignment in assignments:
            db.delete(assignment)
    db.commit()
    db.refresh(user)

    active_count = (
        db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.user_id == user.id)
            .where(Reservation.status.in_(ACTIVE_RESERVATION_STATUSES))
        )
        or 0
    )
    no_show_count = (
        db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.user_id == user.id)
            .where(Reservation.status == ReservationStatus.NO_SHOW)
        )
        or 0
    )

    return UserAdminOut(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        avatar_url=user.avatar_url,
        created_at=user.created_at,
        active_reservation_count=active_count,
        no_show_count=no_show_count,
    )


@router.get("/reservations/export.csv")
def export_reservations_csv(
    status: ReservationStatus | None = Query(default=None),
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> StreamingResponse:
    """Download the caller's venues' reservations as a CSV file.

    Requires a venue manager or admin (403 otherwise). Rows are scoped to the
    venues the caller manages (ADR-008), newest start first, optionally limited
    to one `status` so the file matches the filter shown in the admin UI.
    Columns: id, court, sport, booked_by, email, start_time, end_time, status,
    created_at (times as ISO 8601). A text cell starting with = + - @, a tab or
    a carriage return gets a leading apostrophe so a spreadsheet won't run it
    as a formula (OWASP CSV injection). Served as an attachment named
    `reservations.csv`.
    """
    # Matches whatever the manager currently has filtered in the UI (see
    # ReservationsTab) rather than always exporting every status — an
    # export used to silently ignore the on-screen filter entirely.
    stmt = (
        select(Reservation)
        .where(managed_courts_filter(db, manager, Reservation.court_id))
        .order_by(Reservation.start_time.desc())
    )
    if status is not None:
        stmt = stmt.where(Reservation.status == status)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "court",
            "sport",
            "booked_by",
            "email",
            "start_time",
            "end_time",
            "status",
            "created_at",
        ]
    )
    for r in db.scalars(stmt):
        writer.writerow(
            _csv_safe(cell)
            for cell in [
                r.id,
                r.court.name,
                r.court.sport_type.value,
                r.user.name,
                r.user.email,
                r.start_time.isoformat(),
                r.end_time.isoformat(),
                r.status.value,
                r.created_at.isoformat(),
            ]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=reservations.csv"},
    )


@router.get("/courts/{court_id}/utilization", response_model=CourtUtilization)
def get_court_utilization(
    court_id: uuid.UUID,
    days: int = Query(default=30, ge=1, le=180),
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> CourtUtilization:
    """Return a weekday × hour occupancy grid for one court over the last `days` days.

    Feeds the admin heatmap, so managers can spot dead and busy hours. Only a
    manager of the court's venue or an admin (403 otherwise; 404 for an unknown
    court).

    For each venue-local (weekday, hour) cell, `possible_count` is how many
    times that hour was open in the window, from the venue's opening hours
    (ADR-009), and `booked_count` how many reservations occupied it — real
    bookings (`REAL_BOOKING_STATUSES`, the same set the dashboard's busiest
    hours use) that started within the window and before now, each counted in
    every venue-local hour its [start, end) interval touches, so a 90-minute
    booking or one starting at :30 counts in two hours. The grid spans the
    earliest opening to the latest closing across the week, so a cell where the
    venue is closed has `possible_count` 0.
    """
    court = db.get(Court, court_id)
    if court is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Court not found")
    require_court_manager(db, manager, court)

    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)

    # Each weekday's hours come from the venue (ADR-009); the grid spans the
    # earliest opening to the latest closing so it stays rectangular, and an
    # hour the venue is closed simply has no possible slots.
    weekly = opening_hours.weekly_hours(db, court.venue_id)
    open_hours = {
        weekday: range(opens // 60, -(-closes // 60))
        for weekday, (opens, closes) in weekly.items()
    }
    grid_hours = (
        range(
            min(r.start for r in open_hours.values()),
            max(r.stop for r in open_hours.values()),
        )
        if open_hours
        else range(0)
    )

    possible_count: Counter[tuple[int, int]] = Counter()
    day = since
    while day < now:
        weekday = day.astimezone(VENUE_TZ).weekday()
        for hour in open_hours.get(weekday, ()):
            possible_count[(weekday, hour)] += 1
        day += timedelta(days=1)

    stmt = (
        select(Reservation)
        .where(Reservation.court_id == court_id)
        .where(Reservation.status.in_(REAL_BOOKING_STATUSES))
        .where(Reservation.start_time >= since)
        .where(Reservation.start_time < now)
    )
    booked_count: Counter[tuple[int, int]] = Counter()
    for reservation in db.scalars(stmt):
        # Step hour by hour in UTC from the top of the starting hour, so a
        # partial first or last hour still counts and a DST change can't
        # skip or repeat one (the venue's UTC offsets are whole hours, so a
        # UTC hour boundary is a local one); label each hour in venue time
        # (pitfall #1).
        hour_start = reservation.start_time.astimezone(timezone.utc).replace(
            minute=0, second=0, microsecond=0
        )
        while hour_start < reservation.end_time:
            local = hour_start.astimezone(VENUE_TZ)
            booked_count[(local.weekday(), local.hour)] += 1
            hour_start += timedelta(hours=1)

    cells = [
        CourtUtilizationCell(
            day_of_week=weekday,
            hour=hour,
            booked_count=booked_count.get((weekday, hour), 0),
            possible_count=possible_count.get((weekday, hour), 0),
        )
        for weekday in range(7)
        for hour in grid_hours
    ]
    return CourtUtilization(court_id=court.id, days_analyzed=days, cells=cells)


@router.get("/audit-log", response_model=list[AuditLogOut])
def list_audit_log(
    entity_type: str | None = Query(
        default=None, max_length=50, description="Table name, e.g. courts"
    ),
    entity_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    action: AuditAction | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> list[AuditLog]:
    """List audit-log entries, newest first (ADR-007).

    Admin-only (403 otherwise): the log spans every venue and every user's
    account changes. Filter by table name (`entity_type`, e.g. `courts`), entity
    id, acting user or action (CREATE/UPDATE/DELETE); paginated by
    `limit`/`offset`. Each entry carries the acting user, the request id, and
    the changed fields.
    """
    stmt = select(AuditLog).options(selectinload(AuditLog.actor))
    if entity_type is not None:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if actor_id is not None:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if action is not None:
        stmt = stmt.where(AuditLog.action == action)
    stmt = (
        stmt.order_by(AuditLog.created_at.desc(), AuditLog.id)
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(stmt))
