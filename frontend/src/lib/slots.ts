/** Booking-grid logic: which start times a court offers on a day and what state each is in. */
import { DEFAULT_CLOSING_HOUR } from "@/lib/venue"
import type { BusySlot, CourtAvailability } from "@/types"

// Mirror backend/src/reservations/rules.py — the UI disables what the API
// would reject, but the backend stays the only real enforcement (known pitfall #3).
/** BR-05: a new reservation must start at least this many minutes from now. */
export const MIN_LEAD_MINUTES = 15
/** BR-05: and at most this many days ahead. */
export const MAX_ADVANCE_DAYS = 14
/** BR-03 item 4 (C08 CR-01): a player can't cancel a CONFIRMED booking this close to its start. */
export const CANCEL_CUTOFF_HOURS = 2
/** Starts fall on the half hour (BR-04). */
const SLOT_STEP_MINUTES = 30
// DEFAULT_CLOSING_HOUR is used only to skip a "today" that has no bookable start
// left; availability is the real source.
const SHORTEST_SLOT_MINUTES = 60

/** Today, or tomorrow once no slot can still start today (YYYY-MM-DD, local).
 * A heuristic: it assumes the default 22:00 closing and a 60-minute slot,
 * measured on the browser's clock — the availability endpoint is the real source. */
export function firstBookableDate(now = new Date()): string {
  const lastStart = new Date(now)
  lastStart.setHours(DEFAULT_CLOSING_HOUR, 0, 0, 0)
  lastStart.setMinutes(-SHORTEST_SLOT_MINUTES)
  const day = new Date(now)
  if (now.getTime() + MIN_LEAD_MINUTES * 60_000 > lastStart.getTime()) day.setDate(day.getDate() + 1)
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`
}

/** `past` = starts inside the lead time (BR-05); `blocked` = facility block;
 * `booked` = CONFIRMED/CHECKED_IN; `held` = another blocking reservation
 * (PENDING / PENDING_APPROVAL), which may still free up. */
export type SlotState = "free" | "booked" | "held" | "blocked" | "past"

/** One candidate booking interval on the grid. */
export interface Slot {
  start: Date
  end: Date
  state: SlotState
  /** The busy interval it overlaps (BR-01 half-open overlap), if any. */
  blocker?: BusySlot
}

/** Every start time between opening and closing at which a `durationMinutes`
 * session fits, classified against the busy list.
 *
 * Steps every 30 minutes from `opens_at`; a slot is kept only if it ends by
 * `closes_at`. State precedence: past (lead time) > blocked > booked > held > free. */
export function buildSlots(
  availability: Pick<CourtAvailability, "opens_at" | "closes_at" | "busy">,
  durationMinutes: number,
  now = Date.now(),
): Slot[] {
  const open = new Date(availability.opens_at).getTime()
  const close = new Date(availability.closes_at).getTime()
  const slots: Slot[] = []
  for (let t = open; t + durationMinutes * 60_000 <= close; t += SLOT_STEP_MINUTES * 60_000) {
    const start = new Date(t)
    const end = new Date(t + durationMinutes * 60_000)
    const blocker = availability.busy.find(
      (slot) => start.getTime() < new Date(slot.end_time).getTime() && end.getTime() > new Date(slot.start_time).getTime(),
    )
    let state: SlotState = "free"
    if (t < now + MIN_LEAD_MINUTES * 60_000) state = "past"
    else if (blocker?.source === "FACILITY_BLOCK") state = "blocked"
    else if (blocker && (blocker.status === "CONFIRMED" || blocker.status === "CHECKED_IN")) state = "booked"
    else if (blocker) state = "held"
    slots.push({ start, end, state, blocker })
  }
  return slots
}


/** The slot a click at `time` on the day's timeline means: of the free slots
 * covering that moment, the one starting nearest to it — otherwise the slot
 * starting in that half hour, so a click on a taken stretch can still offer
 * the waitlist. */
export function slotAt(slots: Slot[], time: Date): Slot | undefined {
  const t = time.getTime()
  const covering = slots.filter((slot) => slot.state === "free" && slot.start.getTime() <= t && t < slot.end.getTime())
  if (covering.length > 0) {
    return covering.reduce((best, slot) => (Math.abs(slot.start.getTime() - t) < Math.abs(best.start.getTime() - t) ? slot : best))
  }
  return slots.find((slot) => slot.start.getTime() <= t && t < slot.start.getTime() + SLOT_STEP_MINUTES * 60_000)
}
