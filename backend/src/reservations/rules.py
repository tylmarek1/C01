"""Booking rules — the limits every reservation is checked against, gathered
in one place so the numbers can be reasoned about (and tuned) together."""

from datetime import timedelta

from reservations.models import UserRole

# How many PENDING/PENDING_APPROVAL/CONFIRMED/CHECKED_IN reservations a user may hold at once (BR-07).
MAX_ACTIVE_RESERVATIONS = {
    UserRole.PLAYER: 3,
    UserRole.VENUE_MANAGER: 1000,
    UserRole.ADMIN: 1000,
}

# Booking window (BR-05): a reservation can't start further out than this...
MAX_ADVANCE_DAYS = 14
# ...nor closer than this (no booking a slot that's already started, or about to).
MIN_LEAD_MINUTES = 15

# A fresh PENDING reservation must be confirmed within this window or it expires (BR-06, A-01).
HOLD_MINUTES = 5
HOLD_DURATION = timedelta(minutes=HOLD_MINUTES)

# A request awaiting a manager's approval lapses after this long (or when the
# slot starts, whichever is first; BR-12) — see approval_service.approval_deadline.
# No external source for 24 h: assumption A-05 in docs/specification.md.
APPROVAL_WINDOW_HOURS = 24
APPROVAL_WINDOW = timedelta(hours=APPROVAL_WINDOW_HOURS)

# A player can't cancel their CONFIRMED booking this close to its start (BR-03
# item 4, C08 CR-01); a venue manager still can. No external source for 2 h:
# assumption A-07 in docs/specification.md.
CANCEL_CUTOFF_HOURS = 2
CANCEL_CUTOFF = timedelta(hours=CANCEL_CUTOFF_HOURS)

# How long before start_time a reminder notification fires (once).
REMINDER_LEAD = timedelta(hours=2)

# How long a waitlist offer stays open before it's expired and passed to the next entry.
WAITLIST_OFFER_MINUTES = 15
WAITLIST_OFFER_DURATION = timedelta(minutes=WAITLIST_OFFER_MINUTES)

# A player with this many no-shows inside the trailing window is temporarily
# blocked from booking new slots — a light penalty, not a ban.
NO_SHOW_LIMIT = 3
NO_SHOW_WINDOW_DAYS = 30

# A reservation can invite at most this many guests.
MAX_GUESTS_PER_RESERVATION = 10


def max_active_reservations(role: UserRole) -> int:
    """BR-07 active limit for `role`; an unknown role gets the PLAYER limit."""
    return MAX_ACTIVE_RESERVATIONS.get(role, MAX_ACTIVE_RESERVATIONS[UserRole.PLAYER])
