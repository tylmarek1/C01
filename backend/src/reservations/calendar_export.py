"""Hand-rolled RFC 5545 (iCalendar) export — no third-party ics library
needed for something this small. Two entry points: a single VEVENT for
downloading one reservation, and a full VCALENDAR feed for the personal
subscription URL."""

from datetime import datetime, timezone

from reservations.models import Reservation

_STATUS_MAP = {
    "PENDING": "TENTATIVE",
    "PENDING_APPROVAL": "TENTATIVE",
    "CONFIRMED": "CONFIRMED",
    "CHECKED_IN": "CONFIRMED",
    "COMPLETED": "CONFIRMED",
    "CANCELLED": "CANCELLED",
    "EXPIRED": "CANCELLED",
    "REJECTED": "CANCELLED",
    "NO_SHOW": "CANCELLED",
}


def _fold(line: str) -> str:
    """RFC 5545 §3.1 line folding: no physical line longer than 75 octets
    (UTF-8 bytes, not characters), with continuations starting with a single
    space. A multi-byte character is never split across two lines."""
    if len(line.encode("utf-8")) <= 75:
        return line
    parts = []
    current, size = "", 0
    for char in line:
        width = len(char.encode("utf-8"))
        if size + width > 75:
            parts.append(current)
            current, size = " ", 1  # the continuation's leading space counts
        current += char
        size += width
    parts.append(current)
    return "\r\n".join(parts)


def _escape(text: str) -> str:
    """Escape an iCalendar TEXT value (RFC 5545 §3.3.11): backslash, semicolon,
    comma and newline."""
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _stamp(value: datetime) -> str:
    """Format `value` as an RFC 5545 UTC date-time (`YYYYMMDDTHHMMSSZ`)."""
    return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _event_lines(reservation: Reservation) -> list[str]:
    """The VEVENT lines for one reservation: a stable UID derived from its id,
    start/end in UTC, "<Sport> — <court>" as summary, the court name as location,
    and STATUS mapped through `_STATUS_MAP` (TENTATIVE / CONFIRMED / CANCELLED).
    """
    summary = f"{reservation.court.sport_type.value.title()} — {reservation.court.name}"
    return [
        "BEGIN:VEVENT",
        _fold(f"UID:reservation-{reservation.id}@courtly.app"),
        f"DTSTAMP:{_stamp(datetime.now(timezone.utc))}",
        f"DTSTART:{_stamp(reservation.start_time)}",
        f"DTEND:{_stamp(reservation.end_time)}",
        _fold(f"SUMMARY:{_escape(summary)}"),
        _fold(f"LOCATION:{_escape(reservation.court.name)}"),
        f"STATUS:{_STATUS_MAP.get(reservation.status.value, 'CONFIRMED')}",
        "END:VEVENT",
    ]


def build_single_event_ics(reservation: Reservation) -> str:
    """A complete VCALENDAR document (CRLF line endings) containing just
    `reservation` — the per-reservation `.ics` download."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Courtly//Reservations//EN",
        "CALSCALE:GREGORIAN",
        *_event_lines(reservation),
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"


def build_calendar_feed_ics(reservations: list[Reservation]) -> str:
    """A complete VCALENDAR feed of `reservations` for the personal subscription
    URL, named "Courtly reservations" and hinting clients to refresh hourly.
    The caller chooses which reservations to include.
    """
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Courtly//Reservations//EN",
        "CALSCALE:GREGORIAN",
        _fold("X-WR-CALNAME:Courtly reservations"),
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
    ]
    for reservation in reservations:
        lines.extend(_event_lines(reservation))
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
