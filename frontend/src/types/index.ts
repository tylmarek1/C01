/** Hand-maintained TypeScript mirrors of the backend's Pydantic response
 * schemas (there is no OpenAPI codegen — a backend schema change must be
 * copied here by hand). Timestamps are ISO-8601 strings, ids are UUID strings. */
/** Account role. VENUE_MANAGER is scoped to the venues they're assigned to (ADR-008); ADMIN can do everything. */
export type UserRole = "PLAYER" | "VENUE_MANAGER" | "ADMIN"
/** Sports a court can be built for. */
export type SportType = "TENNIS" | "VOLLEYBALL" | "BADMINTON"
/** Reservation lifecycle states (BR-09). PENDING, PENDING_APPROVAL, CONFIRMED and CHECKED_IN hold the court (BR-02); the rest are terminal. */
export type ReservationStatus =
  | "PENDING"
  | "PENDING_APPROVAL"
  | "CONFIRMED"
  | "CHECKED_IN"
  | "COMPLETED"
  | "CANCELLED"
  | "EXPIRED"
  | "REJECTED"
  | "NO_SHOW"
/** Waitlist entry state: OFFERED means the slot freed up and the player may accept it until `offer_expires_at`. */
export type WaitlistStatus = "WAITING" | "OFFERED" | "ACCEPTED" | "EXPIRED" | "CANCELLED"
/** State of a request to join someone's open game. */
export type JoinRequestStatus = "PENDING" | "ACCEPTED" | "DECLINED" | "CANCELLED"
/** Chat conversation types: direct message, a reservation's group chat, or a team chat. */
export type ConversationKind = "DM" | "RESERVATION" | "TEAM"
/** Facilities a court can list (see `lib/amenities.ts` for icons and labels). */
export type Amenity =
  | "LIGHTING"
  | "PARKING"
  | "SHOWERS"
  | "LOCKERS"
  | "EQUIPMENT_RENTAL"
  | "SEATING"
  | "WHEELCHAIR_ACCESSIBLE"
  | "CAFE"
/** Every kind of notification the backend sends; users mute them by type (grouped in `lib/notification-categories.ts`). */
export type NotificationType =
  | "RESERVATION_CREATED"
  | "RESERVATION_CONFIRMED"
  | "RESERVATION_CANCELLED"
  | "RESERVATION_CHANGED"
  | "RESERVATION_REMINDER"
  | "RESERVATION_EXPIRED"
  | "RESERVATION_REJECTED"
  | "APPROVAL_REQUESTED"
  | "FACILITY_UNAVAILABLE"
  | "WAITLIST_JOINED"
  | "WAITLIST_SLOT_OFFERED"
  | "ACHIEVEMENT_UNLOCKED"
  | "JOIN_REQUEST_RECEIVED"
  | "JOIN_REQUEST_ACCEPTED"
  | "JOIN_REQUEST_DECLINED"
  | "NEW_FOLLOWER"
  | "TEAM_MEMBER_ADDED"
  | "MATCH_RESULT_REPORTED"
  | "CHALLENGE_COMPLETED"
  | "TEAM_JOIN_REQUEST_RECEIVED"
  | "TEAM_JOIN_REQUEST_ACCEPTED"
  | "TEAM_JOIN_REQUEST_DECLINED"
  | "PAYMENT_RECEIVED"
  | "PAYMENT_REFUNDED"
  | "REFUND_FAILED"
/** Entries in a reservation's history: one per lifecycle transition (SUBMITTED = PENDING → PENDING_APPROVAL), plus TIME_CHANGED for a reschedule. */
export type ReservationEventType =
  | "CREATED"
  | "SUBMITTED"
  | "CONFIRMED"
  | "CHECKED_IN"
  | "COMPLETED"
  | "CANCELLED"
  | "EXPIRED"
  | "REJECTED"
  | "NO_SHOW"
  | "TIME_CHANGED"

/** Public view of an account, as embedded in most responses. */
export interface User {
  id: string
  name: string
  email: string
  role: UserRole
  avatar_url: string | null
}

/** A user as listed in the staff user-management table. */
export interface UserAdmin extends User {
  created_at: string
  active_reservation_count: number
  no_show_count: number
}

/** One gallery picture of a court; `url` is server-relative (pass through `assetUrl`). */
export interface CourtImage {
  id: string
  url: string
  position: number
}

/** A bookable court of a venue. `requires_approval` courts send confirmed bookings to the approval queue (OP-03); `price_per_hour` is the flat fallback price, `average_rating`/`review_count` are aggregated from reviews. */
export interface Court {
  id: string
  name: string
  venue_id: string
  sport_type: SportType
  indoor: boolean
  active: boolean
  requires_approval: boolean
  description: string | null
  image_url: string | null
  amenities: Amenity[]
  price_per_hour: number | null
  average_rating: number | null
  review_count: number
  images: CourtImage[]
}

/** A player's booking of one court for `[start_time, end_time)` (BR-01). `hold_expires_at` is set while PENDING (BR-06), `approval_expires_at` while PENDING_APPROVAL (REQ-10); `series_id` links weekly-series bookings. */
export interface Reservation {
  id: string
  court: Court
  start_time: string
  end_time: string
  status: ReservationStatus
  hold_expires_at: string | null
  approval_expires_at: string | null
  series_id: string | null
  open_to_join: boolean
  open_note: string | null
  /** Quoted when booked (ADR-009); null when the court publishes no price. */
  price_total: number | null
  /** Latest payment's status (ADR-010); only filled in by list endpoints. */
  payment_status?: PaymentStatus | null
  created_at: string
}

/** Staff view of a reservation, with its owner and guests. */
export interface ReservationAdmin extends Reservation {
  user: User
  guests: ReservationGuest[]
}

/** One audit-trail entry of a reservation's history; `actor` is null for system actions (e.g. expiry). */
export interface ReservationEvent {
  id: string
  event_type: ReservationEventType
  actor_id: string | null
  actor: User | null
  note: string | null
  created_at: string
}

/** Outcome of booking a weekly series: what got booked and which week offsets failed. */
export interface ReservationSeriesResult {
  series_id: string
  requested_occurrences: number
  booked: Reservation[]
  failed_weeks: number[]
}

/** An interval during which a court is not bookable: a blocking reservation (with its `status`) or a facility block (with its `reason`). */
export interface BusySlot {
  start_time: string
  end_time: string
  source: "RESERVATION" | "FACILITY_BLOCK"
  status: ReservationStatus | null
  reason: string | null
}

/** One court's day (OP-02): opening and closing instants plus the busy intervals. */
export interface CourtAvailability {
  court_id: string
  date: string
  opens_at: string
  closes_at: string
  /** The venue is closed that day (opens_at === closes_at). */
  closed: boolean
  busy: BusySlot[]
}

/** A player's place in the queue for a taken slot. */
export interface WaitlistEntry {
  id: string
  court: Court
  start_time: string
  end_time: string
  status: WaitlistStatus
  offer_expires_at: string | null
  created_at: string
}

/** A manager-imposed closure of a court (BR-08); `series_id` links weekly repeats. */
export interface FacilityBlock {
  id: string
  court: Court
  start_time: string
  end_time: string
  reason: string
  created_at: string
  series_id: string | null
}

/** An in-app notification; unread while `read_at` is null. */
export interface Notification {
  id: string
  type: NotificationType
  title: string
  message: string
  read_at: string | null
  created_at: string
}

/** A photo attached to a review (server-relative `url`). */
export interface ReviewImage {
  id: string
  url: string
}

/** A player's 1–5 star review of a court, tied to one of their reservations, with an optional manager reply. */
export interface Review {
  id: string
  court_id: string
  reservation_id: string
  rating: number
  comment: string | null
  created_at: string
  user: User
  manager_reply: string | null
  manager_reply_at: string | null
  helpful_count: number
  voted_helpful_by_me: boolean
  images: ReviewImage[]
  comment_count: number
}

/** A comment under a review. */
export interface ReviewComment {
  id: string
  user: User
  body: string
  created_at: string
}

/** A player added to someone else's reservation (invited or accepted join request). */
export interface ReservationGuest {
  id: string
  user: User
  created_at: string
}

/** A court with its reservation count (admin stats). */
export interface CourtPopularity {
  court: Court
  reservation_count: number
}

/** Reservations starting in a given hour of the day (admin stats). */
export interface HourlyDemand {
  hour: number
  count: number
}

/** Staff dashboard figures for the venues the caller manages. `status_breakdown` is all-time per status; `no_show_rate` is NO_SHOW / (COMPLETED + NO_SHOW) as a 0–1 ratio. */
export interface AdminStats {
  total_reservations: number
  status_breakdown: Record<string, number>
  no_show_rate: number
  reservations_in_window: number
  window_days: number
  total_users: number
  total_courts: number
  top_courts: CourtPopularity[]
  busiest_hours: HourlyDemand[]
}

/** Login/register result: the JWT and the signed-in user. */
export interface AuthResponse {
  access_token: string
  token_type: string
  user: User
}

/** A badge from the catalogue; `earned_at`/`unlocked` describe the current user. */
export interface Achievement {
  key: string
  title: string
  description: string
  icon: string
  earned_at: string | null
  unlocked: boolean
}

/** The current user's playing statistics. */
export interface PlayerStats {
  completed_reservations: number
  hours_played: number
  distinct_courts_played: number
  sports_played: number
  current_streak_weeks: number
  achievements_unlocked: number
  achievements_total: number
}

/** One row of the activity leaderboard. */
export interface LeaderboardEntry {
  user: User
  completed_reservations: number
  hours_played: number
  rank: number
}

/** A completed game on a player's profile; `result` is null when none was reported. */
export interface RecentMatch {
  reservation_id: string
  court_name: string
  sport_type: SportType
  played_at: string
  opponent: PlayerSearchResult | null
  result: "win" | "loss" | "draw" | null
}

/** Statistics shown on a player profile. */
export interface PlayerProfileStats {
  completed_reservations: number
  distinct_courts_played: number
  sports_played: number
  current_streak_weeks: number
  achievements: Achievement[]
  ratings: SkillRatingEntry[]
  recent_matches: RecentMatch[]
}

/** A player's profile page data; `stats` is null when the profile is private and not the viewer's own. */
export interface PlayerProfile {
  user: User
  bio: string | null
  profile_public: boolean
  is_self: boolean
  is_following: boolean
  followers_count: number
  following_count: number
  stats: PlayerProfileStats | null
}

/** A follower or followee with when the follow happened. */
export interface FollowerEntry {
  user: User
  followed_at: string
}

/** Minimal player card from search (and opponents in recent matches). */
export interface PlayerSearchResult {
  id: string
  name: string
  avatar_url: string | null
}

/** Aggregated emoji reaction on a message. */
export interface MessageReaction {
  emoji: string
  count: number
  reacted_by_me: boolean
}

/** A chat message; `deleted_at` set means it was deleted and should render as removed. */
export interface Message {
  id: string
  conversation_id: string
  sender: User
  body: string
  image_url: string | null
  deleted_at: string | null
  created_at: string
  reactions: MessageReaction[]
}

/** A chat conversation with its participants, last message and the caller's unread count. */
export interface Conversation {
  id: string
  kind: ConversationKind
  participants: User[]
  last_message: Message | null
  unread_count: number
  created_at: string
}

/** Role within a team: OWNER (one, the creator), CAPTAIN (manages members and join requests), MEMBER. */
export type TeamRole = "OWNER" | "CAPTAIN" | "MEMBER"
/** State of a request to join a team. */
export type TeamJoinRequestStatus = "PENDING" | "ACCEPTED" | "DECLINED" | "CANCELLED"

/** A team member with their role. */
export interface TeamMemberEntry {
  user: User
  role: TeamRole
  joined_at: string
}

/** Full team view for members, including the caller's own role. */
export interface Team {
  id: string
  name: string
  sport_type: SportType | null
  description: string | null
  avatar_url: string | null
  is_public: boolean
  created_by: string
  created_at: string
  members: TeamMemberEntry[]
  my_role: TeamRole
}

/** Team card for discovery listings. */
export interface TeamSummary {
  id: string
  name: string
  sport_type: SportType | null
  description: string | null
  avatar_url: string | null
  member_count: number
}

/** A request to join a team. */
export interface TeamJoinRequestEntry {
  id: string
  team_id: string
  user: User
  status: TeamJoinRequestStatus
  created_at: string
}

/** What a seasonal challenge counts. */
export type ChallengeMetric = "RESERVATIONS_COMPLETED" | "COURTS_PLAYED" | "GUESTS_INVITED" | "REVIEWS_WRITTEN"

/** A seasonal challenge: reach `target` of `metric` between `starts_at` and `ends_at`. */
export interface Challenge {
  id: string
  title: string
  description: string
  sport_type: SportType | null
  metric: ChallengeMetric
  target: number
  starts_at: string
  ends_at: string
  created_by: string
  completed_count: number
}

/** A challenge with the current user's progress towards it. */
export interface ChallengeProgress extends Challenge {
  progress: number
  completed: boolean
  completed_at: string | null
}

/** Kinds of entries in the social activity feed. */
export type ActivityEventType =
  | "FOLLOWED_PLAYER"
  | "JOINED_TEAM"
  | "MATCH_RESULT"
  | "CHALLENGE_COMPLETED"
  | "ACHIEVEMENT_UNLOCKED"
  | "OPENED_GAME"

/** One feed entry; `payload` holds type-specific display fields. */
export interface ActivityEvent {
  id: string
  user: User
  type: ActivityEventType
  payload: Record<string, string>
  created_at: string
}

/** A reported game outcome; `winner_user_id` null means a draw. */
export interface MatchResult {
  id: string
  reservation_id: string
  reported_by: string
  winner_user_id: string | null
  created_at: string
}

/** A player's skill rating in one sport. */
export interface SkillRatingEntry {
  sport_type: SportType
  rating: number
  matches_played: number
}

/** One row of a sport's skill-rating leaderboard. */
export interface RatingLeaderboardEntry {
  user: User
  sport_type: SportType
  rating: number
  matches_played: number
  rank: number
}

/** A request to join an open game. */
export interface JoinRequest {
  id: string
  user: User
  status: JoinRequestStatus
  note: string | null
  created_at: string
}

/** A join request the current user sent, with the reservation it targets. */
export interface JoinRequestWithReservation extends JoinRequest {
  reservation_id: string
}

/** Someone's reservation that is open to join, with the owner and spots left. */
export interface OpenGame extends Reservation {
  user: User
  spots_left: number
}

/** A player the current user has played with, and how often. */
export interface Teammate {
  user: User
  games_together: number
}

/** One participant's share of a reservation's price. */
export interface ReservationSplitParticipant {
  user: User
  share: number
}

/** How a reservation's price splits between its participants; amounts are null when the court has no price. */
export interface ReservationSplit {
  total_cost: number | null
  currency_note: string
  duration_hours: number
  participant_count: number
  per_person: number | null
  participants: ReservationSplitParticipant[]
}

/** Secret token for the personal `.ics` calendar feed URL. */
export interface CalendarToken {
  calendar_token: string
}

/** Occupancy of one weekday × hour cell (`day_of_week` 0 = Monday); `occupancy` is booked/possible. */
export interface CourtUtilizationCell {
  day_of_week: number
  hour: number
  booked_count: number
  possible_count: number
  occupancy: number
}

/** Weekday × hour occupancy heatmap of one court over `days_analyzed` days. */
export interface CourtUtilization {
  court_id: string
  days_analyzed: number
  cells: CourtUtilizationCell[]
}

/** A sports venue that owns courts and has its own managers and opening hours (ADR-008). */
export interface Venue {
  id: string
  name: string
  address: string | null
  description: string | null
  active: boolean
  court_count: number
}

/** A user assigned as a manager of a venue. */
export interface VenueManagerEntry {
  user: User
  created_at: string
}

/** 0 = Monday … 6 = Sunday; times are venue-local "HH:MM" ("24:00" = midnight). */
export interface OpeningHoursDay {
  weekday: number
  opens_at: string
  closes_at: string
}

/** A court rate (ADR-009): `price_per_hour` for venue-local `starts_at`–`ends_at` ("HH:MM") on `weekday` (0 = Monday). */
export interface PriceRule {
  weekday: number
  starts_at: string
  ends_at: string
  price_per_hour: number
}

/** Price of a prospective booking; `price_total` is null when the court publishes no price. */
export interface PriceQuote {
  court_id: string
  start_time: string
  end_time: string
  price_total: number | null
}

/** Payment lifecycle (ADR-010): PENDING → PAID or FAILED; when the reservation is released the money goes back via REFUND_PENDING → REFUNDED, or REFUND_FAILED (retryable). */
export type PaymentStatus = "PENDING" | "PAID" | "FAILED" | "REFUND_PENDING" | "REFUNDED" | "REFUND_FAILED"
/** How a payment was made: through the (mock) online gateway or in cash at the desk. */
export type PaymentMethod = "ONLINE" | "CASH"

/** One payment attempt for a reservation. */
export interface Payment {
  id: string
  reservation_id: string
  amount: number
  currency: string
  method: PaymentMethod
  status: PaymentStatus
  provider: string | null
  failure_reason: string | null
  created_at: string
  paid_at: string | null
  refunded_at: string | null
}

/** Staff view of a payment, with its reservation and how many refunds were attempted. */
export interface PaymentAdmin extends Payment {
  reservation: {
    id: string
    court: Court
    user: User
    start_time: string
    end_time: string
    status: ReservationStatus
  }
  refund_attempts: number
}

/** Kind of data change recorded in the audit log. */
export type AuditAction = "CREATE" | "UPDATE" | "DELETE"

/** One audit-log row (ADR-007): who changed which entity and how; `changes` maps a field to `[old, new]`. */
export interface AuditLogEntry {
  id: string
  created_at: string
  actor: User | null
  request_id: string | null
  action: AuditAction
  entity_type: string
  entity_id: string
  changes: Record<string, [unknown, unknown]>
}
