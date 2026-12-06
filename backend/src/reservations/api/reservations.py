"""HTTP API for reservations: `/reservations/...`.

Covers the reservation lifecycle operations of the specification (OP-01
Create, OP-03 Confirm, OP-04 Cancel, OP-05 Approve, OP-06 Reject) plus the
product features built around a booking: recurring series, check-in,
rescheduling, guests, "open game" join requests, calendar (.ics) export
and the cost-split calculator. Business rules are enforced here through
`booking_validation`, `lifecycle` and the database itself (the
`no_overlapping_active_reservations` exclusion constraint, ADR-001); every
state change goes through `lifecycle.transition` under a row lock (REQ-07).
"""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from reservations import achievements, approval_service, payments, rules
from reservations.activity import emit_activity
from reservations.booking_validation import (
    check_active_reservation_limit,
    check_facility_available,
    check_no_show_penalty,
    check_within_booking_window,
    check_within_opening_hours,
)
from reservations.calendar_export import build_calendar_feed_ics, build_single_event_ics
from reservations.deps import get_current_manager, get_current_user, get_db
from reservations.lifecycle import (
    Rejection,
    TransitionRejected,
    check_cancellable,
    transition,
)
from reservations.models import (
    ACTIVE_RESERVATION_STATUSES,
    Court,
    JoinRequest,
    JoinRequestStatus,
    NotificationType,
    Reservation,
    ReservationEvent,
    ReservationEventType,
    ReservationGuest,
    ReservationSeries,
    ReservationStatus,
    User,
)
from reservations.notifications import notify
from reservations.pricing import quote
from reservations.schemas.auth import UserOut
from reservations.schemas.join_request import (
    JoinRequestCreate,
    JoinRequestOut,
    JoinRequestReservationOut,
)
from reservations.schemas.reservation import (
    OpenGameOut,
    ReservationAdminOut,
    ReservationCreate,
    ReservationEventOut,
    ReservationOpenUpdate,
    ReservationOut,
    ReservationReschedule,
    ReservationSeriesCreate,
    ReservationSeriesOut,
    ReservationSplit,
    ReservationSplitParticipant,
    VENUE_TZ,
)
from reservations.schemas.reservation_guest import GuestInvite, ReservationGuestOut
from reservations.schemas.stats import TeammateOut
from reservations.venue_access import (
    managed_courts_filter,
    manages_venue,
    require_court_manager,
)
from reservations.waitlist_service import offer_next

router = APIRouter(prefix="/reservations", tags=["reservations"])


def _attach_payment_status(
    db: Session, reservations: list[Reservation]
) -> list[Reservation]:
    """Same transient-attribute pattern as `_attach_guests`: one query for
    the whole list (ADR-010)."""
    by_reservation = payments.latest_status_by_reservation(
        db, [r.id for r in reservations]
    )
    for reservation in reservations:
        reservation.payment_status = by_reservation.get(reservation.id)
    return reservations


def _attach_guests(db: Session, reservations: list[Reservation]) -> list[Reservation]:
    """Bulk-query-then-transient-attribute pattern (same as reviews.py's
    `_attach_images`) — one query for the whole admin list, not one per
    reservation."""
    if not reservations:
        return reservations
    reservation_ids = [r.id for r in reservations]
    stmt = (
        select(ReservationGuest)
        .where(ReservationGuest.reservation_id.in_(reservation_ids))
        .order_by(ReservationGuest.created_at)
    )
    by_reservation: dict[uuid.UUID, list[ReservationGuest]] = {}
    for guest in db.scalars(stmt):
        by_reservation.setdefault(guest.reservation_id, []).append(guest)
    for reservation in reservations:
        reservation.guests = by_reservation.get(reservation.id, [])
    return reservations


def _guest_count(db: Session, reservation_id: uuid.UUID) -> int:
    """Number of guests currently on a reservation (one COUNT query); used for the `MAX_GUESTS_PER_RESERVATION` cap."""
    return (
        db.scalar(
            select(func.count())
            .select_from(ReservationGuest)
            .where(ReservationGuest.reservation_id == reservation_id)
        )
        or 0
    )


def _get_court_or_404(db: Session, court_id: uuid.UUID) -> Court:
    """Load a court that can be booked.

    Raises:
        HTTPException: 404 if the court doesn't exist or is inactive — an
            inactive court is treated as absent for booking purposes.
    """
    court = db.get(Court, court_id)
    if court is None or not court.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Court not found")
    return court


@router.post("", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
def create_reservation(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reservation:
    """OP-01 Create — hold a court slot for the caller as a `PENDING` reservation.

    Any authenticated user. The slot shape (60/90/120 min, start on :00/:30,
    BR-04) is validated by the request schema (422); the handler then checks the
    booking window (BR-05, 409), the venue's opening hours (BR-04, 422),
    facility blocks (BR-08, 409), the active-reservation limit and the no-show
    pause (BR-07, 409). The hold expires `HOLD_MINUTES` after creation (BR-06)
    unless confirmed via `POST /reservations/{id}/confirm`; the price is quoted
    and frozen now (ADR-009).

    Overlap with another blocking reservation (BR-02) is rejected by the
    PostgreSQL exclusion constraint at flush time and returned as 409 with a
    hint to join the waitlist (REQ-02). On success writes a `CREATED` audit
    event and a "Slot held" notification, then commits. Returns 404 if the
    court doesn't exist or is inactive.
    """
    court = _get_court_or_404(db, payload.court_id)
    check_within_booking_window(payload.start_time)
    check_within_opening_hours(db, court, payload.start_time, payload.end_time)
    check_facility_available(db, court.id, payload.start_time, payload.end_time)
    check_active_reservation_limit(db, current_user)
    check_no_show_penalty(db, current_user)

    hold_expires_at = datetime.now(timezone.utc) + rules.HOLD_DURATION
    reservation = Reservation(
        court_id=court.id,
        user_id=current_user.id,
        start_time=payload.start_time,
        end_time=payload.end_time,
        status=ReservationStatus.PENDING,
        hold_expires_at=hold_expires_at,
        price_total=quote(db, court, payload.start_time, payload.end_time),
    )
    db.add(reservation)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This slot is currently held or booked by someone else — join the waitlist to be notified if it frees up.",
        ) from exc

    db.add(
        ReservationEvent(
            reservation_id=reservation.id,
            event_type=ReservationEventType.CREATED,
            actor_id=current_user.id,
        )
    )
    notify(
        db,
        current_user.id,
        NotificationType.RESERVATION_CREATED,
        "Slot held",
        f"{court.name} is held for you until {hold_expires_at.astimezone(VENUE_TZ).strftime('%H:%M')} "
        f"({rules.HOLD_MINUTES} min) — confirm it from your dashboard.",
    )
    db.commit()
    db.refresh(reservation)
    return reservation


@router.get("", response_model=list[ReservationOut])
def list_my_reservations(
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Reservation]:
    """List the caller's own reservations, newest start first, paginated with
    `limit`/`offset`; each item carries the status of its latest payment.
    """
    stmt = (
        select(Reservation)
        .where(Reservation.user_id == current_user.id)
        .order_by(Reservation.start_time.desc())
        .offset(offset)
        .limit(limit)
    )
    return _attach_payment_status(db, list(db.scalars(stmt)))


@router.get("/admin", response_model=list[ReservationAdminOut])
def list_all_reservations(
    status_filter: ReservationStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> list[Reservation]:
    """Manager view: reservations on the courts the caller manages (every court
    for an admin, ADR-008), newest start first, optionally filtered by
    `status`, paginated. Each item also carries its guests and latest payment
    status. 403 for a plain player.
    """
    stmt = (
        select(Reservation)
        .where(managed_courts_filter(db, manager, Reservation.court_id))
        .order_by(Reservation.start_time.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(Reservation.status == status_filter)
    stmt = stmt.offset(offset).limit(limit)
    return _attach_payment_status(db, _attach_guests(db, list(db.scalars(stmt))))


@router.get("/shared-with-me", response_model=list[ReservationOut])
def list_shared_reservations(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Reservation]:
    """Reservations on which the caller is a guest (invited or accepted via a join request), newest start first."""
    stmt = (
        select(Reservation)
        .join(ReservationGuest, ReservationGuest.reservation_id == Reservation.id)
        .where(ReservationGuest.user_id == current_user.id)
        .order_by(Reservation.start_time.desc())
    )
    return list(db.scalars(stmt))


@router.get("/open", response_model=list[OpenGameOut])
def list_open_games(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[OpenGameOut]:
    """ "Find a partner" browse — upcoming confirmed reservations the booker
    has opened up for other players to request a guest spot on."""
    already_on = select(ReservationGuest.reservation_id).where(
        ReservationGuest.user_id == current_user.id
    )
    stmt = (
        select(Reservation)
        .where(Reservation.open_to_join.is_(True))
        .where(Reservation.status == ReservationStatus.CONFIRMED)
        .where(Reservation.start_time > datetime.now(timezone.utc))
        .where(Reservation.user_id != current_user.id)
        .where(Reservation.id.notin_(already_on))
        .order_by(Reservation.start_time)
    )
    reservations = list(db.scalars(stmt))
    results: list[OpenGameOut] = []
    for reservation in reservations:
        spots_left = rules.MAX_GUESTS_PER_RESERVATION - _guest_count(db, reservation.id)
        if spots_left > 0:
            reservation.spots_left = (
                spots_left  # transient, read by OpenGameOut (from_attributes)
            )
            results.append(OpenGameOut.model_validate(reservation))
    return results


@router.get("/frequent-teammates", response_model=list[TeammateOut])
def list_frequent_teammates(
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TeammateOut]:
    """People who've shown up on the same reservation as you — either you
    invited them, or they invited you — ranked by how often, to power a
    quick-invite list."""
    as_host = (
        select(ReservationGuest.user_id.label("teammate_id"))
        .join(Reservation, Reservation.id == ReservationGuest.reservation_id)
        .where(Reservation.user_id == current_user.id)
    )
    as_guest = (
        select(Reservation.user_id.label("teammate_id"))
        .join(ReservationGuest, ReservationGuest.reservation_id == Reservation.id)
        .where(ReservationGuest.user_id == current_user.id)
    )
    union_stmt = as_host.union_all(as_guest).subquery()
    rows = db.execute(
        select(union_stmt.c.teammate_id, func.count())
        .group_by(union_stmt.c.teammate_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    teammates: list[TeammateOut] = []
    for teammate_id, count in rows:
        user = db.get(User, teammate_id)
        if user is not None:
            teammates.append(
                TeammateOut(user=UserOut.model_validate(user), games_together=count)
            )
    return teammates


@router.get("/join-requests/mine", response_model=list[JoinRequestReservationOut])
def list_my_join_requests(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[JoinRequest]:
    """The caller's own join requests to other players' open games, with their status, newest first."""
    stmt = (
        select(JoinRequest)
        .where(JoinRequest.user_id == current_user.id)
        .order_by(JoinRequest.created_at.desc())
    )
    return list(db.scalars(stmt))


@router.get("/calendar.ics")
def personal_calendar_feed(token: str, db: Session = Depends(get_db)) -> Response:
    """A stable, subscribable .ics feed URL — calendar apps can't send a
    Bearer header, so a long opaque token in the query string stands in for
    one (see POST /auth/me/calendar-token)."""
    user = db.scalar(select(User).where(User.calendar_token == token))
    if user is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Invalid or revoked calendar token"
        )

    stmt = (
        select(Reservation)
        .where(Reservation.user_id == user.id)
        .where(
            Reservation.status.in_(
                (*ACTIVE_RESERVATION_STATUSES, ReservationStatus.COMPLETED)
            )
        )
        .order_by(Reservation.start_time)
    )
    reservations = list(db.scalars(stmt))
    return Response(
        content=build_calendar_feed_ics(reservations), media_type="text/calendar"
    )


@router.post(
    "/series", response_model=ReservationSeriesOut, status_code=status.HTTP_201_CREATED
)
def create_reservation_series(
    payload: ReservationSeriesCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReservationSeriesOut:
    """Book the same weekly slot for `weeks` consecutive weeks as `PENDING` holds.

    Any authenticated user. The first occurrence is checked against the booking
    window (BR-05, 409) and opening hours (BR-04, 422) up front; the no-show
    pause and active limit (BR-07) reject the request outright (409) only if
    the caller is already blocked or at the cap.

    Every occurrence is at the same venue-local wall-clock time as the first
    (weeks are added in Europe/Prague, so a series keeps its local time across
    a DST change). Each week is then created in its own savepoint, so a week
    that falls outside opening hours, conflicts (facility block, overlap via
    the exclusion constraint) or would push the caller past the BR-07 active
    limit is skipped and reported in `failed_weeks` instead of failing the
    whole series. If no week could be
    booked the request fails with 409 and nothing is stored. Otherwise writes
    a `CREATED` event per occurrence, one summary notification, and commits.
    Every occurrence is a normal PENDING hold that must be confirmed
    individually. 404 if the court doesn't exist or is inactive.
    """
    court = _get_court_or_404(db, payload.court_id)
    check_within_booking_window(payload.start_time)
    # A first occurrence outside opening hours fails the whole request; later
    # occurrences are checked one by one in the loop below.
    check_within_opening_hours(db, court, payload.start_time, payload.end_time)
    check_no_show_penalty(db, current_user)
    check_active_reservation_limit(db, current_user)

    # A series can request many more weeks than a player is allowed to hold
    # active at once — check_active_reservation_limit above only rejects the
    # request outright if they're already at the cap. Track remaining
    # capacity through the loop too, so a series that would blow past the
    # cap partway through degrades to a partial booking (like a genuine
    # slot conflict) instead of silently bypassing the cap altogether.
    active_limit = rules.max_active_reservations(current_user.role)
    existing_active_count = (
        db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.user_id == current_user.id)
            .where(Reservation.status.in_(ACTIVE_RESERVATION_STATUSES))
        )
        or 0
    )

    series = ReservationSeries(
        court_id=court.id,
        user_id=current_user.id,
        first_start_time=payload.start_time,
        first_end_time=payload.end_time,
        weeks=payload.weeks,
    )
    db.add(series)
    db.flush()

    booked: list[Reservation] = []
    failed_weeks: list[int] = []
    # Weeks are added on the venue's wall clock, not to the UTC instant, or
    # occurrences after a DST change would drift by an hour (pitfall #1).
    local_start = payload.start_time.astimezone(VENUE_TZ)
    local_end = payload.end_time.astimezone(VENUE_TZ)

    for week in range(payload.weeks):
        start_time = (local_start + timedelta(weeks=week)).astimezone(timezone.utc)
        end_time = (local_end + timedelta(weeks=week)).astimezone(timezone.utc)

        if existing_active_count + len(booked) >= active_limit:
            failed_weeks.append(week + 1)
            continue

        # Each occurrence gets its own savepoint so one conflicting week
        # doesn't roll back the ones that already succeeded.
        savepoint = db.begin_nested()
        try:
            check_within_opening_hours(db, court, start_time, end_time)
            check_facility_available(db, court.id, start_time, end_time)
            reservation = Reservation(
                court_id=court.id,
                user_id=current_user.id,
                start_time=start_time,
                end_time=end_time,
                status=ReservationStatus.PENDING,
                hold_expires_at=datetime.now(timezone.utc) + rules.HOLD_DURATION,
                series_id=series.id,
                price_total=quote(db, court, start_time, end_time),
            )
            db.add(reservation)
            db.flush()
            db.add(
                ReservationEvent(
                    reservation_id=reservation.id,
                    event_type=ReservationEventType.CREATED,
                    actor_id=current_user.id,
                    note=f"Week {week + 1} of recurring series",
                )
            )
            savepoint.commit()
            booked.append(reservation)
        except (IntegrityError, HTTPException):
            savepoint.rollback()
            failed_weeks.append(week + 1)

    if not booked:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Every week in that series conflicted with an existing booking",
        )

    notify(
        db,
        current_user.id,
        NotificationType.RESERVATION_CREATED,
        "Recurring booking created",
        f"Booked {len(booked)} of {payload.weeks} weeks on {court.name}."
        + (f" {len(failed_weeks)} week(s) conflicted." if failed_weeks else ""),
    )
    db.commit()
    for reservation in booked:
        db.refresh(reservation)

    return ReservationSeriesOut(
        series_id=series.id,
        requested_occurrences=payload.weeks,
        booked=booked,
        failed_weeks=failed_weeks,
    )


def _get_owned_reservation(
    db: Session,
    current_user: User,
    reservation_id: uuid.UUID,
    *,
    lock: bool = False,
) -> Reservation:
    # lock=True takes a row lock (SELECT ... FOR UPDATE) so concurrent
    # state changes of the same reservation run one after the other and the
    # later one sees the earlier one's result (REQ-07) — without it, a late
    # Confirm could overwrite a just-committed Cancel.
    """Load a reservation the caller may act on: its owner, or a manager of the
    court's venue (an admin manages every venue).

    Args:
        lock: take a row lock (`SELECT ... FOR UPDATE`) — required before any
            state change so concurrent transitions on the same reservation are
            serialised (REQ-07, `lifecycle.transition`'s contract).

    Raises:
        HTTPException: 404 if the reservation doesn't exist, 403 if the caller
            is neither its owner nor a manager of its venue.
    """
    reservation = db.get(Reservation, reservation_id, with_for_update=lock)
    if reservation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reservation not found")
    if reservation.user_id != current_user.id and not manages_venue(
        db, current_user, reservation.court.venue_id
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your reservation")
    return reservation


@router.get("/{reservation_id}/history", response_model=list[ReservationEventOut])
def get_reservation_history(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ReservationEvent]:
    """Audit trail of one reservation: every recorded event (created, state
    transitions, time changes) in chronological order. Owner or a manager of
    the court's venue; 403 otherwise, 404 if the reservation doesn't exist.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    stmt = (
        select(ReservationEvent)
        .where(ReservationEvent.reservation_id == reservation.id)
        .order_by(ReservationEvent.created_at)
    )
    return list(db.scalars(stmt))


@router.post("/{reservation_id}/confirm", response_model=ReservationOut)
def confirm_reservation(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reservation:
    """OP-03 Confirm — the player's confirmation of a `PENDING` hold.

    Owner or a manager of the court's venue (403 otherwise, 404 if missing).
    On a normal court the reservation becomes `CONFIRMED` and the owner is
    notified. On an approval-required court (BR-11) Confirm is a submission:
    the reservation becomes `PENDING_APPROVAL` with an approval deadline
    (BR-12) and the venue's managers are notified instead.

    The row is locked first (REQ-07). The lifecycle guards return 409 when the
    hold has expired (BR-06), the court is inactive, or the reservation isn't
    `PENDING` (REQ-04). Commits on success.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id, lock=True)
    if (
        reservation.status == ReservationStatus.PENDING
        and reservation.court.requires_approval
    ):
        # BR-11: on this court Confirm is a submission; only Approve confirms.
        approval_service.submit_for_approval(db, reservation, actor_id=current_user.id)
    else:
        transition(
            db, reservation, ReservationStatus.CONFIRMED, actor_id=current_user.id
        )
        notify(
            db,
            reservation.user_id,
            NotificationType.RESERVATION_CONFIRMED,
            "Reservation confirmed",
            f"{reservation.court.name} is booked for you.",
        )
    try:
        db.commit()
    except IntegrityError as exc:
        # Not reachable by design (spec D-08: Confirm cannot fail on overlap,
        # because the PENDING hold already blocks the slot and the target
        # states block it too). Kept as a safety net so a future change to
        # the blocking set fails as a 409 instead of a 500.
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Slot was just taken by another reservation"
        ) from exc
    db.refresh(reservation)
    return reservation


@router.post("/{reservation_id}/approve", response_model=ReservationOut)
def approve_reservation(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> Reservation:
    """OP-05 Approve — a venue manager accepts a `PENDING_APPROVAL` request.

    Venue manager or admin only (403 for a player, and 403 for a manager of
    a different venue — BR-10); 404 if the reservation doesn't exist. The
    lifecycle returns 409 unless the reservation is `PENDING_APPROVAL`, its
    approval deadline hasn't passed (BR-12) and the court is active
    (REQ-08). The row is locked first (REQ-07). On success the reservation
    becomes `CONFIRMED` — the only way to get there on an approval-required
    court (BR-11) — the audit event is written and the player is notified.
    """
    reservation = _get_owned_reservation(db, manager, reservation_id, lock=True)
    # Owning the request isn't enough here: only a manager of its venue
    # decides (BR-10, v0.3).
    require_court_manager(db, manager, reservation.court)
    transition(
        db,
        reservation,
        ReservationStatus.CONFIRMED,
        actor_id=manager.id,
        note="Approved",
        approval_decision=True,
    )
    notify(
        db,
        reservation.user_id,
        NotificationType.RESERVATION_CONFIRMED,
        "Reservation approved",
        f"{reservation.court.name} is booked for you — the venue approved your request.",
    )
    db.commit()
    db.refresh(reservation)
    return reservation


@router.post("/{reservation_id}/reject", response_model=ReservationOut)
def reject_reservation(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    manager: User = Depends(get_current_manager),
) -> Reservation:
    """OP-06 Reject — a venue manager declines a `PENDING_APPROVAL` request; the slot is released.

    Venue manager or admin only (403 for a player, and 403 for a manager of
    a different venue — BR-10); 404 if the reservation doesn't exist. The
    lifecycle returns 409 unless the reservation is `PENDING_APPROVAL` and
    its approval deadline hasn't passed (REQ-09). The row is locked first
    (REQ-07). On success the reservation becomes `REJECTED`, any payment is
    queued for refund (ADR-010), the player is notified and the freed slot
    is offered to the first waitlisted player.
    """
    reservation = _get_owned_reservation(db, manager, reservation_id, lock=True)
    # Owning the request isn't enough here: only a manager of its venue
    # decides (BR-10, v0.3).
    require_court_manager(db, manager, reservation.court)
    court_id, start_time, end_time = (
        reservation.court_id,
        reservation.start_time,
        reservation.end_time,
    )
    transition(
        db,
        reservation,
        ReservationStatus.REJECTED,
        actor_id=manager.id,
        note="Rejected",
        approval_decision=True,
    )
    notify(
        db,
        reservation.user_id,
        NotificationType.RESERVATION_REJECTED,
        "Request rejected",
        f"The venue declined your {reservation.court.name} request.",
    )
    offer_next(db, court_id, start_time, end_time)
    db.commit()
    db.refresh(reservation)
    return reservation


@router.post("/{reservation_id}/check-in", response_model=ReservationOut)
def check_in_reservation(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reservation:
    # Locked like every other transition: a Cancel racing this check-in must
    # see its result, not overwrite it (REQ-07, lifecycle.transition's contract).
    """Mark a `CONFIRMED` reservation as `CHECKED_IN` (the player has arrived).

    Owner or a manager of the court's venue (403 otherwise, 404 if missing).
    409 from the lifecycle if the reservation isn't `CONFIRMED`. Locks the row
    first so a concurrent Cancel can't interleave (REQ-07); writes the audit
    event and commits.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id, lock=True)
    transition(db, reservation, ReservationStatus.CHECKED_IN, actor_id=current_user.id)
    db.commit()
    db.refresh(reservation)
    return reservation


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
def cancel_reservation(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reservation:
    """OP-04 Cancel — withdraw a `PENDING` hold, a `PENDING_APPROVAL` request or
    a `CONFIRMED` booking.

    Owner or a manager of the court's venue (403 otherwise, 404 if missing).
    BR-03 applies: only those three states and strictly before the start
    (409 otherwise); a player — but not a manager of the venue or an admin —
    can cancel a `CONFIRMED` booking only before `start − CANCEL_CUTOFF` (409
    after). The row is locked first (REQ-07). The transition writes an audit
    event and queues a refund of any payment (ADR-010); the owner is
    notified and the freed slot is offered to the first waitlisted player.
    Commits on success.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id, lock=True)
    # BR-03 item 4: the cancellation cutoff binds the player, not the venue.
    check_cancellable(
        reservation,
        by_manager=manages_venue(db, current_user, reservation.court.venue_id),
    )
    court_id, start_time, end_time = (
        reservation.court_id,
        reservation.start_time,
        reservation.end_time,
    )

    transition(db, reservation, ReservationStatus.CANCELLED, actor_id=current_user.id)
    notify(
        db,
        reservation.user_id,
        NotificationType.RESERVATION_CANCELLED,
        "Reservation cancelled",
        f"Your {reservation.court.name} reservation was cancelled.",
    )
    offer_next(db, court_id, start_time, end_time)
    db.commit()
    db.refresh(reservation)
    return reservation


_RESCHEDULE_REFUSALS: dict[Rejection, str] = {
    Rejection.ALREADY_STARTED: (
        "This reservation has already started and can no longer be moved"
    ),
    Rejection.CANCEL_CUTOFF_PASSED: (
        f"A confirmed reservation can be moved until {rules.CANCEL_CUTOFF_HOURS} hours"
        " before it starts — contact the venue to change it now"
    ),
}


@router.patch("/{reservation_id}/reschedule", response_model=ReservationOut)
def reschedule_reservation(
    reservation_id: uuid.UUID,
    payload: ReservationReschedule,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reservation:
    """Move a `PENDING` or `CONFIRMED` reservation to a different time on the
    same court.

    Owner or a manager of the court's venue (403 otherwise, 404 if missing).
    Returns 409 when the reservation is in any other state, when it is a
    `CONFIRMED` booking on an approval-required court (BR-11 — the approval
    was for the old slot), or when BR-03 forbids giving up the old slot
    (already started, or a player past the cancellation cutoff), so moving
    can't be used to dodge the cutoff. The new slot must pass the slot-shape
    (schema, 422), booking-window (BR-05, 409), opening-hours (BR-04, 422) and
    facility-block (BR-08, 409) checks; an overlap with another reservation is
    caught by the exclusion constraint at commit and returned as 409.

    The price is re-quoted for the new slot, a `TIME_CHANGED` audit event and
    a notification are written, and the old slot is offered to the waitlist.
    The status (and a PENDING hold's deadline) is unchanged.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id, lock=True)
    if reservation.status not in (
        ReservationStatus.PENDING,
        ReservationStatus.CONFIRMED,
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Only pending or confirmed reservations can be rescheduled",
        )

    if (
        reservation.status == ReservationStatus.CONFIRMED
        and reservation.court.requires_approval
    ):
        # BR-11: the approval was for this slot; moving it needs a new request.
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This court requires approval — cancel this reservation and request the new time instead",
        )

    # Moving a booking gives up its current slot, so for that slot it is a
    # cancel and BR-03 applies as it does to OP-04 (amendment to C08 CR-01,
    # docs/intent-and-change.md): nothing that has started can be moved, and
    # a player can't move a CONFIRMED booking once the cancellation cutoff
    # has passed. Before this, "move it far ahead, then cancel" got round the
    # cutoff and its refund rule.
    try:
        check_cancellable(
            reservation,
            by_manager=manages_venue(db, current_user, reservation.court.venue_id),
        )
    except TransitionRejected as exc:
        raise TransitionRejected(
            exc.reason, _RESCHEDULE_REFUSALS.get(exc.reason)
        ) from exc

    check_within_booking_window(payload.start_time)
    check_within_opening_hours(
        db, reservation.court, payload.start_time, payload.end_time
    )
    check_facility_available(
        db, reservation.court_id, payload.start_time, payload.end_time
    )

    old_start, old_end = reservation.start_time, reservation.end_time
    reservation.start_time = payload.start_time
    reservation.end_time = payload.end_time
    # A different slot can fall under a different rate.
    reservation.price_total = quote(
        db, reservation.court, payload.start_time, payload.end_time
    )
    db.add(
        ReservationEvent(
            reservation_id=reservation.id,
            event_type=ReservationEventType.TIME_CHANGED,
            actor_id=current_user.id,
            note=f"Moved from {old_start.isoformat()} to {payload.start_time.isoformat()}",
        )
    )
    notify(
        db,
        reservation.user_id,
        NotificationType.RESERVATION_CHANGED,
        "Reservation moved",
        f"{reservation.court.name} moved to {payload.start_time.astimezone(VENUE_TZ).strftime('%d %b %H:%M')}.",
    )
    offer_next(db, reservation.court_id, old_start, old_end)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "New slot is already taken"
        ) from exc
    db.refresh(reservation)
    return reservation


@router.get("/{reservation_id}/guests", response_model=list[ReservationGuestOut])
def list_guests(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ReservationGuest]:
    """Guests on a reservation in invitation order. Owner or a manager of the court's venue; 403 otherwise, 404 if missing."""
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    stmt = (
        select(ReservationGuest)
        .where(ReservationGuest.reservation_id == reservation.id)
        .order_by(ReservationGuest.created_at)
    )
    return list(db.scalars(stmt))


@router.post(
    "/{reservation_id}/guests",
    response_model=ReservationGuestOut,
    status_code=status.HTTP_201_CREATED,
)
def invite_guest(
    reservation_id: uuid.UUID,
    payload: GuestInvite,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReservationGuest:
    """Add a registered user (by `user_id` or `email`) as a guest on a reservation.

    Owner or a manager of the court's venue (403 otherwise, 404 if missing).
    409 if the reservation is no longer `PENDING`, `CONFIRMED` or
    `CHECKED_IN`, if it already has `MAX_GUESTS_PER_RESERVATION` guests, if the
    invitee is the booker, or if they are already invited (unique constraint);
    404 if no account matches. Notifies the invitee, re-evaluates the
    inviter's achievements, and commits.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    if reservation.status not in (
        ReservationStatus.PENDING,
        ReservationStatus.CONFIRMED,
        ReservationStatus.CHECKED_IN,
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Guests can only be invited to a pending, confirmed or checked-in reservation",
        )

    guest_count = db.scalar(
        select(func.count())
        .select_from(ReservationGuest)
        .where(ReservationGuest.reservation_id == reservation.id)
    )
    if (guest_count or 0) >= rules.MAX_GUESTS_PER_RESERVATION:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"A reservation can have at most {rules.MAX_GUESTS_PER_RESERVATION} guests",
        )

    if payload.user_id is not None:
        invitee = db.get(User, payload.user_id)
    else:
        invitee = db.scalar(select(User).where(User.email == payload.email))
    if invitee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No Courtly account found")
    if invitee.id == reservation.user_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That's you — you're already on this reservation"
        )

    guest = ReservationGuest(
        reservation_id=reservation.id, user_id=invitee.id, invited_by_id=current_user.id
    )
    db.add(guest)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That person is already invited"
        ) from exc

    notify(
        db,
        invitee.id,
        NotificationType.RESERVATION_CHANGED,
        "You've been added to a reservation",
        f"{current_user.name} invited you to {reservation.court.name} on "
        f"{reservation.start_time.astimezone(VENUE_TZ).strftime('%d %b %H:%M')}.",
    )
    achievements.evaluate_and_award(db, current_user.id)
    db.commit()
    db.refresh(guest)
    return guest


@router.delete(
    "/{reservation_id}/guests/{user_id}", status_code=status.HTTP_204_NO_CONTENT
)
def remove_guest(
    reservation_id: uuid.UUID,
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Remove a guest from a reservation (204). Owner or a manager of the court's venue (403 otherwise); 404 if the reservation or the guest isn't found."""
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    guest = db.scalar(
        select(ReservationGuest)
        .where(ReservationGuest.reservation_id == reservation.id)
        .where(ReservationGuest.user_id == user_id)
    )
    if guest is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Guest not found on this reservation"
        )
    db.delete(guest)
    db.commit()


@router.patch("/{reservation_id}/open", response_model=ReservationOut)
def set_open_to_join(
    reservation_id: uuid.UUID,
    payload: ReservationOpenUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Reservation:
    """Open or close a `CONFIRMED` reservation for "find a partner" join requests.

    Owner or a manager of the court's venue (403 otherwise, 404 if missing);
    409 unless the reservation is `CONFIRMED`. The note is kept only while the
    game is open. Opening it also records an `OPENED_GAME` activity-feed
    event. Commits.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    if reservation.status != ReservationStatus.CONFIRMED:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Only a confirmed reservation can be opened up to other players",
        )

    reservation.open_to_join = payload.open_to_join
    reservation.open_note = payload.open_note if payload.open_to_join else None
    if payload.open_to_join:
        emit_activity(
            db,
            current_user.id,
            "OPENED_GAME",
            reservation_id=str(reservation.id),
            court_name=reservation.court.name,
            sport_type=reservation.court.sport_type.value,
            start_time=reservation.start_time.isoformat(),
        )
    db.commit()
    db.refresh(reservation)
    return reservation


@router.get("/{reservation_id}/join-requests", response_model=list[JoinRequestOut])
def list_join_requests(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[JoinRequest]:
    """Join requests received for a reservation, oldest first. Owner or a manager of the court's venue; 403 otherwise, 404 if missing."""
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    stmt = (
        select(JoinRequest)
        .where(JoinRequest.reservation_id == reservation.id)
        .order_by(JoinRequest.created_at)
    )
    return list(db.scalars(stmt))


@router.post(
    "/{reservation_id}/join-requests",
    response_model=JoinRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def request_to_join(
    reservation_id: uuid.UUID,
    payload: JoinRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JoinRequest:
    """Ask to join another player's open game as a guest.

    Any authenticated user except the booker. 404 if the reservation doesn't
    exist; 409 if it isn't `CONFIRMED` and open to join, if the caller is the
    host or already a guest, if the game is full, or if the caller already
    sent a request (unique constraint). Creates a `PENDING` join request,
    notifies the booker, and commits.
    """
    reservation = db.get(Reservation, reservation_id)
    if reservation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reservation not found")
    if (
        not reservation.open_to_join
        or reservation.status != ReservationStatus.CONFIRMED
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This reservation isn't open for join requests"
        )
    if reservation.user_id == current_user.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You're already the host of this reservation"
        )

    already_guest = db.scalar(
        select(ReservationGuest)
        .where(ReservationGuest.reservation_id == reservation.id)
        .where(ReservationGuest.user_id == current_user.id)
    )
    if already_guest is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You're already on this reservation"
        )
    if _guest_count(db, reservation.id) >= rules.MAX_GUESTS_PER_RESERVATION:
        raise HTTPException(status.HTTP_409_CONFLICT, "This game is already full")

    join_request = JoinRequest(
        reservation_id=reservation.id, user_id=current_user.id, note=payload.note
    )
    db.add(join_request)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You already requested to join this reservation"
        ) from exc

    notify(
        db,
        reservation.user_id,
        NotificationType.JOIN_REQUEST_RECEIVED,
        "Someone wants to join your game",
        f"{current_user.name} asked to join your {reservation.court.name} reservation.",
    )
    db.commit()
    db.refresh(join_request)
    return join_request


@router.post(
    "/{reservation_id}/join-requests/{request_id}/accept",
    response_model=ReservationGuestOut,
)
def accept_join_request(
    reservation_id: uuid.UUID,
    request_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReservationGuest:
    """Accept a pending join request: the requester becomes a guest.

    Owner or a manager of the court's venue (403 otherwise). 404 if the
    reservation or the request (on this reservation) isn't found; 409 if the
    request was already answered, the reservation is no longer `CONFIRMED` and
    open to join (the same condition as sending a request), it already has
    `MAX_GUESTS_PER_RESERVATION` guests, or the requester is already a guest.
    Marks the request `ACCEPTED`, notifies the requester, re-evaluates their
    achievements, and commits.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    join_request = db.get(JoinRequest, request_id)
    if join_request is None or join_request.reservation_id != reservation.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Join request not found")
    if join_request.status != JoinRequestStatus.PENDING:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This request was already answered"
        )
    if (
        not reservation.open_to_join
        or reservation.status != ReservationStatus.CONFIRMED
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This reservation isn't open for join requests"
        )
    if _guest_count(db, reservation.id) >= rules.MAX_GUESTS_PER_RESERVATION:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"A reservation can have at most {rules.MAX_GUESTS_PER_RESERVATION} guests",
        )

    join_request.status = JoinRequestStatus.ACCEPTED
    guest = ReservationGuest(
        reservation_id=reservation.id,
        user_id=join_request.user_id,
        invited_by_id=current_user.id,
    )
    db.add(guest)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That person is already on this reservation"
        ) from exc

    notify(
        db,
        join_request.user_id,
        NotificationType.JOIN_REQUEST_ACCEPTED,
        "You're in!",
        f"{current_user.name} accepted your request to join {reservation.court.name}.",
    )
    achievements.evaluate_and_award(db, join_request.user_id)
    db.commit()
    db.refresh(guest)
    return guest


@router.post(
    "/{reservation_id}/join-requests/{request_id}/decline",
    response_model=JoinRequestOut,
)
def decline_join_request(
    reservation_id: uuid.UUID,
    request_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JoinRequest:
    """Decline a pending join request and notify the requester.

    Owner or a manager of the court's venue (403 otherwise). 404 if the
    reservation or the request (on this reservation) isn't found; 409 if the
    request was already answered.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    join_request = db.get(JoinRequest, request_id)
    if join_request is None or join_request.reservation_id != reservation.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Join request not found")
    if join_request.status != JoinRequestStatus.PENDING:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This request was already answered"
        )

    join_request.status = JoinRequestStatus.DECLINED
    notify(
        db,
        join_request.user_id,
        NotificationType.JOIN_REQUEST_DECLINED,
        "Join request declined",
        f"Your request to join {reservation.court.name} wasn't accepted this time.",
    )
    db.commit()
    db.refresh(join_request)
    return join_request


@router.get("/{reservation_id}/ics")
def download_reservation_ics(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Download one reservation as an .ics calendar file (attachment). Owner or a manager of the court's venue; 403 otherwise, 404 if missing."""
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    return Response(
        content=build_single_event_ics(reservation),
        media_type="text/calendar",
        headers={
            "Content-Disposition": f'attachment; filename="reservation-{reservation.id}.ics"'
        },
    )


@router.get("/{reservation_id}/split", response_model=ReservationSplit)
def split_reservation_cost(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReservationSplit:
    """A calculator only — nothing is charged. Splits the reservation's
    `price_total` (the price frozen when it was booked, ADR-009) evenly
    across the booker and their guests.

    Owner or a manager of the court's venue (403 otherwise, 404 if
    missing). `total_cost` and `per_person` are null when the reservation
    has no stored price.
    """
    reservation = _get_owned_reservation(db, current_user, reservation_id)
    duration_hours = (
        reservation.end_time - reservation.start_time
    ).total_seconds() / 3600

    guests = list(
        db.scalars(
            select(ReservationGuest).where(
                ReservationGuest.reservation_id == reservation.id
            )
        )
    )
    participants = [reservation.user, *(g.user for g in guests)]
    participant_count = len(participants)

    # The price agreed when the slot was booked (ADR-009), not today's rate.
    total_cost = (
        float(reservation.price_total) if reservation.price_total is not None else None
    )
    per_person = (
        round(total_cost / participant_count, 2) if total_cost is not None else None
    )

    return ReservationSplit(
        total_cost=total_cost,
        duration_hours=duration_hours,
        participant_count=participant_count,
        per_person=per_person,
        participants=[
            ReservationSplitParticipant(
                user=UserOut.model_validate(u), share=per_person or 0.0
            )
            for u in participants
        ],
    )
