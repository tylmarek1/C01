/** Links into the booking page (`/app/book`). */
import { toDateString } from "@/lib/format"

/** Deep link into the booking flow with `court` preselected and, given a
 * slot start, its local `date` and ISO `start` too. */
export function bookingHref(courtId: string, slotStart?: Date): string {
  const params = new URLSearchParams({ court: courtId })
  if (slotStart) {
    params.set("date", toDateString(slotStart))
    params.set("start", slotStart.toISOString())
  }
  return `/app/book?${params.toString()}`
}
