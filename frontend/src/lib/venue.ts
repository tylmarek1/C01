/** Venue-local clock and open/closed status, evaluated in Europe/Prague time. */
import { toMinute } from "@/lib/time-of-day"
import type { OpeningHoursDay } from "@/types"

// Opening hours are data per venue (ADR-009, GET /venues/{id}/opening-hours).
/** Time zone of every venue; mirrors `VENUE_TZ` in backend/src/reservations/schemas/reservation.py. */
export const VENUE_TZ = "Europe/Prague"
/** The closing hour every venue starts with — lib/slots.ts uses it only to
 * guess whether today (venue-local) still has a bookable start. */
export const DEFAULT_CLOSING_HOUR = 22

/** Formats an instant into venue-local date, weekday + 24 h time parts. */
const clockFormatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: VENUE_TZ,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  weekday: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
})
const WEEKDAY_INDEX: Record<string, number> = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 }


/** Venue-local calendar date (`YYYY-MM-DD`), weekday (0 = Monday, like the
 * backend) and minutes since midnight — known pitfall #1: never use the
 * browser's own wall clock. */
export function venueClock(now: number): { date: string; weekday: number; minutes: number } {
  const parts = Object.fromEntries(clockFormatter.formatToParts(new Date(now)).map((part) => [part.type, part.value]))
  return {
    date: `${parts.year}-${parts.month}-${parts.day}`,
    weekday: WEEKDAY_INDEX[parts.weekday],
    minutes: Number(parts.hour) * 60 + Number(parts.minute),
  }
}

/** Result of {@link venueStatus}. */
export interface VenueStatus {
  /** Open right now (venue-local). */
  open: boolean
  /** Today's hours, if the venue opens today at all. */
  today: OpeningHoursDay | null
  /** When it next opens, if it's closed now. */
  next: OpeningHoursDay | null
}

/** Whether the venue is open at `now` (opening time inclusive, closing
 * exclusive), today's hours, and — when closed — the next opening: later
 * today if it hasn't opened yet, else the first following weekday with
 * hours (null if the venue has none). */
export function venueStatus(hours: OpeningHoursDay[], now: number): VenueStatus {
  const { weekday, minutes } = venueClock(now)
  const byDay = new Map(hours.map((day) => [day.weekday, day]))
  const today = byDay.get(weekday) ?? null
  const open = today !== null && minutes >= toMinute(today.opens_at) && minutes < toMinute(today.closes_at)
  let next: OpeningHoursDay | null = null
  if (!open) {
    if (today && minutes < toMinute(today.opens_at)) next = today
    else
      for (let offset = 1; offset <= 7 && !next; offset++) {
        next = byDay.get((weekday + offset) % 7) ?? null
      }
  }
  return { open, today, next }
}
