"""Waitlist for a taken slot: join, list, accept an offer, cancel.

A player waits for one exact court + start + end. When that slot frees up
(cancel, rejection, expiry) `waitlist_service.offer_next` offers it to the
earliest WAITING entry for a limited time; accepting books it through the
same lifecycle as a normal booking (BR-07 limits, BR-09 transitions, BR-11
approval).
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from reservations import approval_service, rules
from reservations.booking_validation import (
    check_active_reservation_limit,
    check_facility_available,
    check_no_show_penalty,
    check_within_booking_window,
    check_within_opening_hours,
)
from reservations.deps import get_current_user, get_db
from reservations.lifecycle import transition
from reservations.models import (
    ACTIVE_RESERVATION_STATUSES,
    Court,
    NotificationType,
    Reservation,
    ReservationEvent,
    ReservationEventType,
    ReservationStatus,
    User,
    WaitlistEntry,
    WaitlistStatus,
)
from reservations.notifications import notify
from reservations.pricing import quote
from reservations.schemas.reservation import ReservationOut
from reservations.schemas.waitlist import WaitlistEntryOut, WaitlistJoin
from reservations.waitlist_service import offer_next

router = APIRouter(prefix="/waitlist", tags=["waitlist"])


def _get_active_court(db: Session, court_id: uuid.UUID) -> Court:
    """Load a bookable court; 404 if it doesn't exist or is inactive."""
    court = db.get(Court, court_id)
    if court is None or not court.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Court not found")
    return court


def _get_owned_entry(
    db: Session, current_user: User, entry_id: uuid.UUID
) -> WaitlistEntry:
    """Load a waitlist entry belonging to the caller.

    Raises 404 if it doesn't exist, 403 if it belongs to someone else.
    """
    entry = db.get(WaitlistEntry, entry_id)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Waitlist entry not found")
    if entry.user_id != current_user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your waitlist entry")
    return entry


@router.post("", response_model=WaitlistEntryOut, status_code=status.HTTP_201_CREATED)
def join_waitlist(
    payload: WaitlistJoin,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WaitlistEntry:
    """Join the waitlist for a slot that is currently taken.

    Requires authentication. The slot is matched exactly: a reservation in a
    blocking state (BR-02) must exist with this court, start and end, otherwise
    the slot is free and the request is 400 ("book it directly"). 404 for an
    unknown or inactive court; 409 if the caller already has a WAITING or
    OFFERED entry for the same slot. Creates a WAITING entry and sends the
    caller a WAITLIST_JOINED notification.
    """
    court = _get_active_court(db, payload.court_id)

    taken = db.scalar(
        select(Reservation)
        .where(Reservation.court_id == court.id)
        .where(Reservation.start_time == payload.start_time)
        .where(Reservation.end_time == payload.end_time)
        .where(Reservation.status.in_(ACTIVE_RESERVATION_STATUSES))
    )
    if taken is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "This slot is available — book it directly instead of waitlisting",
        )

    existing = db.scalar(
        select(WaitlistEntry)
        .where(WaitlistEntry.court_id == court.id)
        .where(WaitlistEntry.user_id == current_user.id)
        .where(WaitlistEntry.start_time == payload.start_time)
        .where(WaitlistEntry.end_time == payload.end_time)
        .where(
            WaitlistEntry.status.in_([WaitlistStatus.WAITING, WaitlistStatus.OFFERED])
        )
    )
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You're already on the waitlist for this slot"
        )

    entry = WaitlistEntry(
        court_id=court.id,
        user_id=current_user.id,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )
    db.add(entry)
    notify(
        db,
        current_user.id,
        NotificationType.WAITLIST_JOINED,
        "Joined the waitlist",
        f"We'll notify you if {court.name} frees up for that time.",
    )
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/mine", response_model=list[WaitlistEntryOut])
def list_my_waitlist(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[WaitlistEntry]:
    """List the caller's waitlist entries in every status, newest first."""
    stmt = (
        select(WaitlistEntry)
        .where(WaitlistEntry.user_id == current_user.id)
        .order_by(WaitlistEntry.created_at.desc())
    )
    return list(db.scalars(stmt))


@router.post("/{entry_id}/accept", response_model=ReservationOut)
def accept_waitlist_offer(
    entry_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reservation:
    """Accept a waitlist offer, booking the offered slot for the caller.

    Only the entry's owner (403 otherwise; 404 if unknown). The entry must be
    OFFERED and its offer not yet expired (409 otherwise). Accepting is booking,
    so the same checks as Create apply in the same order: the booking window
    (BR-05, 409 — e.g. the slot has started or is inside the lead time), the
    venue's opening hours (BR-04, 422), facility blocks added since the offer
    (BR-08, 409), the active-reservation limit and the no-show pause (BR-07,
    409). A refusal leaves the offer OFFERED.

    The new reservation is created as a PENDING hold priced at today's rates
    (ADR-009) and then moved through the lifecycle like a Confirm: to
    PENDING_APPROVAL on an approval-required court (BR-11 — managers are asked
    to decide), otherwise to CONFIRMED with a confirmation notification. If
    someone booked the slot directly in the meantime, the exclusion constraint
    (ADR-001) rejects the insert and the answer is 409 with nothing changed.
    On success the entry becomes ACCEPTED and a CREATED event is recorded.
    """
    entry = _get_owned_entry(db, current_user, entry_id)
    if entry.status != WaitlistStatus.OFFERED:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This waitlist entry has no active offer"
        )
    if entry.offer_expires_at is not None and entry.offer_expires_at < datetime.now(
        timezone.utc
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "This offer has expired")
    # Accepting is booking: the same slot and per-player checks as Create
    # Reservation, in the same order. A refusal leaves the offer OFFERED, so
    # freeing up a slot in time still works.
    check_within_booking_window(entry.start_time)
    check_within_opening_hours(db, entry.court, entry.start_time, entry.end_time)
    check_facility_available(db, entry.court_id, entry.start_time, entry.end_time)
    check_active_reservation_limit(db, current_user)
    check_no_show_penalty(db, current_user)

    # The new row starts as a hold (PENDING) like any booking, so its way to
    # CONFIRMED / PENDING_APPROVAL goes through the Lifecycle and its guards
    # (BR-06 court active, BR-11 approval) exactly as Confirm's does. The row
    # is uncommitted, so no other transaction can see it, let alone lock it.
    reservation = Reservation(
        court_id=entry.court_id,
        user_id=current_user.id,
        start_time=entry.start_time,
        end_time=entry.end_time,
        status=ReservationStatus.PENDING,
        hold_expires_at=datetime.now(timezone.utc) + rules.HOLD_DURATION,
        price_total=quote(db, entry.court, entry.start_time, entry.end_time),
    )
    db.add(reservation)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That slot was just taken"
        ) from exc

    entry.status = WaitlistStatus.ACCEPTED
    db.add(
        ReservationEvent(
            reservation_id=reservation.id,
            event_type=ReservationEventType.CREATED,
            actor_id=current_user.id,
            note="Booked from a waitlist offer",
        )
    )
    if entry.court.requires_approval:
        # BR-11: on an approval-required court an accepted offer is a request, not a booking.
        approval_service.submit_for_approval(db, reservation, actor_id=current_user.id)
    else:
        transition(
            db, reservation, ReservationStatus.CONFIRMED, actor_id=current_user.id
        )
        notify(
            db,
            current_user.id,
            NotificationType.RESERVATION_CONFIRMED,
            "Waitlist slot booked",
            f"You're confirmed for {entry.court.name}.",
        )
    db.commit()
    db.refresh(reservation)
    return reservation


@router.post("/{entry_id}/cancel", response_model=WaitlistEntryOut)
def cancel_waitlist_entry(
    entry_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WaitlistEntry:
    """Leave the waitlist for a slot.

    Only the entry's owner (403 otherwise; 404 if unknown). An entry already
    ACCEPTED, CANCELLED or EXPIRED is 409. If the entry held a live offer, the
    slot is offered straight to the next WAITING player
    (`waitlist_service.offer_next`).
    """
    entry = _get_owned_entry(db, current_user, entry_id)
    if entry.status in (
        WaitlistStatus.ACCEPTED,
        WaitlistStatus.CANCELLED,
        WaitlistStatus.EXPIRED,
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Waitlist entry is already {entry.status.lower()}",
        )

    was_offered = entry.status == WaitlistStatus.OFFERED
    court_id, start_time, end_time = entry.court_id, entry.start_time, entry.end_time
    entry.status = WaitlistStatus.CANCELLED

    if was_offered:
        offer_next(db, court_id, start_time, end_time)

    db.commit()
    db.refresh(entry)
    return entry
