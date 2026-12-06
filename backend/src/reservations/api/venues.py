"""Venues and their manager assignments (ADR-008).

Creating a venue and (un)assigning managers is admin-only; a venue's own
managers may edit its details and see who else manages it."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from reservations import opening_hours
from reservations.deps import (
    get_current_admin,
    get_current_manager,
    get_db,
    get_optional_user,
)
from reservations.models import (
    Court,
    User,
    UserRole,
    Venue,
    VenueManager,
    VenueOpeningHours,
)
from reservations.schemas.time_of_day import minute_label, to_minute
from reservations.schemas.venue import (
    OpeningHoursDay,
    OpeningHoursUpdate,
    VenueCreate,
    VenueManagerOut,
    VenueOut,
    VenueUpdate,
)
from reservations.venue_access import managed_venue_ids, require_venue_manager

router = APIRouter(prefix="/venues", tags=["venues"])


def _get_venue(db: Session, venue_id: uuid.UUID) -> Venue:
    """Load a venue by id (active or not), or raise 404 if it doesn't exist."""
    venue = db.get(Venue, venue_id)
    if venue is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venue not found")
    return venue


def _with_court_counts(db: Session, venues: list[Venue]) -> list[VenueOut]:
    """Serialize venues as `VenueOut`, filling in `court_count`.

    Counts only active courts, in one grouped query for the whole list rather
    than one query per venue; a venue with no active court gets 0.
    """
    counts = dict(
        db.execute(
            select(Court.venue_id, func.count())
            .where(Court.venue_id.in_([v.id for v in venues]))
            .where(Court.active.is_(True))
            .group_by(Court.venue_id)
        ).all()
    )
    return [
        VenueOut.model_validate(v).model_copy(
            update={"court_count": counts.get(v.id, 0)}
        )
        for v in venues
    ]


def _managers(db: Session, venue_id: uuid.UUID) -> list[VenueManager]:
    """The venue's manager assignments, oldest first.

    Each assignment's `User` is eager-loaded, as `VenueManagerOut` nests it.
    """
    stmt = (
        select(VenueManager)
        .options(selectinload(VenueManager.user))
        .where(VenueManager.venue_id == venue_id)
        .order_by(VenueManager.created_at)
    )
    return list(db.scalars(stmt))


@router.get("", response_model=list[VenueOut])
def list_venues(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> list[VenueOut]:
    """List venues by name, each with its number of active courts.

    Public: anonymous callers and players see active venues only.
    `include_inactive=true` also returns deactivated venues and is admin-only —
    anyone else gets 403.
    """
    if include_inactive and (
        current_user is None or current_user.role != UserRole.ADMIN
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    stmt = select(Venue).order_by(Venue.name)
    if not include_inactive:
        stmt = stmt.where(Venue.active.is_(True))
    return _with_court_counts(db, list(db.scalars(stmt)))


@router.get("/mine", response_model=list[VenueOut])
def list_my_venues(
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> list[VenueOut]:
    """List the venues the caller manages (ADR-008) — every venue for an admin.

    Unlike `GET /venues`, includes inactive venues the caller manages.
    Requires a venue manager or admin (403 otherwise).
    """
    venues = managed_venue_ids(db, manager)
    stmt = select(Venue).order_by(Venue.name)
    if venues is not None:
        stmt = stmt.where(Venue.id.in_(venues))
    return _with_court_counts(db, list(db.scalars(stmt)))


@router.get("/{venue_id}", response_model=VenueOut)
def get_venue(venue_id: uuid.UUID, db: Session = Depends(get_db)) -> VenueOut:
    """Return one venue with its active-court count.

    Public, and does not filter on `active`: a deactivated venue is still
    returned. 404 if the id doesn't exist.
    """
    return _with_court_counts(db, [_get_venue(db, venue_id)])[0]


@router.post("", response_model=VenueOut, status_code=status.HTTP_201_CREATED)
def create_venue(
    payload: VenueCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> VenueOut:
    """Create a venue (admin only, ADR-008).

    The venue starts with default opening hours of 07:00–22:00 on every weekday
    (ADR-009) until its managers set real ones via
    `PUT /venues/{id}/opening-hours`. Venue names are unique: 409 if the name is
    taken. 403 for a non-admin.
    """
    if db.scalar(select(Venue.id).where(Venue.name == payload.name)) is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A venue with that name already exists"
        )
    venue = Venue(**payload.model_dump())
    db.add(venue)
    db.flush()
    # Open 07:00–22:00 every day until its managers set real hours.
    opening_hours.add_default_hours(db, venue)
    db.commit()
    db.refresh(venue)
    return _with_court_counts(db, [venue])[0]


@router.patch("/{venue_id}", response_model=VenueOut)
def update_venue(
    venue_id: uuid.UUID,
    payload: VenueUpdate,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> VenueOut:
    """Partially update a venue's name, address, description or `active` flag.

    Only a manager of this venue or an admin (403 otherwise; 404 for an unknown
    venue). Only fields present in the body change. Renaming to a name another
    venue already has is 409.
    """
    venue = _get_venue(db, venue_id)
    require_venue_manager(db, manager, venue.id)
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] != venue.name:
        if db.scalar(select(Venue.id).where(Venue.name == changes["name"])) is not None:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "A venue with that name already exists"
            )
    for field, value in changes.items():
        setattr(venue, field, value)
    db.commit()
    db.refresh(venue)
    return _with_court_counts(db, [venue])[0]


@router.get("/{venue_id}/managers", response_model=list[VenueManagerOut])
def list_venue_managers(
    venue_id: uuid.UUID,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> list[VenueManager]:
    """List who manages this venue, oldest assignment first.

    Visible to the venue's own managers and to admins (403 otherwise; 404 for
    an unknown venue).
    """
    venue = _get_venue(db, venue_id)
    require_venue_manager(db, manager, venue.id)
    return _managers(db, venue.id)


@router.put("/{venue_id}/managers/{user_id}", response_model=list[VenueManagerOut])
def assign_venue_manager(
    venue_id: uuid.UUID,
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> list[VenueManager]:
    """Assign a venue manager to a venue (admin only, ADR-008). Idempotent.

    The user must already hold the VENUE_MANAGER role (granted through
    `PATCH /admin/users/{id}/role`) — assigning doesn't promote, so any other
    role is 409. 404 for an unknown venue or user. Returns the venue's full
    manager list after the change.
    """
    venue = _get_venue(db, venue_id)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.role != UserRole.VENUE_MANAGER:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Only a venue manager can be assigned to a venue"
        )
    existing = db.scalar(
        select(VenueManager)
        .where(VenueManager.venue_id == venue.id)
        .where(VenueManager.user_id == user.id)
    )
    if existing is None:
        db.add(VenueManager(venue_id=venue.id, user_id=user.id))
        db.commit()
    return _managers(db, venue.id)


@router.delete("/{venue_id}/managers/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def unassign_venue_manager(
    venue_id: uuid.UUID,
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> None:
    """Remove a manager's assignment to a venue (admin only).

    The user keeps the VENUE_MANAGER role — only the link to this venue is
    deleted. 404 if that user isn't assigned to this venue.
    """
    assignment = db.scalar(
        select(VenueManager)
        .where(VenueManager.venue_id == venue_id)
        .where(VenueManager.user_id == user_id)
    )
    if assignment is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "That user doesn't manage this venue"
        )
    db.delete(assignment)
    db.commit()


def _opening_hours_out(db: Session, venue_id: uuid.UUID) -> list[OpeningHoursDay]:
    """The venue's open weekdays as `OpeningHoursDay` rows, Monday first.

    Stored minutes are rendered back as venue-local "HH:MM" labels.
    """
    return [
        OpeningHoursDay(
            weekday=weekday,
            opens_at=minute_label(opens),
            closes_at=minute_label(closes),
        )
        for weekday, (opens, closes) in sorted(
            opening_hours.weekly_hours(db, venue_id).items()
        )
    ]


@router.get("/{venue_id}/opening-hours", response_model=list[OpeningHoursDay])
def get_opening_hours(
    venue_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[OpeningHoursDay]:
    """Return the venue's weekly opening hours (ADR-009, BR-04).

    Public. Only open weekdays are listed; a weekday not in the list is closed.
    Times are venue-local (Europe/Prague) "HH:MM". 404 for an unknown venue.
    """
    venue = _get_venue(db, venue_id)
    return _opening_hours_out(db, venue.id)


@router.put("/{venue_id}/opening-hours", response_model=list[OpeningHoursDay])
def replace_opening_hours(
    venue_id: uuid.UUID,
    payload: OpeningHoursUpdate,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> list[OpeningHoursDay]:
    """Replace the venue's whole weekly opening hours (ADR-009, BR-04).

    Only a manager of this venue or an admin (403 otherwise; 404 for an
    unknown venue). A weekday left out of `days` becomes closed. Rows are
    updated in place rather than deleted and recreated, so the audit log
    (ADR-007) records only the days that actually changed.

    Applies to bookings made from now on — existing reservations outside the
    new hours are kept, the same grandfathering as a court switched to
    approval-required (D-19).
    """
    venue = _get_venue(db, venue_id)
    require_venue_manager(db, manager, venue.id)
    # Change rows in place rather than delete-and-recreate, so the audit log
    # records only the days that actually changed (ADR-007).
    existing = {
        row.weekday: row
        for row in db.scalars(
            select(VenueOpeningHours).where(VenueOpeningHours.venue_id == venue.id)
        )
    }
    wanted = {day.weekday: day for day in payload.days}
    for weekday, row in existing.items():
        if weekday not in wanted:
            db.delete(row)
    for weekday, day in wanted.items():
        row = existing.get(weekday)
        if row is None:
            row = VenueOpeningHours(venue_id=venue.id, weekday=weekday)
            db.add(row)
        row.opens_minute = to_minute(day.opens_at)
        row.closes_minute = to_minute(day.closes_at)
    db.commit()
    return _opening_hours_out(db, venue.id)
