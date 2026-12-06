"""Facility blocks: a venue manager closing a court for an interval (BR-08).

A block makes the court unavailable to new bookings and availability
checks, and creating one cancels every overlapping reservation in a blocking
state. Blocks can repeat weekly as a series sharing a `series_id`.
"""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from reservations.deps import get_current_manager, get_db
from reservations.lifecycle import transition
from reservations.models import (
    ACTIVE_RESERVATION_STATUSES,
    Court,
    FacilityBlock,
    NotificationType,
    Reservation,
    ReservationStatus,
    User,
)
from reservations.notifications import notify
from reservations.schemas.facility_block import FacilityBlockCreate, FacilityBlockOut
from reservations.schemas.reservation import VENUE_TZ
from reservations.venue_access import managed_venue_ids, require_court_manager

router = APIRouter(prefix="/facility-blocks", tags=["facility-blocks"])


@router.get("", response_model=list[FacilityBlockOut])
def list_facility_blocks(
    court_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[FacilityBlock]:
    """List facility blocks in start-time order, optionally for one court.

    Public (no authentication), like availability; includes past blocks and
    blocks on inactive courts.
    """
    stmt = select(FacilityBlock).order_by(FacilityBlock.start_time)
    if court_id is not None:
        stmt = stmt.where(FacilityBlock.court_id == court_id)
    return list(db.scalars(stmt))


def _create_one_block(
    db: Session,
    court: Court,
    start_time: datetime,
    end_time: datetime,
    reason: str,
    manager: User,
    series_id: uuid.UUID | None,
) -> FacilityBlock:
    """Add one facility block and cancel the reservations it overlaps.

    Every reservation on the court in a blocking state (BR-02) that overlaps
    `[start_time, end_time)` (BR-01) is locked with `SELECT ... FOR UPDATE`,
    moved to CANCELLED through the lifecycle with the block's reason as the
    note, and its owner gets a FACILITY_UNAVAILABLE notification. Unlike a
    player's cancel, nobody on the waitlist is offered the slot — the court
    genuinely isn't available. Does not commit; the caller does.
    """
    block = FacilityBlock(
        court_id=court.id,
        start_time=start_time,
        end_time=end_time,
        reason=reason,
        created_by_id=manager.id,
        series_id=series_id,
    )
    db.add(block)

    # Cancel anything that now overlaps the block — no waitlist offer here,
    # the court genuinely isn't available.
    stmt = (
        select(Reservation)
        .where(Reservation.court_id == court.id)
        .where(Reservation.status.in_(ACTIVE_RESERVATION_STATUSES))
        .where(Reservation.start_time < end_time)
        .where(Reservation.end_time > start_time)
        .with_for_update()
    )
    for reservation in db.scalars(stmt):
        transition(
            db,
            reservation,
            ReservationStatus.CANCELLED,
            actor_id=manager.id,
            note=f"Court blocked: {reason}",
        )
        notify(
            db,
            reservation.user_id,
            NotificationType.FACILITY_UNAVAILABLE,
            "Reservation cancelled — court unavailable",
            f"{court.name} is unavailable ({reason}), so your reservation was cancelled.",
        )

    return block


@router.post("", response_model=FacilityBlockOut, status_code=status.HTTP_201_CREATED)
def create_facility_block(
    payload: FacilityBlockCreate,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> FacilityBlock:
    """Close a court for an interval, optionally every week (BR-08).

    Only a manager of the court's venue or an admin (403 otherwise; 404 for an
    unknown court). With `weeks` set, that many weekly occurrences are created
    under one shared `series_id`, each at the same venue-local wall-clock time
    as the first (so a series keeps its local time across a DST change).
    Every occurrence cancels the reservations it overlaps and notifies their
    owners. All occurrences commit together; the response is only the first
    one.
    """
    court = db.get(Court, payload.court_id)
    if court is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Court not found")
    require_court_manager(db, manager, court)

    # A recurring request always gets its own series_id, even though this
    # endpoint still only returns the first occurrence — the admin UI
    # refetches the full list, so every occurrence (including this one)
    # shows up there.
    series_id = uuid.uuid4() if payload.weeks else None
    # Weeks are added on the venue's wall clock, not to the UTC instant, or a
    # series crossing a DST change would drift by an hour (pitfall #1).
    local_start = payload.start_time.astimezone(VENUE_TZ)
    local_end = payload.end_time.astimezone(VENUE_TZ)

    first_block: FacilityBlock | None = None
    for week in range(payload.weeks or 1):
        start_time = (local_start + timedelta(weeks=week)).astimezone(timezone.utc)
        end_time = (local_end + timedelta(weeks=week)).astimezone(timezone.utc)
        block = _create_one_block(
            db, court, start_time, end_time, payload.reason, manager, series_id
        )
        if first_block is None:
            first_block = block

    db.commit()
    db.refresh(first_block)
    return first_block


@router.delete("/series/{series_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_facility_block_series(
    series_id: uuid.UUID,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> None:
    """Delete every occurrence of a recurring facility block.

    Only a manager of the venue of every court in the series, or an admin
    (403 otherwise); 404 if no block has that `series_id`. Reservations already
    cancelled by the blocks stay cancelled.
    """
    blocks = list(
        db.scalars(select(FacilityBlock).where(FacilityBlock.series_id == series_id))
    )
    if not blocks:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Facility block series not found"
        )
    venues = managed_venue_ids(db, manager)
    if venues is not None and any(b.court.venue_id not in venues for b in blocks):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't manage this venue")
    for block in blocks:
        db.delete(block)
    db.commit()


@router.delete("/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_facility_block(
    block_id: uuid.UUID,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> None:
    """Delete one facility block, reopening the court for that interval.

    Only a manager of the court's venue or an admin (403 otherwise; 404 if
    unknown). Reservations the block already cancelled stay cancelled.
    """
    block = db.get(FacilityBlock, block_id)
    if block is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Facility block not found")
    require_court_manager(db, manager, block.court)
    db.delete(block)
    db.commit()
