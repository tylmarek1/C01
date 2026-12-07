/** Typed client for the Courtly REST API.
 *
 * Every backend call in the app goes through `api` (wrapped in TanStack Query
 * hooks by the callers — never raw `fetch()` from a component). Responses are
 * cast to the hand-maintained types in `@/types`; nothing validates them at
 * runtime, so a backend schema change must be mirrored there by hand. Any
 * non-2xx response is thrown as an {@link ApiError}. Methods that take a
 * `token` send it as a `Bearer` JWT (ADR-003); the role named in a method's
 * comment is what the backend enforces, the UI only hides what it would refuse. */
import type {
  Achievement,
  ActivityEvent,
  AdminStats,
  Amenity,
  AuditAction,
  AuditLogEntry,
  AuthResponse,
  CalendarToken,
  Challenge,
  ChallengeMetric,
  ChallengeProgress,
  Conversation,
  Court,
  CourtAvailability,
  CourtUtilization,
  FacilityBlock,
  FollowerEntry,
  JoinRequest,
  JoinRequestWithReservation,
  LeaderboardEntry,
  MatchResult,
  Message,
  Notification,
  NotificationType,
  OpenGame,
  OpeningHoursDay,
  Payment,
  PaymentAdmin,
  PaymentStatus,
  PlayerProfile,
  PlayerSearchResult,
  PlayerStats,
  PriceQuote,
  PriceRule,
  RatingLeaderboardEntry,
  Reservation,
  ReservationAdmin,
  ReservationEvent,
  ReservationGuest,
  ReservationSeriesResult,
  ReservationSplit,
  ReservationStatus,
  Review,
  ReviewComment,
  SkillRatingEntry,
  SportType,
  Team,
  TeamJoinRequestEntry,
  TeamRole,
  TeamSummary,
  Teammate,
  User,
  UserAdmin,
  UserRole,
  Venue,
  VenueManagerEntry,
  WaitlistEntry,
} from "@/types"

/** Backend origin, from `VITE_API_URL` at build time; defaults to the local dev server. */
export const API_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000"

/** Absolute URL for an uploaded asset: the backend returns server-relative
 * paths (`/static/...`), which must be prefixed with `API_URL` to load from
 * the frontend's origin. Absolute URLs pass through; empty input gives `undefined`. */
export function assetUrl(path: string | null | undefined): string | undefined {
  if (!path) return undefined
  return path.startsWith("http") ? path : `${API_URL}${path}`
}

/** A non-2xx API response. `message` is the backend's `detail` text (or the
 * first validation error's `msg` for a 422), falling back to the HTTP status
 * text; callers branch on `status` (e.g. 401 = invalid token, 409 = rule conflict). */
export class ApiError extends Error {
  /** HTTP status code of the failed response. */
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Pulls a human-readable message out of a FastAPI error body: a string
 * `detail`, or the first entry's `msg` of a validation-error list; `null` otherwise. */
function extractErrorMessage(body: unknown): string | null {
  if (!body || typeof body !== "object") return null
  const detail = (body as { detail?: unknown }).detail
  if (typeof detail === "string") return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: string }
    return first.msg ?? null
  }
  return null
}

/** How long `request` waits for a response before aborting it. */
const REQUEST_TIMEOUT_MS = 20_000

/** The one fetch wrapper every `api` method uses.
 *
 * Prefixes `API_URL`, sets a JSON `Content-Type` unless the body is
 * `FormData` (the browser must set the multipart boundary itself), and adds
 * the bearer token when given, and aborts after {@link REQUEST_TIMEOUT_MS}
 * (except uploads). Throws {@link ApiError} on a non-2xx status;
 * resolves to `undefined` for 204 No Content, otherwise to the parsed JSON
 * cast to `T` (unchecked). */
async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    // A request the server never answers would otherwise leave its query
    // skeleton or its submit button spinning indefinitely; after the timeout
    // it fails like a network error, so the caller's error state or toast shows.
    // Uploads (FormData) are exempt — a large photo may legitimately take longer.
    ...(options.body instanceof FormData ? {} : { signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) }),
    ...options,
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, extractErrorMessage(body) ?? response.statusText)
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** Downloads a file from an authenticated endpoint (the browser can't send
 * an Authorization header via a plain <a href>) by fetching it as a blob and
 * triggering a save through a synthetic anchor click. */
async function downloadAuthedFile(path: string, token: string, filename: string): Promise<void> {
  const response = await fetch(`${API_URL}${path}`, { headers: { Authorization: `Bearer ${token}` } })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, extractErrorMessage(body) ?? response.statusText)
  }
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement("a")
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}

/** Largest `limit` `GET /reservations` accepts (`le=500` in backend api/reservations.py). */
const RESERVATIONS_PAGE_SIZE = 500

/** `?a=1&b=x` from the defined entries of `params` (undefined ones are
 * dropped, so optional filters can be passed straight through); `""` when none are left. */
function buildQuery(params: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined) search.set(key, String(value))
  }
  const query = search.toString()
  return query ? `?${query}` : ""
}

/** Shared shape for "add this person" endpoints (guest invite, team member
 * add) now that a player-search result gives us an id directly — email
 * stays as the fallback for a known address without searching. */
export type PlayerTarget = { userId: string } | { email: string }

/** Maps a {@link PlayerTarget} onto the backend's request body (`user_id` or `email`). */
function playerTargetBody(target: PlayerTarget): { user_id: string } | { email: string } {
  return "userId" in target ? { user_id: target.userId } : { email: target.email }
}

/** Every backend endpoint the frontend calls, one method each, grouped by
 * area. Each resolves to the response type named in its generic and rejects
 * with {@link ApiError}. */
export const api = {
  /** Creates a PLAYER account; resolves to a fresh access token plus the new user (signs them in). */
  register: (name: string, email: string, password: string) =>
    request<AuthResponse>("/auth/register", { method: "POST", body: JSON.stringify({ name, email, password }) }),

  /** Exchanges email + password for a JWT access token and the signed-in user (ADR-003). */
  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),

  /** The user the token belongs to — used on startup to validate a stored token. */
  me: (token: string) => request<User>("/auth/me", {}, token),

  /** Renames the current user; resolves to the updated user. */
  updateProfile: (token: string, name: string) =>
    request<User>("/auth/me", { method: "PATCH", body: JSON.stringify({ name }) }, token),

  /** Uploads a new profile picture (multipart, sent as `avatar.jpg`); resolves to the updated user. */
  uploadAvatar: (token: string, file: File | Blob) => {
    const formData = new FormData()
    formData.append("file", file, "avatar.jpg")
    return request<User>("/auth/me/avatar", { method: "POST", body: formData }, token)
  },

  /** Active courts, optionally filtered by sport, free-text `q` (name/description) and amenity. `includeInactive` needs a venue-staff token (403 otherwise). */
  listCourts: (
    options: { sport?: SportType; includeInactive?: boolean; q?: string; amenity?: Amenity } = {},
    token?: string | null,
  ) =>
    request<Court[]>(
      `/courts${buildQuery({
        sport: options.sport,
        include_inactive: options.includeInactive,
        q: options.q,
        amenity: options.amenity,
      })}`,
      {},
      token,
    ),

  /** One court by id (public). */
  getCourt: (id: string) => request<Court>(`/courts/${id}`),

  /** Busy intervals (reservations + facility blocks) and the venue's opening hours for one court on a local `YYYY-MM-DD` date (OP-02). */
  getCourtAvailability: (id: string, date: string) =>
    request<CourtAvailability>(`/courts/${id}/availability${buildQuery({ date })}`),

  /** Venue staff: creates a court in `venue_id` (or the manager's only venue when omitted); 409 on a duplicate name. */
  createCourt: (
    token: string,
    payload: {
      name: string
      sport_type: SportType
      indoor: boolean
      requires_approval?: boolean
      description?: string
      image_url?: string
      amenities?: Amenity[]
      price_per_hour?: number
      venue_id?: string
    },
  ) => request<Court>("/courts", { method: "POST", body: JSON.stringify(payload) }, token),

  /** Venue staff: partially updates a court's fields. */
  updateCourt: (token: string, id: string, payload: Partial<Court>) =>
    request<Court>(`/courts/${id}`, { method: "PATCH", body: JSON.stringify(payload) }, token),

  /** Venue staff: replaces the court's cover image (multipart). */
  uploadCourtImage: (token: string, id: string, file: File | Blob) => {
    const formData = new FormData()
    formData.append("file", file, "court.jpg")
    return request<Court>(`/courts/${id}/image`, { method: "POST", body: formData }, token)
  },

  /** Venue staff: appends a picture to the court's gallery (multipart). */
  addCourtGalleryImage: (token: string, id: string, file: File | Blob) => {
    const formData = new FormData()
    formData.append("file", file, "court.jpg")
    return request<Court>(`/courts/${id}/images`, { method: "POST", body: formData }, token)
  },

  /** Venue staff: removes one gallery picture; resolves to the updated court. */
  deleteCourtGalleryImage: (token: string, id: string, imageId: string) =>
    request<Court>(`/courts/${id}/images/${imageId}`, { method: "DELETE" }, token),

  /** Admin only: deletes a court. */
  deleteCourt: (token: string, id: string) => request<void>(`/courts/${id}`, { method: "DELETE" }, token),

  /** The current user's own reservations, all statuses, newest start first, each with its latest payment status.
   * Pages through `GET /reservations` at its maximum `limit` (500) until a short page, so the
   * list is never silently cut off at the endpoint's default of 200. */
  listReservations: async (token: string) => {
    const all: Reservation[] = []
    for (let offset = 0; ; offset += RESERVATIONS_PAGE_SIZE) {
      const page = await request<Reservation[]>(`/reservations${buildQuery({ limit: RESERVATIONS_PAGE_SIZE, offset })}`, {}, token)
      all.push(...page)
      if (page.length < RESERVATIONS_PAGE_SIZE) return all
    }
  },

  /** Venue staff: reservations across the courts they manage (with owner and guests), optionally filtered by status and paginated. */
  listAllReservations: (token: string, status?: ReservationStatus, options: { limit?: number; offset?: number } = {}) =>
    request<ReservationAdmin[]>(`/reservations/admin${buildQuery({ status, limit: options.limit, offset: options.offset })}`, {}, token),

  /** Creates a reservation (OP-01). It starts as a `PENDING` hold that must be confirmed in time (BR-06); a violated booking rule comes back as an `ApiError` (409/422). */
  createReservation: (token: string, courtId: string, startTime: string, endTime: string) =>
    request<Reservation>(
      "/reservations",
      { method: "POST", body: JSON.stringify({ court_id: courtId, start_time: startTime, end_time: endTime }) },
      token,
    ),

  /** Books the same slot on `weeks` consecutive weeks; weeks that can't be booked are reported in `failed_weeks` instead of failing the whole call. */
  createReservationSeries: (
    token: string,
    payload: { court_id: string; start_time: string; end_time: string; weeks: number },
  ) => request<ReservationSeriesResult>("/reservations/series", { method: "POST", body: JSON.stringify(payload) }, token),

  /** Confirms the caller's `PENDING` hold (OP-03): `CONFIRMED`, or `PENDING_APPROVAL` on a court that requires approval. */
  confirmReservation: (token: string, id: string) =>
    request<Reservation>(`/reservations/${id}/confirm`, { method: "POST" }, token),

  /** Cancels a reservation under BR-03 (OP-04); 409 when the state or the 2-hour cutoff forbids it. */
  cancelReservation: (token: string, id: string) =>
    request<Reservation>(`/reservations/${id}/cancel`, { method: "POST" }, token),

  /** Venue staff: approves a `PENDING_APPROVAL` request (OP-05). */
  approveReservation: (token: string, id: string) =>
    request<Reservation>(`/reservations/${id}/approve`, { method: "POST" }, token),

  /** Venue staff: rejects a `PENDING_APPROVAL` request and releases the slot (OP-06). */
  rejectReservation: (token: string, id: string) =>
    request<Reservation>(`/reservations/${id}/reject`, { method: "POST" }, token),

  /** Checks the caller in to their own `CONFIRMED` reservation (`CHECKED_IN`). */
  checkInReservation: (token: string, id: string) =>
    request<Reservation>(`/reservations/${id}/check-in`, { method: "POST" }, token),

  /** Moves a `PENDING`/`CONFIRMED` reservation to a new interval on the same court; the new slot must pass BR-04/05/08 and the overlap check, and BR-03 must allow giving up the old one. */
  rescheduleReservation: (token: string, id: string, startTime: string, endTime: string) =>
    request<Reservation>(
      `/reservations/${id}/reschedule`,
      { method: "PATCH", body: JSON.stringify({ start_time: startTime, end_time: endTime }) },
      token,
    ),

  /** The reservation's audit trail of lifecycle events (who did what, when). */
  getReservationHistory: (token: string, id: string) =>
    request<ReservationEvent[]>(`/reservations/${id}/history`, {}, token),

  /** Queues the current user for a taken slot; they're offered it if it frees up. */
  joinWaitlist: (token: string, courtId: string, startTime: string, endTime: string) =>
    request<WaitlistEntry>(
      "/waitlist",
      { method: "POST", body: JSON.stringify({ court_id: courtId, start_time: startTime, end_time: endTime }) },
      token,
    ),

  /** The current user's waitlist entries. */
  listMyWaitlist: (token: string) => request<WaitlistEntry[]>("/waitlist/mine", {}, token),

  /** Turns an `OFFERED` waitlist entry into a reservation; resolves to that reservation. */
  acceptWaitlistOffer: (token: string, id: string) =>
    request<Reservation>(`/waitlist/${id}/accept`, { method: "POST" }, token),

  /** Leaves the waitlist for that slot. */
  cancelWaitlistEntry: (token: string, id: string) =>
    request<WaitlistEntry>(`/waitlist/${id}/cancel`, { method: "POST" }, token),

  /** The current user's in-app notifications. */
  listNotifications: (token: string) => request<Notification[]>("/notifications", {}, token),

  /** Count of unread notifications (drives the bell badge). */
  unreadNotificationCount: (token: string) => request<{ count: number }>("/notifications/unread-count", {}, token),

  /** Marks one notification read. */
  markNotificationRead: (token: string, id: string) =>
    request<Notification>(`/notifications/${id}/read`, { method: "POST" }, token),

  /** Marks every notification read; resolves to how many changed. */
  markAllNotificationsRead: (token: string) =>
    request<{ updated: number }>("/notifications/read-all", { method: "POST" }, token),

  /** Notification types the user has muted. */
  getNotificationPreferences: (token: string) =>
    request<{ muted_types: NotificationType[] }>("/notifications/preferences", {}, token),

  /** Replaces the user's muted notification types with `mutedTypes`. */
  updateNotificationPreferences: (token: string, mutedTypes: NotificationType[]) =>
    request<{ muted_types: NotificationType[] }>(
      "/notifications/preferences",
      { method: "PUT", body: JSON.stringify({ muted_types: mutedTypes }) },
      token,
    ),

  /** The server's VAPID public key (base64url), needed to create a Web Push subscription (ADR-005). */
  getPushPublicKey: () => request<{ public_key: string }>("/push/public-key"),

  /** Registers this browser's Web Push subscription for the current user. */
  subscribeToPush: (token: string, payload: { endpoint: string; p256dh: string; auth: string }) =>
    request<void>("/push/subscribe", { method: "POST", body: JSON.stringify(payload) }, token),

  /** Removes the Web Push subscription identified by its endpoint URL. */
  unsubscribeFromPush: (token: string, endpoint: string) =>
    request<void>(`/push/subscribe${buildQuery({ endpoint })}`, { method: "DELETE" }, token),

  /** Facility blocks (court closures, BR-08), optionally for one court (public). */
  listFacilityBlocks: (courtId?: string) => request<FacilityBlock[]>(`/facility-blocks${buildQuery({ court_id: courtId })}`),

  /** Venue staff: closes a court for an interval, optionally repeated weekly for `weeks`; overlapping reservations get cancelled. */
  createFacilityBlock: (
    token: string,
    payload: { court_id: string; start_time: string; end_time: string; reason: string; weeks?: number },
  ) => request<FacilityBlock>("/facility-blocks", { method: "POST", body: JSON.stringify(payload) }, token),

  /** Venue staff: removes one facility block. */
  deleteFacilityBlock: (token: string, id: string) =>
    request<void>(`/facility-blocks/${id}`, { method: "DELETE" }, token),

  /** Venue staff: removes every block of a weekly series. */
  deleteFacilityBlockSeries: (token: string, seriesId: string) =>
    request<void>(`/facility-blocks/series/${seriesId}`, { method: "DELETE" }, token),

  // Reviews
  /** Reviews a court the user played on, tied to one of their reservations (rating + optional comment). */
  createReview: (token: string, reservationId: string, rating: number, comment?: string) =>
    request<Review>(
      "/reviews",
      { method: "POST", body: JSON.stringify({ reservation_id: reservationId, rating, comment }) },
      token,
    ),

  /** Public reviews of one court. */
  listCourtReviews: (courtId: string) => request<Review[]>(`/courts/${courtId}/reviews`),

  /** Reviews the current user has written. */
  listMyReviews: (token: string) => request<Review[]>("/reviews/mine", {}, token),

  /** Deletes the caller's own review (403 for anyone else's). */
  deleteReview: (token: string, id: string) => request<void>(`/reviews/${id}`, { method: "DELETE" }, token),

  /** Venue staff: sets (or replaces) the manager reply on a review. */
  replyToReview: (token: string, id: string, reply: string) =>
    request<Review>(`/reviews/${id}/reply`, { method: "PUT", body: JSON.stringify({ reply }) }, token),

  /** Venue staff: removes the manager reply from a review. */
  deleteReviewReply: (token: string, id: string) =>
    request<Review>(`/reviews/${id}/reply`, { method: "DELETE" }, token),

  /** Attaches a photo to a review (multipart); resolves to the updated review. */
  addReviewImage: (token: string, id: string, file: File | Blob) => {
    const formData = new FormData()
    formData.append("file", file, "review.jpg")
    return request<Review>(`/reviews/${id}/images`, { method: "POST", body: formData }, token)
  },

  /** Removes one photo from a review. */
  deleteReviewImage: (token: string, id: string, imageId: string) =>
    request<Review>(`/reviews/${id}/images/${imageId}`, { method: "DELETE" }, token),

  // Favorites
  /** Courts the current user has favourited. */
  listMyFavorites: (token: string) => request<Court[]>("/favorites/mine", {}, token),

  /** Favourites a court. */
  addFavorite: (token: string, courtId: string) =>
    request<void>(`/favorites/${courtId}`, { method: "POST" }, token),

  /** Unfavourites a court. */
  removeFavorite: (token: string, courtId: string) =>
    request<void>(`/favorites/${courtId}`, { method: "DELETE" }, token),

  // Group reservations
  /** Players invited onto a reservation (group booking). */
  listGuests: (token: string, reservationId: string) =>
    request<ReservationGuest[]>(`/reservations/${reservationId}/guests`, {}, token),

  /** Adds a player to a reservation as a guest, by user id or email (`PlayerTarget`). */
  inviteGuest: (token: string, reservationId: string, target: PlayerTarget) =>
    request<ReservationGuest>(
      `/reservations/${reservationId}/guests`,
      { method: "POST", body: JSON.stringify(playerTargetBody(target)) },
      token,
    ),

  /** Removes a guest from a reservation. */
  removeGuest: (token: string, reservationId: string, userId: string) =>
    request<void>(`/reservations/${reservationId}/guests/${userId}`, { method: "DELETE" }, token),

  /** Reservations the current user is a guest on. */
  listSharedWithMe: (token: string) => request<Reservation[]>("/reservations/shared-with-me", {}, token),

  // Admin analytics + user management
  /** Venue staff: dashboard statistics; `days` sets the window for the "created in window" figure only. */
  getAdminStats: (token: string, days?: number) =>
    request<AdminStats>(`/admin/stats${buildQuery({ days })}`, {}, token),

  /** Venue staff: paginated user list with reservation/no-show counts. */
  listAdminUsers: (token: string, options: { limit?: number; offset?: number } = {}) =>
    request<UserAdmin[]>(`/admin/users${buildQuery({ limit: options.limit, offset: options.offset })}`, {}, token),

  /** Venue staff: changes a user's role. Only an admin may grant/revoke ADMIN or touch an admin; nobody may change their own role. */
  updateUserRole: (token: string, userId: string, role: UserRole) =>
    request<UserAdmin>(`/admin/users/${userId}/role`, { method: "PATCH", body: JSON.stringify({ role }) }, token),

  /** Venue staff: downloads the reservations (optionally of one status) as `reservations.csv`. */
  exportReservationsCsv: (token: string, status?: ReservationStatus) =>
    downloadAuthedFile(`/admin/reservations/export.csv${buildQuery({ status })}`, token, "reservations.csv"),

  /** Venue staff: weekday × hour occupancy heatmap for one court over the last `days`. */
  getCourtUtilization: (token: string, courtId: string, days?: number) =>
    request<CourtUtilization>(`/admin/courts/${courtId}/utilization${buildQuery({ days })}`, {}, token),

  // Achievements + player stats
  /** Every achievement with the current user's unlocked state. */
  listMyAchievements: (token: string) => request<Achievement[]>("/achievements/mine", {}, token),

  /** The current user's playing statistics. */
  getMyStats: (token: string) => request<PlayerStats>("/stats/me", {}, token),

  /** Players ranked by completed reservations. */
  getLeaderboard: (token: string, limit?: number) =>
    request<LeaderboardEntry[]>(`/stats/leaderboard${buildQuery({ limit })}`, {}, token),

  // Court discovery
  /** Courts booked most over the last `days` (public). */
  listTrendingCourts: (days?: number, limit?: number) => request<Court[]>(`/courts/trending${buildQuery({ days, limit })}`),

  /** Courts suggested for the current user (their most-booked sport, courts they haven't tried first). */
  listRecommendedCourts: (token: string, limit?: number) =>
    request<Court[]>(`/courts/recommended${buildQuery({ limit })}`, {}, token),

  // "Find a partner" — open games and join requests
  /** Other players' reservations open to join ("find a partner"). */
  listOpenGames: (token: string) => request<OpenGame[]>("/reservations/open", {}, token),

  /** Owner: opens/closes their reservation to join requests, with an optional note. */
  setReservationOpen: (token: string, reservationId: string, payload: { open_to_join: boolean; open_note?: string }) =>
    request<Reservation>(`/reservations/${reservationId}/open`, { method: "PATCH", body: JSON.stringify(payload) }, token),

  /** Owner: join requests on their reservation. */
  listJoinRequests: (token: string, reservationId: string) =>
    request<JoinRequest[]>(`/reservations/${reservationId}/join-requests`, {}, token),

  /** Asks to join an open game, with an optional note. */
  requestToJoin: (token: string, reservationId: string, note?: string) =>
    request<JoinRequest>(
      `/reservations/${reservationId}/join-requests`,
      { method: "POST", body: JSON.stringify({ note }) },
      token,
    ),

  /** Owner: accepts a join request; the requester becomes a guest. */
  acceptJoinRequest: (token: string, reservationId: string, requestId: string) =>
    request<ReservationGuest>(`/reservations/${reservationId}/join-requests/${requestId}/accept`, { method: "POST" }, token),

  /** Owner: declines a join request. */
  declineJoinRequest: (token: string, reservationId: string, requestId: string) =>
    request<JoinRequest>(`/reservations/${reservationId}/join-requests/${requestId}/decline`, { method: "POST" }, token),

  /** Join requests the current user has sent. */
  listMyJoinRequests: (token: string) => request<JoinRequestWithReservation[]>("/reservations/join-requests/mine", {}, token),

  /** Players the current user has played with most often. */
  listFrequentTeammates: (token: string, limit?: number) =>
    request<Teammate[]>(`/reservations/frequent-teammates${buildQuery({ limit })}`, {}, token),

  // Calendar export
  /** Downloads one reservation as an `.ics` calendar file. */
  downloadReservationIcs: (token: string, reservationId: string, filename: string) =>
    downloadAuthedFile(`/reservations/${reservationId}/ics`, token, filename),

  /** Issues the token for the user's personal calendar-feed URL (see `getCalendarFeedUrl`). */
  issueCalendarToken: (token: string) => request<CalendarToken>("/auth/me/calendar-token", { method: "POST" }, token),

  /** Builds the subscribable `.ics` feed URL for a calendar token — synchronous, makes no request. */
  getCalendarFeedUrl: (calendarToken: string) =>
    `${API_URL}/reservations/calendar.ics?token=${encodeURIComponent(calendarToken)}`,

  // Cost split
  /** How the reservation's price splits between the owner and guests. */
  splitReservationCost: (token: string, reservationId: string) =>
    request<ReservationSplit>(`/reservations/${reservationId}/split`, {}, token),

  // Review helpfulness
  /** Toggles the current user's "helpful" vote on a review. */
  toggleReviewHelpful: (token: string, reviewId: string) =>
    request<Review>(`/reviews/${reviewId}/helpful`, { method: "POST" }, token),

  // Review comments
  /** Comments under a review. */
  listReviewComments: (token: string, reviewId: string) =>
    request<ReviewComment[]>(`/reviews/${reviewId}/comments`, {}, token),

  /** Comments on a review. */
  addReviewComment: (token: string, reviewId: string, body: string) =>
    request<ReviewComment>(`/reviews/${reviewId}/comments`, { method: "POST", body: JSON.stringify({ body }) }, token),

  /** Deletes a review comment. */
  deleteReviewComment: (token: string, reviewId: string, commentId: string) =>
    request<void>(`/reviews/${reviewId}/comments/${commentId}`, { method: "DELETE" }, token),

  // Player profiles + follow
  /** A player's public profile; `stats` is null when the profile is private and not the caller's own. */
  getPlayerProfile: (token: string, userId: string) =>
    request<PlayerProfile>(`/users/${userId}/profile`, {}, token),

  /** Updates the current user's bio and/or profile visibility. */
  updateMyProfile: (token: string, payload: { bio?: string | null; profile_public?: boolean }) =>
    request<PlayerProfile>("/users/me/profile", { method: "PUT", body: JSON.stringify(payload) }, token),

  /** Follows a player. */
  followPlayer: (token: string, userId: string) =>
    request<void>(`/users/${userId}/follow`, { method: "POST" }, token),

  /** Unfollows a player. */
  unfollowPlayer: (token: string, userId: string) =>
    request<void>(`/users/${userId}/follow`, { method: "DELETE" }, token),

  /** Who follows the given player. */
  listFollowers: (token: string, userId: string) =>
    request<FollowerEntry[]>(`/users/${userId}/followers`, {}, token),

  /** Whom the given player follows. */
  listFollowing: (token: string, userId: string) =>
    request<FollowerEntry[]>(`/users/${userId}/following`, {}, token),

  // Chat
  /** The current user's chat conversations with unread counts (ADR-004). */
  listConversations: (token: string) => request<Conversation[]>("/conversations", {}, token),

  /** Gets or creates the DM conversation with another user. */
  openDirectMessage: (token: string, userId: string) =>
    request<Conversation>(`/chat/dm/${userId}`, { method: "POST" }, token),

  /** Gets the group chat of a reservation (owner + guests). */
  openReservationChat: (token: string, reservationId: string) =>
    request<Conversation>(`/reservations/${reservationId}/chat`, {}, token),

  /** Messages of one conversation. */
  listMessages: (token: string, conversationId: string) =>
    request<Message[]>(`/conversations/${conversationId}/messages`, {}, token),

  /** Posts a text message; other participants get it live over the chat WebSocket. */
  sendMessage: (token: string, conversationId: string, body: string) =>
    request<Message>(`/conversations/${conversationId}/messages`, { method: "POST", body: JSON.stringify({ body }) }, token),

  /** Posts an image message (multipart) with an optional caption. */
  sendMessageImage: (token: string, conversationId: string, file: File | Blob, body?: string) => {
    const formData = new FormData()
    formData.append("file", file, "chat.jpg")
    if (body) formData.append("body", body)
    return request<Message>(`/conversations/${conversationId}/messages/image`, { method: "POST", body: formData }, token)
  },

  /** Deletes (soft-deletes) one of the user's messages. */
  deleteMessage: (token: string, conversationId: string, messageId: string) =>
    request<void>(`/conversations/${conversationId}/messages/${messageId}`, { method: "DELETE" }, token),

  /** Adds or removes the current user's emoji reaction on a message. */
  toggleMessageReaction: (token: string, conversationId: string, messageId: string, emoji: string) =>
    request<Message>(
      `/conversations/${conversationId}/messages/${messageId}/reactions`,
      { method: "POST", body: JSON.stringify({ emoji }) },
      token,
    ),

  // Teams
  /** Creates a team owned by the current user. */
  createTeam: (token: string, payload: { name: string; sport_type?: SportType; description?: string }) =>
    request<Team>("/teams", { method: "POST", body: JSON.stringify(payload) }, token),

  /** Teams the current user belongs to. */
  listMyTeams: (token: string) => request<Team[]>("/teams/mine", {}, token),

  /** One team with its members and the caller's role. */
  getTeam: (token: string, teamId: string) => request<Team>(`/teams/${teamId}`, {}, token),

  /** Gets the team's group chat. */
  openTeamChat: (token: string, teamId: string) => request<Conversation>(`/teams/${teamId}/chat`, {}, token),

  /** Adds a player to a team by user id or email (`PlayerTarget`). */
  addTeamMember: (token: string, teamId: string, target: PlayerTarget) =>
    request<Team>(`/teams/${teamId}/members`, { method: "POST", body: JSON.stringify(playerTargetBody(target)) }, token),

  /** Searches players by name for invites and the directory. */
  searchPlayers: (token: string, q: string, options?: { limit?: number; offset?: number }) =>
    request<PlayerSearchResult[]>(
      `/users/search${buildQuery({ q, limit: options?.limit, offset: options?.offset })}`,
      {},
      token,
    ),

  /** Removes a member (or leaves the team when it's the caller). */
  removeTeamMember: (token: string, teamId: string, userId: string) =>
    request<Team>(`/teams/${teamId}/members/${userId}`, { method: "DELETE" }, token),

  /** Changes a member's team role. */
  setTeamMemberRole: (token: string, teamId: string, userId: string, role: TeamRole) =>
    request<Team>(`/teams/${teamId}/members/${userId}/role`, { method: "PATCH", body: JSON.stringify({ role }) }, token),

  /** Deletes a team. */
  deleteTeam: (token: string, teamId: string) => request<void>(`/teams/${teamId}`, { method: "DELETE" }, token),

  /** Updates a team's name, sport, description or public visibility. */
  updateTeam: (
    token: string,
    teamId: string,
    payload: { name?: string; sport_type?: SportType | null; description?: string | null; is_public?: boolean },
  ) => request<Team>(`/teams/${teamId}`, { method: "PATCH", body: JSON.stringify(payload) }, token),

  /** Uploads the team's avatar (multipart). */
  uploadTeamAvatar: (token: string, teamId: string, file: File | Blob) => {
    const formData = new FormData()
    formData.append("file", file, "avatar.jpg")
    return request<Team>(`/teams/${teamId}/avatar`, { method: "POST", body: formData }, token)
  },

  /** Public teams, filterable by name and sport, paginated. */
  discoverTeams: (token: string, options: { q?: string; sport?: SportType; limit?: number; offset?: number } = {}) =>
    request<TeamSummary[]>(`/teams/discover${buildQuery(options)}`, {}, token),

  /** Team join requests the current user has sent. */
  listMyTeamJoinRequests: (token: string) => request<TeamJoinRequestEntry[]>("/teams/join-requests/mine", {}, token),

  /** Asks to join a public team. */
  requestToJoinTeam: (token: string, teamId: string) =>
    request<TeamJoinRequestEntry>(`/teams/${teamId}/join-requests`, { method: "POST" }, token),

  /** Withdraws the caller's pending team join request. */
  cancelTeamJoinRequest: (token: string, teamId: string, requestId: string) =>
    request<void>(`/teams/${teamId}/join-requests/${requestId}`, { method: "DELETE" }, token),

  /** Join requests waiting on a team (for its owner or captains). */
  listTeamJoinRequests: (token: string, teamId: string) =>
    request<TeamJoinRequestEntry[]>(`/teams/${teamId}/join-requests`, {}, token),

  /** Accepts a team join request; resolves to the updated team. */
  acceptTeamJoinRequest: (token: string, teamId: string, requestId: string) =>
    request<Team>(`/teams/${teamId}/join-requests/${requestId}/accept`, { method: "POST" }, token),

  /** Declines a team join request. */
  declineTeamJoinRequest: (token: string, teamId: string, requestId: string) =>
    request<TeamJoinRequestEntry>(`/teams/${teamId}/join-requests/${requestId}/decline`, { method: "POST" }, token),

  // Skill rating
  /** Reports a played reservation's winner (`null` = draw), feeding the skill ratings. */
  reportMatchResult: (token: string, reservationId: string, winnerUserId: string | null) =>
    request<MatchResult>(
      `/reservations/${reservationId}/result`,
      { method: "POST", body: JSON.stringify({ winner_user_id: winnerUserId }) },
      token,
    ),

  /** The current user's skill rating per sport. */
  getMyRatings: (token: string) => request<SkillRatingEntry[]>("/ratings/me", {}, token),

  /** Players ranked by skill rating in one sport. */
  getRatingLeaderboard: (token: string, sport: SportType, limit?: number) =>
    request<RatingLeaderboardEntry[]>(`/ratings/leaderboard${buildQuery({ sport, limit })}`, {}, token),

  // Seasonal challenges
  /** Seasonal challenges. */
  listChallenges: (token: string) => request<Challenge[]>("/challenges", {}, token),

  /** Every challenge with the current user's progress. */
  listMyChallengeProgress: (token: string) => request<ChallengeProgress[]>("/challenges/mine", {}, token),

  /** Venue staff: creates a seasonal challenge. */
  createChallenge: (
    token: string,
    payload: {
      title: string
      description: string
      sport_type?: SportType
      metric: ChallengeMetric
      target: number
      starts_at: string
      ends_at: string
    },
  ) => request<Challenge>("/challenges", { method: "POST", body: JSON.stringify(payload) }, token),

  // Activity feed
  /** Recent activity of the players the current user follows, paginated. */
  getActivityFeed: (token: string, limit?: number, offset?: number) =>
    request<ActivityEvent[]>(`/activity/feed${buildQuery({ limit, offset })}`, {}, token),

  // Venues (ADR-008) and their opening hours (ADR-009)
  /** Venues (ADR-008), public; `includeInactive` needs an admin token (403 otherwise). */
  listVenues: (token?: string | null, includeInactive = false) =>
    request<Venue[]>(`/venues${buildQuery({ include_inactive: includeInactive || undefined })}`, {}, token ?? undefined),

  /** Venue staff: the venues they manage. */
  listMyVenues: (token: string) => request<Venue[]>("/venues/mine", {}, token),

  /** Admin only: creates a venue. */
  createVenue: (token: string, payload: { name: string; address?: string; description?: string }) =>
    request<Venue>("/venues", { method: "POST", body: JSON.stringify(payload) }, token),

  /** Admin only: updates a venue (including deactivating it). */
  updateVenue: (
    token: string,
    id: string,
    payload: Partial<{ name: string; address: string | null; description: string | null; active: boolean }>,
  ) => request<Venue>(`/venues/${id}`, { method: "PATCH", body: JSON.stringify(payload) }, token),

  /** Venue staff: the managers assigned to a venue. */
  listVenueManagers: (token: string, venueId: string) =>
    request<VenueManagerEntry[]>(`/venues/${venueId}/managers`, {}, token),

  /** Admin only: assigns a user as a manager of the venue; resolves to the updated manager list. */
  assignVenueManager: (token: string, venueId: string, userId: string) =>
    request<VenueManagerEntry[]>(`/venues/${venueId}/managers/${userId}`, { method: "PUT" }, token),

  /** Admin only: removes a manager from a venue. */
  unassignVenueManager: (token: string, venueId: string, userId: string) =>
    request<void>(`/venues/${venueId}/managers/${userId}`, { method: "DELETE" }, token),

  /** A venue's weekly opening hours (ADR-009, BR-04), public. */
  getOpeningHours: (venueId: string) => request<OpeningHoursDay[]>(`/venues/${venueId}/opening-hours`),

  /** Venue staff: replaces the venue's whole weekly opening-hours table. */
  setOpeningHours: (token: string, venueId: string, days: OpeningHoursDay[]) =>
    request<OpeningHoursDay[]>(`/venues/${venueId}/opening-hours`, { method: "PUT", body: JSON.stringify({ days }) }, token),

  // Court rates (ADR-009)
  /** A court's time-of-week rate rules (ADR-009), public. */
  getPriceRules: (courtId: string) => request<PriceRule[]>(`/courts/${courtId}/price-rules`),

  /** Venue staff: replaces a court's whole rate table. */
  setPriceRules: (token: string, courtId: string, rules: PriceRule[]) =>
    request<PriceRule[]>(`/courts/${courtId}/price-rules`, { method: "PUT", body: JSON.stringify({ rules }) }, token),

  /** What booking the interval would cost (`price_total` null when the court has no price), public. */
  getPriceQuote: (courtId: string, startTime: string, endTime: string) =>
    request<PriceQuote>(`/courts/${courtId}/quote${buildQuery({ start_time: startTime, end_time: endTime })}`),

  // Payments (ADR-010)
  /** Charges the reservation's quoted price online (ADR-010). Fails with 402 if declined; `decline` asks the mock gateway to decline, for testing. */
  payReservation: (token: string, reservationId: string, decline = false) =>
    request<Payment>(`/reservations/${reservationId}/payments`, { method: "POST", body: JSON.stringify({ decline }) }, token),

  /** Venue staff: records that the reservation was paid in cash at the desk. */
  recordCashPayment: (token: string, reservationId: string) =>
    request<Payment>(`/reservations/${reservationId}/payments/cash`, { method: "POST" }, token),

  /** Payment history of one reservation. */
  listReservationPayments: (token: string, reservationId: string) =>
    request<Payment[]>(`/reservations/${reservationId}/payments`, {}, token),

  /** Venue staff: payments on the venues they manage (all for an admin), newest first, filterable by status, paginated. */
  listPayments: (token: string, status?: PaymentStatus, options: { limit?: number; offset?: number } = {}) =>
    request<PaymentAdmin[]>(`/payments${buildQuery({ status, ...options })}`, {}, token),

  /** Venue staff: records that a released reservation's cash (a CASH payment in REFUND_PENDING) was handed back at the desk; 409 otherwise. */
  handBackCash: (token: string, paymentId: string) =>
    request<PaymentAdmin>(`/payments/${paymentId}/cash-refund`, { method: "POST" }, token),

  /** Venue staff: retries a `REFUND_FAILED` online refund. */
  retryRefund: (token: string, paymentId: string) =>
    request<PaymentAdmin>(`/payments/${paymentId}/retry-refund`, { method: "POST" }, token),

  // Audit log (ADR-007)
  /** Venue staff: the audit log (ADR-007) of data changes, filterable by entity, actor and action, paginated. */
  listAuditLog: (
    token: string,
    filters: { entity_type?: string; entity_id?: string; actor_id?: string; action?: AuditAction; limit?: number; offset?: number } = {},
  ) => request<AuditLogEntry[]>(`/admin/audit-log${buildQuery(filters)}`, {}, token),
}
