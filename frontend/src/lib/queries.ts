/** Shared query hooks for resources read from more than one place (shell
 * badges + a page). Keeping the key + fetcher in one spot means every caller
 * shares one cache entry instead of each inventing its own key. */
import { useQueries, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect } from "react"

import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth-context"
import { onChatEvent } from "@/lib/chat-socket"

/** Whether a role gets the venue-staff UI (VENUE_MANAGER or ADMIN). */
export function isVenueStaff(role: string | undefined | null): boolean {
  return role === "VENUE_MANAGER" || role === "ADMIN"
}

/** The user's chat conversations (key `["conversations"]`): polled every
 * 30 s and invalidated on every live chat event. Disabled while signed out. */
export function useConversations() {
  const { token } = useAuth()
  const queryClient = useQueryClient()
  const query = useQuery({
    queryKey: ["conversations"],
    queryFn: () => api.listConversations(token!),
    enabled: Boolean(token),
    refetchInterval: 30_000,
  })
  useEffect(() => onChatEvent(() => queryClient.invalidateQueries({ queryKey: ["conversations"] })), [queryClient])
  return query
}

/** Total unread chat messages across all conversations (the chat badge); 0 while loading. */
export function useUnreadChatCount(): number {
  const { data } = useConversations()
  return data?.reduce((total, conversation) => total + conversation.unread_count, 0) ?? 0
}

/** Venue-wide stats. `days` only changes the "created in window" figure —
 * the status breakdown (and so the approval queue size) is all-time. Only
 * fetched for venue staff; polled every 60 s. */
export function useAdminStats(days = 30) {
  const { token, user } = useAuth()
  return useQuery({
    queryKey: ["admin-stats", days],
    queryFn: () => api.getAdminStats(token!, days),
    enabled: Boolean(token) && isVenueStaff(user?.role),
    refetchInterval: 60_000,
  })
}

/** Requests waiting in the approval queue (`PENDING_APPROVAL`, OP-05) — the admin badge; 0 when unknown. */
export function usePendingApprovalCount(): number {
  const { data } = useAdminStats(30)
  return data?.status_breakdown["PENDING_APPROVAL"] ?? 0
}

/** The current user's reservations (key `["reservations"]`), shared by the dashboard and booking pages. */
export function useMyReservations() {
  const { token } = useAuth()
  return useQuery({
    queryKey: ["reservations"],
    queryFn: () => api.listReservations(token!),
    enabled: Boolean(token),
  })
}

/** The public list of active courts (key `["courts"]`). */
export function useCourts() {
  return useQuery({ queryKey: ["courts"], queryFn: () => api.listCourts() })
}

/** The current user's favourite courts (key `["favorites-mine"]`). */
export function useFavorites() {
  const { token } = useAuth()
  return useQuery({
    queryKey: ["favorites-mine"],
    queryFn: () => api.listMyFavorites(token!),
    enabled: Boolean(token),
  })
}

/** The venues the current user may manage (ADR-008): every venue (inactive
 * included) for an admin, `/venues/mine` for a venue manager; disabled for players. */
export function useManagedVenues() {
  const { token, user } = useAuth()
  const isAdmin = user?.role === "ADMIN"
  return useQuery({
    queryKey: ["admin-venues", isAdmin],
    queryFn: () => (isAdmin ? api.listVenues(token, true) : api.listMyVenues(token!)),
    enabled: Boolean(token) && (user?.role === "ADMIN" || user?.role === "VENUE_MANAGER"),
  })
}

/** Every active venue with its weekly opening hours (ADR-009) — public, for
 * the "open now" strip. Returns `null` until the venues and every venue's
 * hours have loaded; both are cached for 5 minutes. */
export function useVenuesWithHours() {
  const { data: venues } = useQuery({ queryKey: ["venues"], queryFn: () => api.listVenues(), staleTime: 5 * 60_000 })
  const hours = useQueries({
    queries: (venues ?? []).map((venue) => ({
      queryKey: ["opening-hours", venue.id],
      queryFn: () => api.getOpeningHours(venue.id),
      staleTime: 5 * 60_000,
    })),
  })
  if (!venues || hours.some((query) => !query.data)) return null
  return venues.map((venue, index) => ({ venue, hours: hours[index].data! }))
}
