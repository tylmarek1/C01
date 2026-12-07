<!-- Generováno skriptem docs/wiki/gen-code-reference.py z docstringů v kódu. Neupravujte ručně: upravte docstring v kódu a skript spusťte znovu. -->

# Frontend: stránky, komponenty, hooky a funkce

[← Domů](README.md) · [API: endpointy](07-api.md) · [Backend](08-backend.md)

Celé `frontend/src/` kromě překladových tabulek (`locales/`). U každého souboru jeho úvodní komentář, pak každá exportovaná deklarace a každá funkce na nejvyšší úrovni s odkazem na řádek a JSDoc.

Zdokumentováno **430 z 430** (100 %).


## Vstup a routování


### `App.tsx`

[Zdrojový soubor](../../frontend/src/App.tsx)


Route table of the single-page app.


- **[`function App()`](../../frontend/src/App.tsx#L39)**


  Top-level routes in three layout groups: public pages (`AppLayout`; login/register redirect away when already signed in), the court catalogue (`AdaptiveLayout`, readable signed in or out) and the signed-in app under `/app` (`AppShellLayout`, each page behind `ProtectedRoute`; `/app/admin` additionally requires VENUE_MANAGER or ADMIN). Unknown paths render the 404 page.



### `main.tsx`

[Zdrojový soubor](../../frontend/src/main.tsx)


Browser entry point: mounts &lt;App&gt; into `#root` inside the global providers. Order matters — i18n sits inside the router, auth inside i18n and the query client, so every page can use routing, `t()`, `useAuth()` and queries.



## Knihovna (lib/): API klient, dotazy, formátování, i18n


### `lib/amenities.ts`

[Zdrojový soubor](../../frontend/src/lib/amenities.ts)


Court amenities: the canonical order, an icon per amenity and their localized names.


- **[`export const ALL_AMENITIES: Amenity[]`](../../frontend/src/lib/amenities.ts#L9)**


  Every amenity in display order (filters, the court editor). Must list each `Amenity` value.


- **[`export const AMENITY_ICON: Record<Amenity, LucideIcon>`](../../frontend/src/lib/amenities.ts#L21)**


  Lucide icon shown next to each amenity.


- **[`export function useAmenityLabels(): Record<Amenity, string>`](../../frontend/src/lib/amenities.ts#L33)**


  Localized amenity display names — read live from the current language.



### `lib/api.ts`

[Zdrojový soubor](../../frontend/src/lib/api.ts)


Typed client for the Courtly REST API.

Every backend call in the app goes through `api` (wrapped in TanStack Query hooks by the callers — never raw `fetch()` from a component). Responses are cast to the hand-maintained types in `@/types`; nothing validates them at runtime, so a backend schema change must be mirrored there by hand. Any non-2xx response is thrown as an {@link ApiError}. Methods that take a `token` send it as a `Bearer` JWT (ADR-003); the role named in a method's comment is what the backend enforces, the UI only hides what it would refuse.


- **[`export const API_URL`](../../frontend/src/lib/api.ts#L71)**


  Backend origin, from `VITE_API_URL` at build time; defaults to the local dev server.


- **[`export function assetUrl(path: string | null | undefined): string | undefined`](../../frontend/src/lib/api.ts#L76)**


  Absolute URL for an uploaded asset: the backend returns server-relative paths (`/static/...`), which must be prefixed with `API_URL` to load from the frontend's origin. Absolute URLs pass through; empty input gives `undefined`.


- **[`export class ApiError extends Error`](../../frontend/src/lib/api.ts#L84)**


  A non-2xx API response. `message` is the backend's `detail` text (or the first validation error's `msg` for a 422), falling back to the HTTP status text; callers branch on `status` (e.g. 401 = invalid token, 409 = rule conflict).


- **[`function extractErrorMessage(body: unknown): string | null`](../../frontend/src/lib/api.ts#L96)**


  Pulls a human-readable message out of a FastAPI error body: a string `detail`, or the first entry's `msg` of a validation-error list; `null` otherwise.


- **[`async function request<T>(path: string, options: RequestInit =`](../../frontend/src/lib/api.ts#L118)**


  The one fetch wrapper every `api` method uses.

  Prefixes `API_URL`, sets a JSON `Content-Type` unless the body is `FormData` (the browser must set the multipart boundary itself), and adds the bearer token when given, and aborts after {@link REQUEST_TIMEOUT_MS} (except uploads). Throws {@link ApiError} on a non-2xx status; resolves to `undefined` for 204 No Content, otherwise to the parsed JSON cast to `T` (unchecked).


- **[`async function downloadAuthedFile(path: string, token: string, filename: string): Promise<void>`](../../frontend/src/lib/api.ts#L145)**


  Downloads a file from an authenticated endpoint (the browser can't send an Authorization header via a plain &lt;a href&gt;) by fetching it as a blob and triggering a save through a synthetic anchor click.


- **[`function buildQuery(params: Record<string, string | number | boolean | undefined>): string`](../../frontend/src/lib/api.ts#L167)**


  `?a=1&b=x` from the defined entries of `params` (undefined ones are dropped, so optional filters can be passed straight through); `""` when none are left.


- **[`export type PlayerTarget`](../../frontend/src/lib/api.ts#L179)**


  Shared shape for "add this person" endpoints (guest invite, team member add) now that a player-search result gives us an id directly — email stays as the fallback for a known address without searching.


- **[`function playerTargetBody(target: PlayerTarget):`](../../frontend/src/lib/api.ts#L182)**


  Maps a {@link PlayerTarget} onto the backend's request body (`user_id` or `email`).


- **[`export const api`](../../frontend/src/lib/api.ts#L189)**


  Every backend endpoint the frontend calls, one method each, grouped by area. Each resolves to the response type named in its generic and rejects with {@link ApiError}.



### `lib/auth-context.tsx`

[Zdrojový soubor](../../frontend/src/lib/auth-context.tsx)


Authentication state for the whole app: the JWT (ADR-003), the signed-in user, and login/register/logout. The token persists in `localStorage` under `courtly.token`; the live chat socket follows its lifetime.


- **[`export function AuthProvider({ children }:`](../../frontend/src/lib/auth-context.tsx#L48)**


  Provides {@link useAuth} to the tree.

  On mount with a stored token it validates it against `/auth/me`; only a 401 clears the token. Any other failure keeps the session, sets `sessionUnavailable` and retries every {@link SESSION_RETRY_MS} ms. Whenever the token changes it (dis)connects the chat WebSocket. `login`/`register` store the returned token and user.


- **[`export function useAuth()`](../../frontend/src/lib/auth-context.tsx#L144)**


  The current auth state and actions. Throws when used outside {@link AuthProvider}.



### `lib/booking.ts`

[Zdrojový soubor](../../frontend/src/lib/booking.ts)


Links into the booking page (`/app/book`).


- **[`export function bookingHref(courtId: string, slotStart?: Date): string`](../../frontend/src/lib/booking.ts#L6)**


  Deep link into the booking flow with `court` preselected and, given a slot start, its local `date` and ISO `start` too.



### `lib/chat-socket.ts`

[Zdrojový soubor](../../frontend/src/lib/chat-socket.ts)


The single per-tab chat WebSocket (`/ws/chat`, ADR-004) and a tiny pub/sub over it. The socket authenticates with a first `auth` frame, reconnects with exponential backoff (1 s doubling up to 15 s) while a token is set, and fans valid frames out to `onChatEvent` listeners.


- **[`export type ChatFrame`](../../frontend/src/lib/chat-socket.ts#L33)**


  Any server-to-client frame the chat socket forwards to listeners.


- **[`function wsUrl(): string`](../../frontend/src/lib/chat-socket.ts#L46)**


  `ws(s)://…/ws/chat` derived from `API_URL` (http→ws, https→wss).


- **[`function open(token: string)`](../../frontend/src/lib/chat-socket.ts#L53)**


  Opens a socket, sends the `auth` frame on connect (resetting the backoff), dispatches recognised frames to listeners (malformed ones are ignored), and on close schedules a reconnect unless `disconnectChatSocket` cleared the token.


- **[`export function connectChatSocket(token: string): void`](../../frontend/src/lib/chat-socket.ts#L86)**


  Connects (or reuses) the single per-tab chat socket for this session. Call once the user is authenticated; safe to call repeatedly.


- **[`export function disconnectChatSocket(): void`](../../frontend/src/lib/chat-socket.ts#L99)**


  Closes the socket and stops reconnecting (on logout). Listeners stay registered.


- **[`export function onChatEvent(listener: Listener): () => void`](../../frontend/src/lib/chat-socket.ts#L109)**


  Subscribe to live chat events (new message, delete, reaction). Returns an unsubscribe function.



### `lib/format.ts`

[Zdrojový soubor](../../frontend/src/lib/format.ts)


Date, time, number and currency formatting that follows the UI language. Components format through `useFormatters()`, never `toLocaleString()`.


- **[`export const LOCALE: Record<Lang, string>`](../../frontend/src/lib/format.ts#L9)**


  BCP-47 locale for each UI language — every date/number on screen goes through these so a Czech user never sees English month names.


- **[`export function todayDateString(): string`](../../frontend/src/lib/format.ts#L12)**


  Today as a local `YYYY-MM-DD` (see {@link toDateString}).


- **[`export function toDateString(date: Date): string`](../../frontend/src/lib/format.ts#L19)**


  Local `YYYY-MM-DD` for a Date (what `<input type="date">` and the availability endpoint take) — not `toISOString()`, which is UTC and can be a day off near midnight.


- **[`export function parseDateString(value: string): Date`](../../frontend/src/lib/format.ts#L24)**


  Inverse of {@link toDateString}: local midnight of a `YYYY-MM-DD` string (not UTC, unlike `new Date("YYYY-MM-DD")`).


- **[`export function addDays(date: Date, days: number): Date`](../../frontend/src/lib/format.ts#L30)**


  A copy of `date` moved by `days` calendar days (negative goes back); DST-safe because it uses local date arithmetic.


- **[`export function isSameDay(a: Date, b: Date): boolean`](../../frontend/src/lib/format.ts#L37)**


  Whether two dates fall on the same local calendar day.


- **[`export function startOfDay(date: Date): Date`](../../frontend/src/lib/format.ts#L42)**


  A copy of `date` at local 00:00:00.000.


- **[`function minutesBetween(startIso: string, endIso: string): number`](../../frontend/src/lib/format.ts#L49)**


  Whole minutes from `startIso` to `endIso` (rounded).


- **[`export function formatCurrency(amount: number): string`](../../frontend/src/lib/format.ts#L56)**


  A CZK amount as whole crowns with Czech grouping, e.g. `1 200 Kč` — the same in both UI languages.


- **[`export function useFormatters()`](../../frontend/src/lib/format.ts#L66)**


  Locale-bound formatters for the current UI language.

  Returns a memoized object (rebuilt when the language changes) of functions that accept an ISO string or a `Date`: times, date styles, weekday/month names, ranges, relative times, durations, numbers, percentages and CZK currency. Times are shown in the browser's time zone.



### `lib/i18n.tsx`

[Zdrojový soubor](../../frontend/src/lib/i18n.tsx)


UI translations (EN/CS): language state, `t()` lookup with `{var}` interpolation and ICU-style plurals. The language persists in `localStorage` (`courtly.lang`); keys come from `locales/en.ts`.


- **[`export type Lang`](../../frontend/src/lib/i18n.tsx#L12)**


  Supported UI languages.


- **[`function formatPlurals(text: string, vars: Record<string, string | number>, rules: Intl.PluralRules)`](../../frontend/src/lib/i18n.tsx#L27)**


  Resolves every `{name, plural, ...}` block in `text` using `vars[name]`; a block whose variable is missing/non-numeric, or with no matching nor `other` branch, is left untouched.


- **[`function detectInitialLang(): Lang`](../../frontend/src/lib/i18n.tsx#L38)**


  The saved language, else Czech when the browser language starts with `cs`, else English.


- **[`export function I18nProvider({ children }:`](../../frontend/src/lib/i18n.tsx#L60)**


  Provides {@link useTranslation}; `setLang` persists the choice (best effort).


- **[`export function useTranslation()`](../../frontend/src/lib/i18n.tsx#L94)**


  Current language, `setLang` and the `t()` translator. Throws outside {@link I18nProvider}.



### `lib/image.ts`

[Zdrojový soubor](../../frontend/src/lib/image.ts)


Client-side image preprocessing for uploads (avatars, court/review/chat pictures).


- **[`export async function compressImageFile(file: File, maxDimension = 512, quality = 0.85): Promise<Blob>`](../../frontend/src/lib/image.ts#L10)**


  Downscale + re-encode an image client-side before it ever hits the network — a 12MB phone photo becomes a ~100KB upload instead. The server re-compresses on arrival too, so this is an optimization, not the only safety net.

  Honours EXIF orientation, scales so the longer side is at most `maxDimension` px (never upscales) and re-encodes as JPEG at `quality`. Rejects when the browser has no 2D canvas or the encode fails.



### `lib/notification-categories.ts`

[Zdrojový soubor](../../frontend/src/lib/notification-categories.ts)


User-facing groups of notification types for the mute settings.


- **[`export const NOTIFICATION_CATEGORIES: NotificationCategory[]`](../../frontend/src/lib/notification-categories.ts#L15)**


  The backend mutes/unmutes individual NotificationType values, but toggling 25 of them one by one isn't a settings UI anyone wants — these are the user-facing groups shown instead. Every NotificationType must appear in exactly one group.


- **[`export function useNotificationCategoryLabels(): Record<string,`](../../frontend/src/lib/notification-categories.ts#L48)**


  Localized title + description per category key — read live from the current language.



### `lib/payment-status.ts`

[Zdrojový soubor](../../frontend/src/lib/payment-status.ts)


Presentation and eligibility helpers for payments (ADR-010).


- **[`export const PAYMENT_STATUS_VARIANT: Record<PaymentStatus, BadgeProps["variant"]>`](../../frontend/src/lib/payment-status.ts#L7)**


  Badge tone per payment status — purely visual.


- **[`export const ONLINE_PAYABLE: ReservationStatus[]`](../../frontend/src/lib/payment-status.ts#L19)**


  Reservation statuses in which online payment is offered. Mirrors backend `payments.PAYABLE_STATUSES` — the UI only offers what the API would accept; the backend enforces it.


- **[`export const CASH_PAYABLE: ReservationStatus[]`](../../frontend/src/lib/payment-status.ts#L21)**


  Reservation statuses in which staff may record a cash payment (mirrors backend `payments.CASH_PAYABLE_STATUSES`).


- **[`export const SETTLED: PaymentStatus[]`](../../frontend/src/lib/payment-status.ts#L23)**


  A reservation with one of these latest payments is paid (or being paid/refunded) — no new payment.


- **[`export function usePaymentStatusLabels(): Record<PaymentStatus, string>`](../../frontend/src/lib/payment-status.ts#L26)**


  Localized payment-status names — read live from the current language.


- **[`export function usePaymentMethodLabels(): Record<PaymentMethod, string>`](../../frontend/src/lib/payment-status.ts#L39)**


  Localized payment-method names (online / cash).



### `lib/push.ts`

[Zdrojový soubor](../../frontend/src/lib/push.ts)


Browser side of Web Push (ADR-005): registering `/sw.js`, subscribing with the server's VAPID key and telling the backend about the subscription.


- **[`export function isPushSupported(): boolean`](../../frontend/src/lib/push.ts#L6)**


  Whether this browser can do Web Push at all (service workers + PushManager).


- **[`function urlBase64ToUint8Array(base64Url: string): Uint8Array`](../../frontend/src/lib/push.ts#L12)**


  The browser Push API wants the VAPID public key as a raw Uint8Array, but hands it out (and we store/transmit it) as base64url text.


- **[`export async function getExistingPushSubscription(): Promise<PushSubscription | null>`](../../frontend/src/lib/push.ts#L21)**


  This browser's current push subscription, or `null` when push is unsupported, `/sw.js` isn't registered, or nothing is subscribed.


- **[`export async function subscribeToPush(token: string): Promise<void>`](../../frontend/src/lib/push.ts#L34)**


  Turns on push notifications for the signed-in user in this browser.

  Asks for notification permission, registers `/sw.js`, subscribes with the server's VAPID public key and posts the endpoint + keys to the backend. Throws when push is unsupported, permission is not granted, or the browser returns a subscription without endpoint/keys.


- **[`export async function unsubscribeFromPush(token: string): Promise<void>`](../../frontend/src/lib/push.ts#L60)**


  Unsubscribes this browser (if subscribed) and then removes the subscription on the backend by its endpoint. A no-op when there is none.



### `lib/queries.ts`

[Zdrojový soubor](../../frontend/src/lib/queries.ts)


Shared query hooks for resources read from more than one place (shell badges + a page). Keeping the key + fetcher in one spot means every caller shares one cache entry instead of each inventing its own key.


- **[`export function isVenueStaff(role: string | undefined | null): boolean`](../../frontend/src/lib/queries.ts#L12)**


  Whether a role gets the venue-staff UI (VENUE_MANAGER or ADMIN).


- **[`export function useConversations()`](../../frontend/src/lib/queries.ts#L18)**


  The user's chat conversations (key `["conversations"]`): polled every 30 s and invalidated on every live chat event. Disabled while signed out.


- **[`export function useUnreadChatCount(): number`](../../frontend/src/lib/queries.ts#L32)**


  Total unread chat messages across all conversations (the chat badge); 0 while loading.


- **[`export function useAdminStats(days = 30)`](../../frontend/src/lib/queries.ts#L40)**


  Venue-wide stats. `days` only changes the "created in window" figure — the status breakdown (and so the approval queue size) is all-time. Only fetched for venue staff; polled every 60 s.


- **[`export function usePendingApprovalCount(): number`](../../frontend/src/lib/queries.ts#L51)**


  Requests waiting in the approval queue (`PENDING_APPROVAL`, OP-05) — the admin badge; 0 when unknown.


- **[`export function useMyReservations()`](../../frontend/src/lib/queries.ts#L57)**


  The current user's reservations (key `["reservations"]`), shared by the dashboard and booking pages.


- **[`export function useCourts()`](../../frontend/src/lib/queries.ts#L67)**


  The public list of active courts (key `["courts"]`).


- **[`export function useFavorites()`](../../frontend/src/lib/queries.ts#L72)**


  The current user's favourite courts (key `["favorites-mine"]`).


- **[`export function useManagedVenues()`](../../frontend/src/lib/queries.ts#L83)**


  The venues the current user may manage (ADR-008): every venue (inactive included) for an admin, `/venues/mine` for a venue manager; disabled for players.


- **[`export function useVenuesWithHours()`](../../frontend/src/lib/queries.ts#L96)**


  Every active venue with its weekly opening hours (ADR-009) — public, for the "open now" strip. Returns `null` until the venues and every venue's hours have loaded; both are cached for 5 minutes.



### `lib/query-client.ts`

[Zdrojový soubor](../../frontend/src/lib/query-client.ts)


The app-wide TanStack Query client (provided in `main.tsx`).


- **[`export const queryClient`](../../frontend/src/lib/query-client.ts#L7)**


  Shared query cache. Defaults: one retry on failure, and no refetch on window focus — pages that need fresh data set `refetchInterval` or invalidate after a mutation instead.



### `lib/reservation-status.ts`

[Zdrojový soubor](../../frontend/src/lib/reservation-status.ts)


Presentation helpers for reservation statuses (BR-09 lifecycle): badge tones, active/ended grouping, day grouping and localized labels.


- **[`export const STATUS_VARIANT: Record<ReservationStatus, BadgeProps["variant"]>`](../../frontend/src/lib/reservation-status.ts#L8)**


  Badge tone per status — purely visual, no localization needed.


- **[`export const ACTIVE_STATUSES: ReservationStatus[]`](../../frontend/src/lib/reservation-status.ts#L23)**


  Statuses that still hold the court (mirrors the backend's ACTIVE_RESERVATION_STATUSES — display grouping only, the backend's exclusion constraint is what actually enforces it).


- **[`export const ENDED_STATUSES: ReservationStatus[]`](../../frontend/src/lib/reservation-status.ts#L25)**


  Terminal statuses — the reservation no longer holds its court.


- **[`export const VOIDED_STATUSES: ReservationStatus[]`](../../frontend/src/lib/reservation-status.ts#L28)**


  Terminal statuses reached without the slot ever being played or forfeited (cancelled, expired hold, rejected request) — no split, no chat.


- **[`export const CANCELLABLE_STATUSES: ReservationStatus[]`](../../frontend/src/lib/reservation-status.ts#L31)**


  Statuses that still offer "cancel" (only before the start; mirrors BR-03 — the backend decides, including the player's cutoff for CONFIRMED).


- **[`export const GUEST_STATUSES: ReservationStatus[]`](../../frontend/src/lib/reservation-status.ts#L34)**


  Statuses in which guests can still be invited or managed — mirrors the 409 check in the backend's add-guest endpoint (api/reservations.py).


- **[`export function isActive(reservation: Pick<Reservation, "status">): boolean`](../../frontend/src/lib/reservation-status.ts#L37)**


  Whether the reservation is in a blocking status (BR-02), see {@link ACTIVE_STATUSES}.


- **[`export function isUpcoming(reservation: Pick<Reservation, "status" | "end_time">, now = Date.now()): boolean`](../../frontend/src/lib/reservation-status.ts#L42)**


  Still ahead of us (or in progress) and still holding the court.


- **[`export function groupByDay<T extends`](../../frontend/src/lib/reservation-status.ts#L47)**


  Group a list by local calendar day, keeping input order inside each day.


- **[`export function useStatusLabels(): Record<ReservationStatus, string>`](../../frontend/src/lib/reservation-status.ts#L60)**


  Localized status display names — read live from the current language.



### `lib/slots.ts`

[Zdrojový soubor](../../frontend/src/lib/slots.ts)


Booking-grid logic: which start times a court offers on a day and what state each is in.


- **[`export const MIN_LEAD_MINUTES`](../../frontend/src/lib/slots.ts#L9)**


  BR-05: a new reservation must start at least this many minutes from now.


- **[`export const MAX_ADVANCE_DAYS`](../../frontend/src/lib/slots.ts#L11)**


  BR-05: and at most this many days ahead.


- **[`export const CANCEL_CUTOFF_HOURS`](../../frontend/src/lib/slots.ts#L13)**


  BR-03 item 4 (C08 CR-01): a player can't cancel a CONFIRMED booking this close to its start.


- **[`export function firstBookableDate(now = Date.now()): string`](../../frontend/src/lib/slots.ts#L24)**


  The venue's today, or its tomorrow once no slot can still start today (YYYY-MM-DD, venue-local — Europe/Prague via {@link venueClock}, known pitfall #1). A heuristic: it assumes the default 22:00 closing and a 60-minute slot — the availability endpoint is the real source.


- **[`export type SlotState`](../../frontend/src/lib/slots.ts#L34)**


  `past` = starts inside the lead time (BR-05); `blocked` = facility block; `booked` = CONFIRMED/CHECKED_IN; `held` = another blocking reservation (PENDING / PENDING_APPROVAL), which may still free up.


- **[`export interface Slot`](../../frontend/src/lib/slots.ts#L37)**


  One candidate booking interval on the grid.


- **[`export function buildSlots(`](../../frontend/src/lib/slots.ts#L50)**


  Every start time between opening and closing at which a `durationMinutes` session fits, classified against the busy list.

  Steps every 30 minutes from `opens_at`; a slot is kept only if it ends by `closes_at`. State precedence: past (lead time) &gt; blocked &gt; booked &gt; held &gt; free.


- **[`export function slotAt(slots: Slot[], time: Date): Slot | undefined`](../../frontend/src/lib/slots.ts#L79)**


  The slot a click at `time` on the day's timeline means: of the free slots covering that moment, the one starting nearest to it — otherwise the slot starting in that half hour, so a click on a taken stretch can still offer the waitlist.



### `lib/theme.tsx`

[Zdrojový soubor](../../frontend/src/lib/theme.tsx)


Light/dark theme state, persisted in `localStorage` (`courtly.theme`) and applied as the `.dark` class on `<html>`, which re-themes the `--c-*` tokens (DESIGN.md).


- **[`export type Theme`](../../frontend/src/lib/theme.tsx#L6)**


  The two supported colour schemes.


- **[`function detectInitialTheme(): Theme`](../../frontend/src/lib/theme.tsx#L10)**


  The saved theme, else the OS `prefers-color-scheme`, else light.


- **[`export function ThemeProvider({ children }:`](../../frontend/src/lib/theme.tsx#L29)**


  Provides {@link useTheme}; toggles `.dark` on `<html>` before paint and persists each change.


- **[`export function useTheme()`](../../frontend/src/lib/theme.tsx#L50)**


  Current theme and `toggleTheme`. Throws outside {@link ThemeProvider}.



### `lib/time-of-day.ts`

[Zdrojový soubor](../../frontend/src/lib/time-of-day.ts)


- **[`export const HALF_HOURS: string[] = Array.from({ length: 49 }, (_, i) =>`](../../frontend/src/lib/time-of-day.ts#L3)**


  Venue-local "HH:MM" on the half hour, 00:00–24:00 — the only times the backend accepts for opening hours and rate boundaries (ADR-009).


- **[`export function toMinute(value: string): number`](../../frontend/src/lib/time-of-day.ts#L6)**


  Minutes since midnight of an `"HH:MM"` string (`"24:00"` → 1440).



### `lib/use-now.ts`

[Zdrojový soubor](../../frontend/src/lib/use-now.ts)


A ticking clock hook for render-time "now".


- **[`export function useNow(intervalMs = 1000): number`](../../frontend/src/lib/use-now.ts#L6)**


  Current time that re-renders every `intervalMs` — the render-safe way to read "now" (calling Date.now() during render is impure and goes stale).



### `lib/user-role.ts`

[Zdrojový soubor](../../frontend/src/lib/user-role.ts)


Presentation helpers for user roles: badge colours and localized names.


- **[`export const ROLE_VARIANT: Record<UserRole, BadgeProps["variant"]>`](../../frontend/src/lib/user-role.ts#L7)**


  Badge color per role — purely visual, no localization needed.


- **[`export function useRoleLabels(): Record<UserRole, string>`](../../frontend/src/lib/user-role.ts#L14)**


  Localized role display names — read live from the current language.



### `lib/utils.ts`

[Zdrojový soubor](../../frontend/src/lib/utils.ts)


Small generic helpers shared across components.


- **[`export function cn(...inputs: ClassValue[])`](../../frontend/src/lib/utils.ts#L7)**


  Joins class names (clsx syntax: strings, arrays, conditional objects) and lets later Tailwind utilities override conflicting earlier ones (tailwind-merge).


- **[`export function initials(name: string): string`](../../frontend/src/lib/utils.ts#L12)**


  "Alice Player" → "AP" — the avatar fallback everywhere (UserAvatar).


- **[`export function firstName(name: string | undefined | null): string`](../../frontend/src/lib/utils.ts#L23)**


  First name for greetings — "Alice Player" → "Alice".



### `lib/venue.ts`

[Zdrojový soubor](../../frontend/src/lib/venue.ts)


Venue-local clock and open/closed status, evaluated in Europe/Prague time.


- **[`export const VENUE_TZ`](../../frontend/src/lib/venue.ts#L7)**


  Time zone of every venue; mirrors `VENUE_TZ` in backend/src/reservations/schemas/reservation.py.


- **[`export const DEFAULT_CLOSING_HOUR`](../../frontend/src/lib/venue.ts#L10)**


  The closing hour every venue starts with — lib/slots.ts uses it only to guess whether today (venue-local) still has a bookable start.


- **[`export function venueClock(now: number):`](../../frontend/src/lib/venue.ts#L29)**


  Venue-local calendar date (`YYYY-MM-DD`), weekday (0 = Monday, like the backend) and minutes since midnight — known pitfall #1: never use the browser's own wall clock.


- **[`export interface VenueStatus`](../../frontend/src/lib/venue.ts#L39)**


  Result of {@link venueStatus}.


- **[`export function venueStatus(hours: OpeningHoursDay[], now: number): VenueStatus`](../../frontend/src/lib/venue.ts#L52)**


  Whether the venue is open at `now` (opening time inclusive, closing exclusive), today's hours, and — when closed — the next opening: later today if it hasn't opened yet, else the first following weekday with hours (null if the venue has none).



## Typy (types/)


### `types/index.ts`

[Zdrojový soubor](../../frontend/src/types/index.ts)


- **[`export type UserRole`](../../frontend/src/types/index.ts#L5)**


  Account role. VENUE_MANAGER is scoped to the venues they're assigned to (ADR-008); ADMIN can do everything.


- **[`export type SportType`](../../frontend/src/types/index.ts#L7)**


  Sports a court can be built for.


- **[`export type ReservationStatus =`](../../frontend/src/types/index.ts#L9)**


  Reservation lifecycle states (BR-09). PENDING, PENDING_APPROVAL, CONFIRMED and CHECKED_IN hold the court (BR-02); the rest are terminal.


- **[`export type WaitlistStatus`](../../frontend/src/types/index.ts#L20)**


  Waitlist entry state: OFFERED means the slot freed up and the player may accept it until `offer_expires_at`.


- **[`export type JoinRequestStatus`](../../frontend/src/types/index.ts#L22)**


  State of a request to join someone's open game.


- **[`export type ConversationKind`](../../frontend/src/types/index.ts#L24)**


  Chat conversation types: direct message, a reservation's group chat, or a team chat.


- **[`export type Amenity =`](../../frontend/src/types/index.ts#L26)**


  Facilities a court can list (see `lib/amenities.ts` for icons and labels).


- **[`export type NotificationType =`](../../frontend/src/types/index.ts#L36)**


  Every kind of notification the backend sends; users mute them by type (grouped in `lib/notification-categories.ts`).


- **[`export type ReservationEventType =`](../../frontend/src/types/index.ts#L63)**


  Entries in a reservation's history: one per lifecycle transition (SUBMITTED = PENDING → PENDING_APPROVAL), plus TIME_CHANGED for a reschedule.


- **[`export interface User`](../../frontend/src/types/index.ts#L76)**


  Public view of an account, as embedded in most responses.


- **[`export interface UserAdmin extends User`](../../frontend/src/types/index.ts#L85)**


  A user as listed in the staff user-management table.


- **[`export interface CourtImage`](../../frontend/src/types/index.ts#L92)**


  One gallery picture of a court; `url` is server-relative (pass through `assetUrl`).


- **[`export interface Court`](../../frontend/src/types/index.ts#L99)**


  A bookable court of a venue. `requires_approval` courts send confirmed bookings to the approval queue (OP-03); `price_per_hour` is the flat fallback price, `average_rating`/`review_count` are aggregated from reviews.


- **[`export interface Reservation`](../../frontend/src/types/index.ts#L117)**


  A player's booking of one court for `[start_time, end_time)` (BR-01). `hold_expires_at` is set while PENDING (BR-06), `approval_expires_at` while PENDING_APPROVAL (REQ-10); `series_id` links weekly-series bookings.


- **[`export interface ReservationAdmin extends Reservation`](../../frontend/src/types/index.ts#L136)**


  Staff view of a reservation, with its owner and guests.


- **[`export interface ReservationEvent`](../../frontend/src/types/index.ts#L142)**


  One audit-trail entry of a reservation's history; `actor` is null for system actions (e.g. expiry).


- **[`export interface ReservationSeriesResult`](../../frontend/src/types/index.ts#L152)**


  Outcome of booking a weekly series: what got booked and which week offsets failed.


- **[`export interface BusySlot`](../../frontend/src/types/index.ts#L160)**


  An interval during which a court is not bookable: a blocking reservation (with its `status`) or a facility block (with its `reason`).


- **[`export interface CourtAvailability`](../../frontend/src/types/index.ts#L169)**


  One court's day (OP-02): opening and closing instants plus the busy intervals.


- **[`export interface WaitlistEntry`](../../frontend/src/types/index.ts#L180)**


  A player's place in the queue for a taken slot.


- **[`export interface FacilityBlock`](../../frontend/src/types/index.ts#L191)**


  A manager-imposed closure of a court (BR-08); `series_id` links weekly repeats.


- **[`export interface Notification`](../../frontend/src/types/index.ts#L202)**


  An in-app notification; unread while `read_at` is null.


- **[`export interface ReviewImage`](../../frontend/src/types/index.ts#L212)**


  A photo attached to a review (server-relative `url`).


- **[`export interface Review`](../../frontend/src/types/index.ts#L218)**


  A player's 1–5 star review of a court, tied to one of their reservations, with an optional manager reply.


- **[`export interface ReviewComment`](../../frontend/src/types/index.ts#L235)**


  A comment under a review.


- **[`export interface ReservationGuest`](../../frontend/src/types/index.ts#L243)**


  A player added to someone else's reservation (invited or accepted join request).


- **[`export interface CourtPopularity`](../../frontend/src/types/index.ts#L250)**


  A court with its reservation count (admin stats).


- **[`export interface HourlyDemand`](../../frontend/src/types/index.ts#L256)**


  Reservations starting in a given hour of the day (admin stats).


- **[`export interface AdminStats`](../../frontend/src/types/index.ts#L262)**


  Staff dashboard figures for the venues the caller manages. `status_breakdown` is all-time per status; `no_show_rate` is NO_SHOW / (COMPLETED + NO_SHOW) as a 0–1 ratio.


- **[`export interface AuthResponse`](../../frontend/src/types/index.ts#L275)**


  Login/register result: the JWT and the signed-in user.


- **[`export interface Achievement`](../../frontend/src/types/index.ts#L282)**


  A badge from the catalogue; `earned_at`/`unlocked` describe the current user.


- **[`export interface PlayerStats`](../../frontend/src/types/index.ts#L292)**


  The current user's playing statistics.


- **[`export interface LeaderboardEntry`](../../frontend/src/types/index.ts#L303)**


  One row of the activity leaderboard.


- **[`export interface RecentMatch`](../../frontend/src/types/index.ts#L311)**


  A completed game on a player's profile; `result` is null when none was reported.


- **[`export interface PlayerProfileStats`](../../frontend/src/types/index.ts#L321)**


  Statistics shown on a player profile.


- **[`export interface PlayerProfile`](../../frontend/src/types/index.ts#L332)**


  A player's profile page data; `stats` is null when the profile is private and not the viewer's own.


- **[`export interface FollowerEntry`](../../frontend/src/types/index.ts#L344)**


  A follower or followee with when the follow happened.


- **[`export interface PlayerSearchResult`](../../frontend/src/types/index.ts#L350)**


  Minimal player card from search (and opponents in recent matches).


- **[`export interface MessageReaction`](../../frontend/src/types/index.ts#L357)**


  Aggregated emoji reaction on a message.


- **[`export interface Message`](../../frontend/src/types/index.ts#L364)**


  A chat message; `deleted_at` set means it was deleted and should render as removed.


- **[`export interface Conversation`](../../frontend/src/types/index.ts#L376)**


  A chat conversation with its participants, last message and the caller's unread count.


- **[`export type TeamRole`](../../frontend/src/types/index.ts#L386)**


  Role within a team: OWNER (one, the creator), CAPTAIN (manages members and join requests), MEMBER.


- **[`export type TeamJoinRequestStatus`](../../frontend/src/types/index.ts#L388)**


  State of a request to join a team.


- **[`export interface TeamMemberEntry`](../../frontend/src/types/index.ts#L391)**


  A team member with their role.


- **[`export interface Team`](../../frontend/src/types/index.ts#L398)**


  Full team view for members, including the caller's own role.


- **[`export interface TeamSummary`](../../frontend/src/types/index.ts#L412)**


  Team card for discovery listings.


- **[`export interface TeamJoinRequestEntry`](../../frontend/src/types/index.ts#L422)**


  A request to join a team.


- **[`export type ChallengeMetric`](../../frontend/src/types/index.ts#L431)**


  What a seasonal challenge counts.


- **[`export interface Challenge`](../../frontend/src/types/index.ts#L434)**


  A seasonal challenge: reach `target` of `metric` between `starts_at` and `ends_at`.


- **[`export interface ChallengeProgress extends Challenge`](../../frontend/src/types/index.ts#L448)**


  A challenge with the current user's progress towards it.


- **[`export type ActivityEventType =`](../../frontend/src/types/index.ts#L455)**


  Kinds of entries in the social activity feed.


- **[`export interface ActivityEvent`](../../frontend/src/types/index.ts#L464)**


  One feed entry; `payload` holds type-specific display fields.


- **[`export interface MatchResult`](../../frontend/src/types/index.ts#L473)**


  A reported game outcome; `winner_user_id` null means a draw.


- **[`export interface SkillRatingEntry`](../../frontend/src/types/index.ts#L482)**


  A player's skill rating in one sport.


- **[`export interface RatingLeaderboardEntry`](../../frontend/src/types/index.ts#L489)**


  One row of a sport's skill-rating leaderboard.


- **[`export interface JoinRequest`](../../frontend/src/types/index.ts#L498)**


  A request to join an open game.


- **[`export interface JoinRequestWithReservation extends JoinRequest`](../../frontend/src/types/index.ts#L507)**


  A join request the current user sent, with the reservation it targets.


- **[`export interface OpenGame extends Reservation`](../../frontend/src/types/index.ts#L512)**


  Someone's reservation that is open to join, with the owner and spots left.


- **[`export interface Teammate`](../../frontend/src/types/index.ts#L518)**


  A player the current user has played with, and how often.


- **[`export interface ReservationSplitParticipant`](../../frontend/src/types/index.ts#L524)**


  One participant's share of a reservation's price.


- **[`export interface ReservationSplit`](../../frontend/src/types/index.ts#L530)**


  How a reservation's price splits between its participants; amounts are null when the court has no price.


- **[`export interface CalendarToken`](../../frontend/src/types/index.ts#L540)**


  Secret token for the personal `.ics` calendar feed URL.


- **[`export interface CourtUtilizationCell`](../../frontend/src/types/index.ts#L545)**


  Occupancy of one weekday × hour cell (`day_of_week` 0 = Monday); `occupancy` is booked/possible.


- **[`export interface CourtUtilization`](../../frontend/src/types/index.ts#L554)**


  Weekday × hour occupancy heatmap of one court over `days_analyzed` days.


- **[`export interface Venue`](../../frontend/src/types/index.ts#L561)**


  A sports venue that owns courts and has its own managers and opening hours (ADR-008).


- **[`export interface VenueManagerEntry`](../../frontend/src/types/index.ts#L571)**


  A user assigned as a manager of a venue.


- **[`export interface OpeningHoursDay`](../../frontend/src/types/index.ts#L577)**


  0 = Monday … 6 = Sunday; times are venue-local "HH:MM" ("24:00" = midnight).


- **[`export interface PriceRule`](../../frontend/src/types/index.ts#L584)**


  A court rate (ADR-009): `price_per_hour` for venue-local `starts_at`–`ends_at` ("HH:MM") on `weekday` (0 = Monday).


- **[`export interface PriceQuote`](../../frontend/src/types/index.ts#L592)**


  Price of a prospective booking; `price_total` is null when the court publishes no price.


- **[`export type PaymentStatus`](../../frontend/src/types/index.ts#L600)**


  Payment lifecycle (ADR-010): PENDING → PAID or FAILED; when the reservation is released the money goes back via REFUND_PENDING → REFUNDED, or REFUND_FAILED (retryable).


- **[`export type PaymentMethod`](../../frontend/src/types/index.ts#L602)**


  How a payment was made: through the (mock) online gateway or in cash at the desk.


- **[`export interface Payment`](../../frontend/src/types/index.ts#L605)**


  One payment attempt for a reservation.


- **[`export interface PaymentAdmin extends Payment`](../../frontend/src/types/index.ts#L620)**


  Staff view of a payment, with its reservation and how many refunds were attempted.


- **[`export type AuditAction`](../../frontend/src/types/index.ts#L633)**


  Kind of data change recorded in the audit log.


- **[`export interface AuditLogEntry`](../../frontend/src/types/index.ts#L636)**


  One audit-log row (ADR-007): who changed which entity and how; `changes` maps a field to `[old, new]`.



## Stránky (pages/)


### `pages/AboutPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/AboutPage.tsx)


- **[`function AboutPage()`](../../frontend/src/pages/AboutPage.tsx#L19)**


  Public `/about` page (inside `AppLayout`, no login required): the product's three values (no double-booking, one schedule, built for venues), the team roster and a link to the GitHub repository. Purely static — makes no API calls.



### `pages/ContactPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/ContactPage.tsx)


- **[`function ContactPage()`](../../frontend/src/pages/ContactPage.tsx#L14)**


  Public `/contact` page (inside `AppLayout`, no login required): three contact channels as cards — the in-app Help page (internal `Link`) and the GitHub issues / repository (external links opened in a new tab). Purely static — makes no API calls.



### `pages/HelpPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/HelpPage.tsx)


- **[`function useActiveSection(ids: string[])`](../../frontend/src/pages/HelpPage.tsx#L159)**


  Highlights the section currently in view in the table of contents.


- **[`function FeatureGrid({ items }:`](../../frontend/src/pages/HelpPage.tsx#L179)**


  Two-column grid of bordered `FeatureItem` cards, one per `{ icon, titleKey, descriptionKey }` entry.


- **[`function HelpSection({ id, eyebrow, title, description, children }:`](../../frontend/src/pages/HelpPage.tsx#L196)**


  One anchored help section (`id` is the scroll target used by `QUICK_NAV`) with a left-aligned header and arbitrary body content.


- **[`function HelpPage()`](../../frontend/src/pages/HelpPage.tsx#L215)**


  Public `/help` page (inside `AppLayout`, no login required): a sticky table of contents that highlights the section in view, then getting started, booking rules, reservation states, social features, self-service features, venue-manager features and an FAQ. Uses `useAuth()` only to point the closing CTA at `/app/book` (signed in) or `/register` (anonymous); makes no API calls.



### `pages/NotFoundPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/NotFoundPage.tsx)


- **[`function NotFoundPage()`](../../frontend/src/pages/NotFoundPage.tsx#L13)**


  Catch-all 404 page for any unmatched path (the `*` route inside `AppLayout`, so it is public). Offers links back to the landing page and to the public `/courts` list; makes no API calls. Loaded eagerly rather than lazily (see `App.tsx`).



### `pages/app/AdminPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/AdminPage.tsx)


- **[`function AdminPage()`](../../frontend/src/pages/app/AdminPage.tsx#L32)**


  Venue administration panel at `/app/admin`, behind `ProtectedRoute` with `requireRole={["VENUE_MANAGER", "ADMIN"]}` (a player is redirected to `/app`). A thin tab shell: the active tab lives in `?tab=` and each tab component fetches its own data; what a venue manager sees inside a tab is scoped to their venues by the backend (ADR-008). The Audit tab is rendered for admins only. Its only own query is `usePendingApprovalCount()` (`GET /admin/stats`) for the badge on the Reservations tab.



### `pages/app/BookCourtPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/BookCourtPage.tsx)


- **[`function Step({ index, title, done, aside, children }:`](../../frontend/src/pages/app/BookCourtPage.tsx#L43)**


  A numbered section of the booking form, set like a programme chapter: heavy rule, a big condensed numeral that turns clay once the step is done.


- **[`function PassRow({ label, children, muted }:`](../../frontend/src/pages/app/BookCourtPage.tsx#L71)**


  One label/value line on the court pass.


- **[`function BookCourtPage()`](../../frontend/src/pages/app/BookCourtPage.tsx#L97)**


  Booking wizard at `/app/book` (`ProtectedRoute`, any signed-in role): 1) pick a court (favorites first, then recommended), 2) pick day, duration and a free start time, 3) optionally repeat weekly, then submit. `?court=`, `?date=` and `?start=` pre-fill the wizard (court detail "Book", "Book again", the command menu).

  Data: `useCourts()` (`GET /courts`), `GET /courts/recommended` and `GET /favorites/mine` for ordering; `GET /courts/{id}/availability?date=` for the slot grid (day view, outside the OP-02 baseline); `GET /courts/{id}/quote` for the exact price once a time is picked (ADR-009). Submitting calls `POST /reservations` (OP-01; creates a `PENDING` hold) or, for a weekly series, `POST /reservations/series` (shows how many weeks succeeded, then goes to `/app`). A single booking opens the "held" dialog with the BR-06 hold countdown, from which the user can confirm right away via `POST /reservations/{id}/confirm` (OP-03; ends in `PENDING_APPROVAL` on an approval-required court, BR-11). A `409` whose message mentions the waitlist, or picking a taken slot, offers `POST /waitlist` instead. All business rules are enforced by the backend; this page only reflects its errors.



### `pages/app/ChatPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/ChatPage.tsx)


- **[`function appendUnique(existing: Message[] | undefined, message: Message): Message[]`](../../frontend/src/pages/app/ChatPage.tsx#L40)**


  Appends `message` to a cached thread unless a message with the same id is already there.

  A message can reach the cache twice — the sender's own POST response and (for anyone else already subscribed, e.g. React StrictMode's dev-only double-effect-invocation briefly holding two listeners) a live WS frame — so appends are keyed by id rather than assumed unique.


- **[`function useConversationTitle()`](../../frontend/src/pages/app/ChatPage.tsx#L51)**


  Returns a `(conversation, selfId) => title` function bound to the current language: the other participants' names (up to three), "first two + N more" for bigger groups, or a "just you" label when nobody else is in the conversation.


- **[`function ConversationAvatar({ conversation, selfId, size = "md" }:`](../../frontend/src/pages/app/ChatPage.tsx#L65)**


  Avatar for a conversation: the other person's avatar in a one-to-one DM, otherwise a team (`TEAM`) or calendar (reservation chat) icon.


- **[`function MessageBubble(`](../../frontend/src/pages/app/ChatPage.tsx#L84)**


  One chat message: own messages right-aligned, others' left with the sender's name/avatar in group chats. `showMeta` / `showAvatar` mark the start / end of a grouped run. Non-deleted messages get an emoji reaction picker and, for own messages only, a delete button; a deleted message renders as a placeholder (`deleted_at` set, body cleared).


- **[`function Composer({ conversationId, disabled }:`](../../frontend/src/pages/app/ChatPage.tsx#L203)**


  Message composer for one conversation: auto-growing textarea (Enter sends, Shift+Enter breaks the line) and an image attach button. Sends via `POST /conversations/{id}/messages` or, for an image (compressed client-side to max 1200 px first), `POST /conversations/{id}/messages/image` with the draft as caption; the returned message is appended to the cached thread and the conversation list refreshed.


- **[`function ChatPage()`](../../frontend/src/pages/app/ChatPage.tsx#L303)**


  Messaging at `/app/chat` (`ProtectedRoute`, any signed-in role). Left: the user's conversations (DMs, team chats, reservation chats) via `useConversations()` (`GET /conversations`, polled every 30 s and refreshed on chat socket events), newest first, filterable by title. Right: the thread selected by `?conversation=`, loaded with `GET /conversations/{id}/messages` — which also marks it read server-side, so the list is refreshed for its unread badge.

  Live updates arrive over the chat WebSocket (`onChatEvent`, ADR-004): new messages are appended (de-duplicated by id), deletions are applied in place, and a reaction frame triggers a refetch. Actions: delete own message (`DELETE .../messages/{id}`, after a confirm dialog), toggle a reaction (`POST .../messages/{id}/reactions`), and start a DM with any player via `POST /chat/dm/{user_id}`.



### `pages/app/DashboardPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/DashboardPage.tsx)


- **[`function greetingKey(hour: number)`](../../frontend/src/pages/app/DashboardPage.tsx#L66)**


  Translation key of the header greeting for a local hour of day (night before 05:00, morning before 12:00, afternoon before 18:00, evening after).


- **[`function SideCard({ children, className }:`](../../frontend/src/pages/app/DashboardPage.tsx#L74)**


  A sidebar block with the heavy top rule used by every dashboard side panel.


- **[`function NextUpCard(`](../../frontend/src/pages/app/DashboardPage.tsx#L85)**


  Hero card for the user's next `CONFIRMED`/`CHECKED_IN` reservation: court, time, a relative start time ("now" once it has started) and its guests (`GET /reservations/{id}/guests`). Offers check-in (only for a `CONFIRMED` reservation starting today — the backend decides the actual check-in window), the reservation chat (`GET /reservations/{id}/chat`, then navigates to it) and the detail dialog.


- **[`function DashboardPage()`](../../frontend/src/pages/app/DashboardPage.tsx#L194)**


  Player home at `/app` (`ProtectedRoute`, any signed-in role; the post-login landing page). Shows a "needs attention" strip (live `PENDING` holds with their BR-06 countdown, waitlist offers, completed-but-unreviewed games), the next-up card, the user's reservations as Upcoming / History / Calendar (`?view=`), reservations shared with them, and side panels (stats, open games of others, activity feed, frequent teammates, waitlist). Venue staff additionally see a venue summary with the `PENDING_APPROVAL` count from `GET /admin/stats`.

  Reads: `GET /reservations` (`useMyReservations`), `/waitlist/mine`, `/reviews/mine`, `/reservations/shared-with-me`, `/stats/me`, `/reservations/open`, `/activity/feed`, `/reservations/frequent-teammates`. Writes, each via a reservation card action: confirm (OP-03), cancel (OP-04, after a confirm dialog), check-in, reschedule, invite a guest, open/close to joiners, review with photos, accept or leave a waitlist offer. All rules (BR-03 cancellation window, BR-11 approval, …) are enforced by the backend; errors are shown as toasts with the `ApiError` message.



### `pages/app/OpenGamesPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/OpenGamesPage.tsx)


- **[`function OpenGamesPage()`](../../frontend/src/pages/app/OpenGamesPage.tsx#L53)**


  Open games at `/app/games` (`ProtectedRoute`, any signed-in role): other players' upcoming reservations marked "open to join", grouped by day and filterable by sport, plus side panels with the user's own open reservations and the status of their join requests.

  Data: `GET /reservations/open` (the user's own open games are filtered out of the main list), `GET /reservations/join-requests/mine` and `useMyReservations()` (`GET /reservations`) for the "my open games" panel. "Request to join" opens a dialog with an optional note and sends `POST /reservations/{id}/join-requests`; the host accepts or declines elsewhere (reservation card / detail dialog). Clicking one of the user's own open games opens `ReservationDetailDialog`.



### `pages/app/PlayerProfilePage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/PlayerProfilePage.tsx)


- **[`function FollowListDialog(`](../../frontend/src/pages/app/PlayerProfilePage.tsx#L31)**


  Dialog listing a player's followers or followings, each linking to that player's profile. The list is fetched with the given `queryKey`/`queryFn` only once the dialog is opened; an error is shown as "this list is private" (the backend refuses to list the follows of a private profile). `trigger` renders the element that opens it.


- **[`function PlayerProfilePage()`](../../frontend/src/pages/app/PlayerProfilePage.tsx#L92)**


  Another player's (or one's own) profile at `/app/players/:id` (`ProtectedRoute`, any signed-in role). Loads `GET /users/{id}/profile`; `stats` is absent when the profile is private, in which case only the header is shown with a "private profile" state. Otherwise it shows win rate over recent decided matches, skill ratings per sport, achievements and recent matches. Followers / following counts open `FollowListDialog` (`GET /users/{id}/followers` / `/following`). For someone else it offers follow / unfollow (`POST`/`DELETE /users/{id}/follow`) and "Message", which opens the DM (`POST /chat/dm/{id}`) and navigates to the chat; on one's own profile it links to the public-profile settings instead.



### `pages/app/PlayersDirectoryPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/PlayersDirectoryPage.tsx)


- **[`function RankBadge({ rank }:`](../../frontend/src/pages/app/PlayersDirectoryPage.tsx#L35)**


  Rank marker for a leaderboard row: a crown for 1st, a medal for 2nd/3rd, the number otherwise.


- **[`function LeaderRow({ rank, user, primary, secondary, isMe }:`](../../frontend/src/pages/app/PlayersDirectoryPage.tsx#L45)**


  One leaderboard row linking to the player's profile, with a primary and a secondary metric; `isMe` highlights the signed-in user's own row.


- **[`function Leaderboards()`](../../frontend/src/pages/app/PlayersDirectoryPage.tsx#L73)**


  Two leaderboards side by side: activity (top 20 by hours played, `GET /stats/leaderboard`) and skill rating for the chosen sport (top 20, `GET /ratings/leaderboard?sport=`), with the user's own rating for that sport (`GET /ratings/me`) pinned above it when they have one.


- **[`function Feed()`](../../frontend/src/pages/app/PlayersDirectoryPage.tsx#L159)**


  Activity feed of the players the user follows (`GET /activity/feed`; own events excluded), growing by `FEED_PAGE` on "load more" while keeping the previous page on screen.


- **[`function Directory()`](../../frontend/src/pages/app/PlayersDirectoryPage.tsx#L209)**


  Searchable grid of players (`GET /users/search?q=&limit=&offset=`), paged by offset; the query is debounced by 250 ms and a new query starts again from the first page. Each card links to the player's profile.


- **[`function PlayersDirectoryPage()`](../../frontend/src/pages/app/PlayersDirectoryPage.tsx#L274)**


  Community hub at `/app/players` (`ProtectedRoute`, any signed-in role) with three tabs kept in `?tab=`: the activity `Feed`, the players `Directory` and the `Leaderboards`. Each tab fetches its own data.



### `pages/app/ProfilePage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/ProfilePage.tsx)


- **[`function OverviewTab()`](../../frontend/src/pages/app/ProfilePage.tsx#L64)**


  Overview tab: personal stat tiles (`GET /stats/me`), skill ratings and recent matches from the user's own public profile (`GET /users/{id}/profile`), and up to three active, not-yet-completed challenges (`GET /challenges/mine`).


- **[`function FavoritesTab()`](../../frontend/src/pages/app/ProfilePage.tsx#L202)**


  Favorite courts as cards (`GET /favorites/mine`), each removable via `DELETE /favorites/{court_id}`.


- **[`function ReviewsTab()`](../../frontend/src/pages/app/ProfilePage.tsx#L256)**


  The user's own reviews (`GET /reviews/mine`) with court name, rating, helpful/comment counts and any manager reply. Photos can be added (compressed client-side, then `POST /reviews/{id}/images`, at most `MAX_REVIEW_IMAGES`) or removed (`DELETE /reviews/{id}/images/{image_id}`); a review can be deleted after a confirm dialog (`DELETE /reviews/{id}`). Court names come from `useCourts()`.


- **[`function AchievementsTab()`](../../frontend/src/pages/app/ProfilePage.tsx#L392)**


  All achievements with the user's unlock state (`GET /achievements/mine`), unlocked ones first, each showing when it was earned or that it is still locked.


- **[`function ChallengesTab()`](../../frontend/src/pages/app/ProfilePage.tsx#L464)**


  Every challenge with the user's progress (`GET /challenges/mine`), labelled completed, upcoming, active or ended relative to the current time, with a progress bar capped at 100 %.


- **[`function ProfilePage()`](../../frontend/src/pages/app/ProfilePage.tsx#L525)**


  The signed-in user's own profile at `/app/profile` (`ProtectedRoute`, any role): a header with avatar, role, bio and privacy state (from `GET /users/{id}/profile`), links to the public view and to settings, then the tabs in `?tab=` — overview, achievements, challenges, favorites and reviews — each loading its own data.



### `pages/app/SettingsPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/SettingsPage.tsx)


- **[`function formatKb(bytes: number)`](../../frontend/src/pages/app/SettingsPage.tsx#L29)**


  Human-readable kilobyte size (at least "1 KB") for the avatar-compression toast.


- **[`function SettingsSection(`](../../frontend/src/pages/app/SettingsPage.tsx#L34)**


  A settings section: label + description on the left, controls on the right (md+).


- **[`function ToggleRow(`](../../frontend/src/pages/app/SettingsPage.tsx#L61)**


  A labelled switch row; the whole row is the click target and `disabled` dims it.


- **[`function AccountSection()`](../../frontend/src/pages/app/SettingsPage.tsx#L91)**


  Account settings: avatar and display name. The avatar is shown as a local preview, compressed client-side and uploaded via `POST /auth/me/avatar` (the toast reports the size before/after); the name is saved via `PATCH /auth/me`. Both push the returned user into the auth context so the shell updates immediately. Email and role are shown read-only.


- **[`function PublicProfileSection()`](../../frontend/src/pages/app/SettingsPage.tsx#L200)**


  Public-profile settings: the "profile is public" switch and the bio, both saved via `PUT /users/me/profile` (the response replaces the cached own profile). Reads the current values from `GET /users/{id}/profile`.


- **[`function BioForm(`](../../frontend/src/pages/app/SettingsPage.tsx#L248)**


  Bio editor (max 300 characters) with its own draft state; the parent remounts it (via `key`) whenever the saved bio changes, so the draft resets to the stored value.


- **[`function NotificationsSection()`](../../frontend/src/pages/app/SettingsPage.tsx#L300)**


  Notification settings: the browser Web Push subscription for this device (ADR-005; hidden behind a notice when the browser lacks push support) and one switch per notification category. Category switches update the muted-type list via `PUT /notifications/preferences` optimistically, rolling back on error; push uses the `lib/push` helpers (`GET /push/public-key`, `POST`/`DELETE /push/subscribe`).


- **[`function CalendarSection()`](../../frontend/src/pages/app/SettingsPage.tsx#L387)**


  Calendar sync: issues a personal `.ics` feed token (`POST /auth/me/calendar-token`) and shows the subscribable feed URL with a copy button. Regenerating issues a new token, which invalidates any previously shared URL; the URL itself is never stored client-side.


- **[`function AppearanceSection()`](../../frontend/src/pages/app/SettingsPage.tsx#L435)**


  Light/dark theme picker (radio-style cards bound to `useTheme`); purely client-side.


- **[`function SettingsPage()`](../../frontend/src/pages/app/SettingsPage.tsx#L495)**


  Settings at `/app/settings` (`ProtectedRoute`, any signed-in role): account, public profile, notifications, calendar sync and appearance sections, each owning its own queries and mutations. A URL hash (e.g. `#public-profile`, used by the profile pages) scrolls to the matching section.



### `pages/app/TeamDetailPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/TeamDetailPage.tsx)


- **[`function TeamAvatarUpload({ team, canManage }:`](../../frontend/src/pages/app/TeamDetailPage.tsx#L48)**


  The team's avatar; when `canManage` (owner or captain) it is a button that picks an image, shows a local preview, compresses it and uploads it via `POST /teams/{id}/avatar`.


- **[`function EditTeamDialog({ team, isOwner, open, onOpenChange }:`](../../frontend/src/pages/app/TeamDetailPage.tsx#L103)**


  Dialog editing a team's name, sport and description via `PATCH /teams/{id}`. The public/private switch is shown — and `is_public` sent — only for the owner (`isOwner`); the backend enforces who may change what.


- **[`function JoinRequestsPanel({ teamId }:`](../../frontend/src/pages/app/TeamDetailPage.tsx#L184)**


  Pending join requests for a team (`GET /teams/{id}/join-requests`), each with accept (`POST .../accept`, adds the requester to the roster) and decline (`POST .../decline`). Renders nothing when no request is pending; shown only to the owner and captains.


- **[`function TeamDetailPage()`](../../frontend/src/pages/app/TeamDetailPage.tsx#L258)**


  One team at `/app/teams/:id` (`ProtectedRoute`; the backend only returns teams the caller belongs to, anything else renders the error state). Loads `GET /teams/{id}` and shows the header, the team chat button (`GET /teams/{id}/chat`, then navigates to it), pending join requests and the roster sorted by role.

  Permissions as reflected in the UI (enforced by the backend): owner and captains may edit the team, change its avatar, add members (`POST /teams/{id}/members`) and handle join requests; the owner may change roles (`PATCH .../members/{user_id}/role`), remove anyone and delete the team (`DELETE /teams/{id}`); a captain may remove plain members; any non-owner may leave, which is a self-removal (`DELETE .../members/{own_id}`) followed by a redirect to `/app/teams`.



### `pages/app/TeamsPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/TeamsPage.tsx)


- **[`function CreateTeamDialog({ open, onOpenChange }:`](../../frontend/src/pages/app/TeamsPage.tsx#L36)**


  Dialog for creating a team (name required; optional sport — "any" sends none — and description) via `POST /teams`; the creator becomes its owner. On success it resets the form, refreshes "my teams" and navigates to the new team's page.


- **[`function MyTeamsList({ onCreate }:`](../../frontend/src/pages/app/TeamsPage.tsx#L110)**


  Cards for the teams the user belongs to (`GET /teams/mine`) with sport, the user's role (owner/captain), a private marker and the first five member avatars; each links to the team page. The empty state offers `onCreate`.


- **[`function DiscoverTeams()`](../../frontend/src/pages/app/TeamsPage.tsx#L208)**


  Browse public teams the user is not in (`GET /teams/discover`), searchable (debounced 300 ms) and filterable by sport, growing by `DISCOVER_PAGE_SIZE`. Each card offers "request to join" (`POST /teams/{id}/join-requests`) or, while a request is pending (`GET /teams/join-requests/mine`), cancelling it (`DELETE /teams/{id}/join-requests/{request_id}`).


- **[`function TeamsPage()`](../../frontend/src/pages/app/TeamsPage.tsx#L332)**


  Teams at `/app/teams` (`ProtectedRoute`, any signed-in role): the "My teams" and "Discover" tabs (`?tab=discover`) plus the create-team dialog. Each tab fetches its own data.



### `pages/app/admin/AuditTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/AuditTab.tsx)


- **[`function useValueFormatter()`](../../frontend/src/pages/app/admin/AuditTab.tsx#L65)**


  Readable form of a logged value: minutes as HH:MM, a weekday by name, an id shortened — the raw value stays in the database.


- **[`function AuditRow({ entry }:`](../../frontend/src/pages/app/admin/AuditTab.tsx#L83)**


  One audit entry: action badge, table, shortened entity id, actor ("system" for the worker), time and request id, then the changed fields — the new value for CREATE, the old value for DELETE, and "before → after" for UPDATE.


- **[`function AuditTab()`](../../frontend/src/pages/app/admin/AuditTab.tsx#L126)**


  Admin-only "Audit" tab (ADR-007; `AdminPage` renders it only for `ADMIN`, the backend answers 403 to anyone else): the audit log from `GET /admin/audit-log`, newest first, 50 entries per "load more" page, filterable by table.



### `pages/app/admin/AvailabilityTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/AvailabilityTab.tsx)


- **[`function AvailabilityTab()`](../../frontend/src/pages/app/admin/AvailabilityTab.tsx#L41)**


  Admin "Availability" tab for facility blocks (BR-08). The form closes a court for an interval — optionally weekly for 2–26 weeks — via `POST /facility-blocks`; the backend cancels every overlapping reservation and notifies its owner, and answers 403 for a court outside the manager's venues — so, as in the Courts tab, a venue manager's court selects and block list are narrowed to the courts of `useManagedVenues()` (an admin sees every court). Below, blocks from `GET /facility-blocks` (optionally per court), split into upcoming and past, can be removed one by one (`DELETE /facility-blocks/{id}`) or as a whole weekly series (`DELETE /facility-blocks/series/{series_id}`), each after a confirm dialog.



### `pages/app/admin/ChallengesTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/ChallengesTab.tsx)


- **[`function ChallengesTab()`](../../frontend/src/pages/app/admin/ChallengesTab.tsx#L35)**


  Admin "Challenges" tab: all community challenges (`GET /challenges`), sorted active → upcoming → ended relative to now, with how many players completed each; plus a dialog creating a new one (title, description, optional sport, metric, target ≥ 1 and a start &lt; end window) via `POST /challenges`. Challenges are global, not per venue.



### `pages/app/admin/CourtsTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/CourtsTab.tsx)


- **[`function formValuesFromCourt(court?: Court, venues: Venue[] = []): CourtFormValues`](../../frontend/src/pages/app/admin/CourtsTab.tsx#L72)**


  Form values for editing `court`, or the empty form for a new court placed in the first managed venue.


- **[`function CourtFormDialog(`](../../frontend/src/pages/app/admin/CourtsTab.tsx#L97)**


  Create/edit dialog for a court: name (required), sport, indoor, "requires approval" (BR-11 — switching it affects only future confirms), description, amenities, an optional non-negative base hourly price and, when creating with several managed venues, the venue. The parent persists the values through `onSaved`. When editing, it also manages photos directly: replace the cover (`POST /courts/{id}/image`) and add/remove gallery images (`POST /courts/{id}/images`, `DELETE /courts/{id}/images/{image_id}`, at most `MAX_GALLERY`), each compressed client-side and followed by `onImageUploaded`. The form is reset from `court` every time the dialog opens.


- **[`function CourtUtilizationDialog({ court, open, onOpenChange }:`](../../frontend/src/pages/app/admin/CourtsTab.tsx#L411)**


  Weekday × hour occupancy heatmap of one court over the last `UTILIZATION_DAYS` days from `GET /admin/courts/{id}/utilization` (booked vs. bookable slots per cell); the hour columns follow whatever hours the backend returns, i.e. the venue's opening hours (ADR-009).


- **[`function CourtsTab()`](../../frontend/src/pages/app/admin/CourtsTab.tsx#L469)**


  Admin "Courts" tab: every court including deactivated ones (`GET /courts?include_inactive=true`), narrowed client-side to the manager's own venues (ADR-008; an admin sees all), searchable and filterable by visibility. Per court: a visibility switch (`PATCH /courts/{id}` with `active`), edit (`CourtFormDialog`, `PATCH /courts/{id}`), rates (`PriceRulesDialog`), the utilization heatmap and — admins only — delete (`DELETE /courts/{id}`, which the backend allows only for a court with no reservation history). New courts are created with `POST /courts`.



### `pages/app/admin/OverviewTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/OverviewTab.tsx)


- **[`function ApprovalQueue()`](../../frontend/src/pages/app/admin/OverviewTab.tsx#L52)**


  The approval queue: up to 50 `PENDING_APPROVAL` reservations in the caller's scope (`GET /reservations/admin?status=PENDING_APPROVAL`), soonest approval deadline (BR-12) first, showing six with a link to the full filtered list. Approve runs at once (OP-05); reject asks for confirmation first (OP-06). Both go through `useReservationActions`.


- **[`function OverviewTab()`](../../frontend/src/pages/app/admin/OverviewTab.tsx#L139)**


  Admin "Overview" tab: the approval queue plus venue statistics from `GET /admin/stats?days=` (`useAdminStats`, scoped to the manager's venues by the backend): pending-approval count, reservations in the chosen window vs. all time, users, courts, no-show rate, a busiest-hours chart, the all-time status breakdown and the top courts.



### `pages/app/admin/PaymentsTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/PaymentsTab.tsx)


- **[`function PaymentsTab()`](../../frontend/src/pages/app/admin/PaymentsTab.tsx#L31)**


  Admin "Payments" tab (ADR-010): up to 200 payments in the caller's scope from `GET /payments`, filterable by status via `?status=`, each with its reservation, method, amount and state. Two actions settle refunds: "cash handed back" for a `REFUND_PENDING` cash payment (`POST /payments/{id}/cash-refund`) and "retry" for a `REFUND_FAILED` one (`POST /payments/{id}/retry-refund`, re-queued for the worker). Online refunds that are still pending are only labelled — the worker makes them.



### `pages/app/admin/PriceRulesDialog.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/PriceRulesDialog.tsx)


- **[`function groupRules(rules: PriceRule[]): RuleDraft[]`](../../frontend/src/pages/app/admin/PriceRulesDialog.tsx#L36)**


  Folds the backend's one-rule-per-weekday list back into editable rows: rules with the same time window and price become one row covering all their weekdays.


- **[`function PriceRulesDialog({ court, open, onOpenChange }:`](../../frontend/src/pages/app/admin/PriceRulesDialog.tsx#L56)**


  Dialog editing a court's time-of-day rates (ADR-009): rows of weekdays + time window + hourly price, loaded from `GET /courts/{id}/price-rules` when opened. Saving expands every row into one rule per weekday and replaces the court's whole rule set with `PUT /courts/{id}/price-rules`; a slot no rule covers is priced at the court's base rate. Saving is disabled while a row has no weekday, no or a negative price, or start ≥ end — overlap and other checks are the backend's (manager of the court's venue or admin only). Closing the dialog discards the unsaved draft.



### `pages/app/admin/ReservationsTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/ReservationsTab.tsx)


- **[`function RowActions(`](../../frontend/src/pages/app/admin/ReservationsTab.tsx#L61)**


  Per-row actions, chosen by status: approve / reject for `PENDING_APPROVAL` (OP-05/OP-06), confirm for `PENDING` (OP-03 on the player's behalf), check-in for `CONFIRMED`. The menu adds the status history, a link to the player, "record cash payment" for an unpaid priced reservation (ADR-010) and cancel (OP-04). Reject and cancel only open the parent's confirm dialog via `onReject` / `onCancel`; everything else runs `actions` directly.


- **[`function HistoryDialogBody({ reservation }:`](../../frontend/src/pages/app/admin/ReservationsTab.tsx#L147)**


  Dialog content with the reservation's status-change timeline (`ReservationTimeline`, `GET /reservations/{id}/history`).


- **[`function ReservationsTab()`](../../frontend/src/pages/app/admin/ReservationsTab.tsx#L173)**


  Admin "Reservations" tab: every reservation the caller may manage — all of them for an admin, those on their venues' courts for a venue manager (ADR-008, filtered by the backend) — from `GET /reservations/admin`, paged 50 at a time, filterable by status via `?status=` and searchable client-side (court, owner, email, guests) over the loaded pages. Shows a desktop table and mobile cards with payment, guest, open-game and approval-deadline (BR-12) markers. Row actions go through `useReservationActions`; "Export CSV" downloads `GET /admin/reservations/export.csv` for the current status filter. Per-status counts on the chips come from `useAdminStats(30)`.



### `pages/app/admin/UsersTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/UsersTab.tsx)


- **[`function UsersTab()`](../../frontend/src/pages/app/admin/UsersTab.tsx#L42)**


  Admin "Users" tab: up to 200 accounts from `GET /admin/users` (not venue-scoped — every account, for managers too), with role chips, a name/email search and sorting, all client-side. Each row shows active reservations and all-time no-shows, highlighted from `NO_SHOW_LIMIT` (note: the BR-07 pause itself counts only the last 30 days). Roles change via `PATCH /admin/users/{id}/role`: the select is hidden for oneself, a manager cannot touch an admin nor offer the `ADMIN` option, and granting/revoking admin asks for confirmation first — the backend enforces the same rules (403/409).



### `pages/app/admin/VenuesTab.tsx`

[Zdrojový soubor](../../frontend/src/pages/app/admin/VenuesTab.tsx)


- **[`function useInvalidateVenues()`](../../frontend/src/pages/app/admin/VenuesTab.tsx#L36)**


  Returns a callback refetching both the managed-venue list and the public venue list after a venue change.


- **[`function useHoursSummary()`](../../frontend/src/pages/app/admin/VenuesTab.tsx#L45)**


  "Mon–Fri 07:00–22:00 · Sat closed …" — consecutive days with the same hours collapse into one range.


- **[`function VenueFormDialog({ venue, open, onOpenChange }:`](../../frontend/src/pages/app/admin/VenuesTab.tsx#L67)**


  Create (no `venue`) or edit dialog for a venue's name (required), address and description. Creating calls `POST /venues` (admin only); editing calls `PATCH /venues/{id}` (a manager of that venue or an admin). Empty optional fields are sent as `null` on edit.


- **[`function OpeningHoursDialog({ venue, open, onOpenChange }:`](../../frontend/src/pages/app/admin/VenuesTab.tsx#L154)**


  Weekly opening-hours editor for one venue (ADR-009, BR-04): a switch per weekday plus open/close times, loaded from `GET /venues/{id}/opening-hours` when opened (a closed day defaults to 07:00–22:00 if switched on). Saving sends only the open days to `PUT /venues/{id}/opening-hours` and refetches court availability, which depends on the hours. Saving is blocked while an open day has opening ≥ closing.


- **[`function ManagersDialog({ venue, open, onOpenChange }:`](../../frontend/src/pages/app/admin/VenuesTab.tsx#L261)**


  Lists a venue's managers (`GET /venues/{id}/managers`, ADR-008). Admins can also assign any `VENUE_MANAGER` account not yet on it (candidates from `GET /admin/users`, first 200) via `PUT /venues/{id}/managers/{user_id}` and remove one after confirmation via `DELETE /venues/{id}/managers/{user_id}`; a venue manager only sees the list.


- **[`function VenueRow({ venue, onEdit, onHours, onManagers }:`](../../frontend/src/pages/app/admin/VenuesTab.tsx#L376)**


  One venue: name, address, an opening-hours summary (`GET /venues/{id}/opening-hours`) and actions to edit, set hours and see managers, plus an active switch (`PATCH /venues/{id}` with `active`) — the backend lets a manager of the venue toggle it as well as an admin, and `GET /venues/mine` keeps listing a deactivated venue so its manager can turn it back on.


- **[`function VenuesTab()`](../../frontend/src/pages/app/admin/VenuesTab.tsx#L444)**


  Admin "Venues" tab: the venues the caller may manage (`useManagedVenues` — every venue, inactive included, for an admin; `GET /venues/mine` for a manager), each as a `VenueRow`, plus the create/edit, opening-hours and managers dialogs. Only admins may create venues.



### `pages/app/admin/use-reservation-actions.ts`

[Zdrojový soubor](../../frontend/src/pages/app/admin/use-reservation-actions.ts)


- **[`export function useReservationActions(onDone?: () => void)`](../../frontend/src/pages/app/admin/use-reservation-actions.ts#L11)**


  Manager-side reservation transitions, shared by the overview approval queue and the reservations table so both invalidate the same caches.



### `pages/auth/LoginPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/auth/LoginPage.tsx)


- **[`function LoginPage()`](../../frontend/src/pages/auth/LoginPage.tsx#L32)**


  Public `/login` page, wrapped in `RedirectIfAuthed` (a signed-in user is bounced to `/app`). Submits email + password through `useAuth().login` (`POST /auth/login`, which stores the JWT); on success it returns to the page `ProtectedRoute` redirected from (`location.state.from`) or `/app`. An `ApiError` message is shown inline; in dev builds the seed demo accounts can be filled with one click.



### `pages/auth/RegisterPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/auth/RegisterPage.tsx)


- **[`function passwordScore(password: string): number`](../../frontend/src/pages/auth/RegisterPage.tsx#L24)**


  Heuristic password strength from 0 to 4 for the strength meter: one point each for reaching `MIN_PASSWORD`, reaching 12 characters, mixing upper/lower case, and containing a digit or symbol. UX only — the backend checks just the length.


- **[`function RegisterPage()`](../../frontend/src/pages/auth/RegisterPage.tsx#L40)**


  Public `/register` page, wrapped in `RedirectIfAuthed`. Collects name, email and a password typed twice, shows a live strength meter, and creates the account through `useAuth().register` (`POST /auth/register`, which also signs the user in), then navigates to `/app`. Mismatch / too-short passwords are caught client-side before any request; server errors (e.g. an email already registered) are shown from `ApiError`.



### `pages/courts/CourtDetailPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/courts/CourtDetailPage.tsx)


- **[`function ReviewCommentThread({ reviewId, courtId }:`](../../frontend/src/pages/courts/CourtDetailPage.tsx#L55)**


  Expandable comment thread under one review. Anonymous visitors get a "log in to comment" prompt instead (the backend requires auth even to list comments). Signed-in users read `GET /reviews/{id}/comments`, post with `POST /reviews/{id}/comments` and can delete their own comments (any comment for an admin — the backend decides finally) via `DELETE /reviews/{id}/comments/{comment_id}`. Every change refreshes both the thread and the court's review list, whose cached comment counts depend on it.


- **[`function RatingSummary({ reviews, average, count }:`](../../frontend/src/pages/courts/CourtDetailPage.tsx#L151)**


  Review summary card: the average rating (or "–" when unrated), the review count, and a 5→1 star histogram computed from the loaded `reviews`, bars scaled to the largest bucket.


- **[`function CourtDetailPage()`](../../frontend/src/pages/courts/CourtDetailPage.tsx#L194)**


  Court detail at `/courts/:id` — public, rendered in `AdaptiveLayout`. Shows the photo gallery with a lightbox, court facts, upcoming facility blocks (BR-08), a day/duration availability picker and the reviews section.

  Data: `GET /courts/{id}` (a failure renders the page's own 404 state), `GET /courts/{id}/availability?date=` for the picked day (day view, outside the OP-02 baseline), `GET /courts/{id}/reviews` and `GET /facility-blocks?court_id=` (only the next three still-running blocks are shown). Signed in, it also loads favorites (`GET /favorites/mine`) to toggle the heart and lets the user mark reviews helpful (`POST /reviews/{id}/helpful`). Venue staff (`VENUE_MANAGER`/`ADMIN`) see reply controls (`PUT`/`DELETE /reviews/{id}/reply`); the backend still checks the manager's venue scope (ADR-008). Picking a free slot navigates to the booking page pre-filled for it, or to `/register` for an anonymous visitor.



### `pages/courts/CourtsPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/courts/CourtsPage.tsx)


- **[`function sortCourts(courts: Court[], sort: Sort): Court[]`](../../frontend/src/pages/courts/CourtsPage.tsx#L40)**


  Returns a sorted copy of `courts` (the input is not mutated). `rating` sorts by average rating then review count, with unrated courts last; the price sorts push courts without a price to the end; `recommended` returns the API order unchanged.


- **[`function CourtsPage()`](../../frontend/src/pages/courts/CourtsPage.tsx#L68)**


  Court catalogue at `/courts` — public, rendered in `AdaptiveLayout` (the app shell when signed in, the marketing layout otherwise). Filters (sport, amenity, indoor/outdoor, debounced search, sort) live in the URL query string so a filtered view is shareable.

  Data: `api.listCourts({ sport, amenity, q })` (`GET /courts`, server-side filtering, previous result kept while refetching); `useCourts()` for the per-sport chip counts; without filters also the "trending" rail (`GET /courts/trending`) and, when signed in, the "recommended" rail (`GET /courts/recommended`). Signed-in users additionally load their favorites (`GET /favorites/mine`) and can toggle a heart on each card (`POST`/`DELETE /favorites/{court_id}`).



### `pages/landing/LandingPage.tsx`

[Zdrojový soubor](../../frontend/src/pages/landing/LandingPage.tsx)


- **[`function HeroBoard({ courtNames }:`](../../frontend/src/pages/landing/LandingPage.tsx#L53)**


  The hero's "today's board": a ruled timetable of courts × hours, set like the schedule pinned up in a clubhouse. Decorative, so hidden from AT.


- **[`function Ticker({ items }:`](../../frontend/src/pages/landing/LandingPage.tsx#L109)**


  A forest band with the sports and promises scrolling past, like a stadium ticker.


- **[`function LandingPage()`](../../frontend/src/pages/landing/LandingPage.tsx#L140)**


  Public landing page at `/` (index route inside `AppLayout`, no login required; loaded eagerly as the first thing an anonymous visitor sees). Renders the hero with the decorative board, a sport ticker, per-sport court counts, "how it works", the feature list, a court showcase, the venue-manager pitch, pricing, FAQ and a closing CTA.

  Data: `useCourts()` (`GET /courts`) for the sport counts and fallback showcase, and `api.listTrendingCourts(7, 4)` (`GET /courts/trending?days=7&limit=4`) — the trending courts are shown only when at least three come back, otherwise the first three courts. `useAuth()` decides whether CTAs lead to `/app/book` (signed in) or `/register`.



## Sdílené komponenty (components/shared/)


### `components/shared/achievement-icon.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/achievement-icon.tsx)


- **[`function AchievementIcon({ achievementKey, className }:`](../../frontend/src/components/shared/achievement-icon.tsx#L36)**


  Lucide icon for an achievement badge, looked up by its backend `key`; unknown keys fall back to the generic `Award` glyph.



### `components/shared/activity-feed-item.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/activity-feed-item.tsx)


- **[`function ActivityFeedItem({ event, dense = false }:`](../../frontend/src/components/shared/activity-feed-item.tsx#L22)**


  One line of the community feed. `dense` drops the card chrome (sidebar previews).



### `components/shared/app-layout.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/app-layout.tsx)


- **[`function RouteLoadingFallback()`](../../frontend/src/components/shared/app-layout.tsx#L14)**


  Skeleton page (header, three tiles, a block) shown while a lazy route chunk or the auth check loads.


- **[`function useScrollReset()`](../../frontend/src/components/shared/app-layout.tsx#L32)**


  Scroll to top on route change (but not on ?query-only changes like tab switches).


- **[`function AppLayout()`](../../frontend/src/components/shared/app-layout.tsx#L40)**


  Public marketing layout — top navbar + full footer.


- **[`function ShellFrame({ children }:`](../../frontend/src/components/shared/app-layout.tsx#L57)**


  Chrome of the signed-in app: skip-to-content link, desktop masthead, mobile top bar, mobile slide-out nav sheet, the ⌘K command menu and the mobile tab bar around `children`. Owns the open state of the mobile menu and search.


- **[`function AppShellLayout()`](../../frontend/src/components/shared/app-layout.tsx#L95)**


  The authenticated `/app/*` shell — masthead navigation, no marketing chrome.


- **[`function AdaptiveLayout()`](../../frontend/src/components/shared/app-layout.tsx#L106)**


  For pages both audiences use (court browsing): inside the app shell when signed in, so navigating to "Courts" from the masthead doesn't drop the user out of the app — the marketing layout otherwise.



### `components/shared/app-nav.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/app-nav.tsx)


- **[`function useNavEntries(): NavEntry[]`](../../frontend/src/components/shared/app-nav.tsx#L33)**


  One flat list — the masthead and the mobile menu render the same entries. Venue staff (manager/admin) additionally get the venue desk link, badged with the pending-approval count.


- **[`function useIsActive()`](../../frontend/src/components/shared/app-nav.tsx#L52)**


  Returns a predicate telling whether a nav entry matches the current path (exact for `end` entries, otherwise the path or any sub-path).


- **[`function CountBadge({ count, className }:`](../../frontend/src/components/shared/app-nav.tsx#L59)**


  Small clay count chip next to a nav label (capped at "99+"); renders nothing for 0 or undefined.


- **[`function VenueStrip()`](../../frontend/src/components/shared/app-nav.tsx#L76)**


  Thin forest strip above the masthead: today's date and whether the venue is open right now (venue-local time, its real hours — ADR-009), plus language + theme. With several venues it counts how many are open.


- **[`function AppMasthead({ onOpenSearch }:`](../../frontend/src/components/shared/app-nav.tsx#L121)**


  Desktop (lg+) masthead: logo, a single row of section links with an ink underline on the active one, then search / notifications / book / account.


- **[`function MobileTopBar({ onOpenSearch }:`](../../frontend/src/components/shared/app-nav.tsx#L179)**


  Mobile (&lt; lg) top bar — logo, search, notifications, account.


- **[`function MobileTabBar({ onOpenMenu }:`](../../frontend/src/components/shared/app-nav.tsx#L203)**


  Mobile (&lt; lg) bottom tab bar — thumb-reach for the four things people do most, with "Book" as a clay tile, and "More" opening the full menu.


- **[`function MobileNavMenu({ onNavigate }:`](../../frontend/src/components/shared/app-nav.tsx#L256)**


  The full menu inside the mobile sheet — set as a programme's contents page: numbered, big condensed links.



### `components/shared/auth-layout.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/auth-layout.tsx)


- **[`function AuthLayout({ title, description, children, footer }: AuthLayoutProps)`](../../frontend/src/components/shared/auth-layout.tsx#L21)**


  Split auth screen: form on the left, a live glimpse of the venue on the right (lg+).



### `components/shared/charts.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/charts.tsx)


Small, dependency-free chart marks for the admin dashboard. Single-series only (no legend needed — the card title names the series), thin marks with 4px rounded data-ends anchored to the baseline, a 2px gap between bars, recessive gridlines, and a hover/focus tooltip on every mark. Text uses text tokens, never the series colour. See DESIGN.md "Data visualisation".


- **[`export interface BarDatum`](../../frontend/src/components/shared/charts.tsx#L15)**


  One bar/row of a chart; `tooltip` overrides the default "label: value" tooltip.


- **[`function niceMax(value: number): number`](../../frontend/src/components/shared/charts.tsx#L23)**


  Rounds a data maximum up to a "nice" axis maximum (1/2/2.5/5/10 × a power of ten, at least 4).


- **[`function ColumnChart(`](../../frontend/src/components/shared/charts.tsx#L32)**


  Vertical bars over a category axis (e.g. demand per hour). The peak bar is drawn in the brand accent so the headline reads without a legend.


- **[`function BarList(`](../../frontend/src/components/shared/charts.tsx#L103)**


  Ranked horizontal bars — label, bar, value. For top-N lists and breakdowns.


- **[`function Heatmap(`](../../frontend/src/components/shared/charts.tsx#L136)**


  Sequential single-hue grid (day × hour occupancy). 0 is a neutral track.



### `components/shared/command-menu.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/command-menu.tsx)


- **[`function normalize(value: string): string`](../../frontend/src/components/shared/command-menu.tsx#L45)**


  Lower-cases and strips diacritics so "kurt" matches "Kurt" and Czech queries match without accents.


- **[`function CommandMenu({ open, onOpenChange }:`](../../frontend/src/components/shared/command-menu.tsx#L53)**


  ⌘K / Ctrl+K palette: every page, every court, and the global toggles.



### `components/shared/confirm-dialog.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/confirm-dialog.tsx)


- **[`function ConfirmDialog(`](../../frontend/src/components/shared/confirm-dialog.tsx#L27)**


  Shared "are you sure?" step for destructive or hard-to-undo actions (cancel a reservation, remove a guest, delete a review, ...) — wrap the mutation call in `onConfirm` rather than firing it straight from a button's onClick.



### `components/shared/countdown.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/countdown.tsx)


- **[`function Countdown({ to, className, onExpire }:`](../../frontend/src/components/shared/countdown.tsx#L8)**


  Live mm:ss (or h:mm:ss) until `to`. Turns urgent in the last minute; calls `onExpire` once when it hits zero (e.g. to refetch a hold that just lapsed).



### `components/shared/court-art.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/court-art.tsx)


A court's cover: its real photo when it has one, otherwise a painted top-down plan of the sport's court — surface colour per sport, chalk lines — crisp and consistent instead of depending on photography that could 404.


- **[`function TennisLines()`](../../frontend/src/components/shared/court-art.tsx#L24)**


  Chalk lines of a tennis court (doubles + singles sidelines, net, service boxes) in the 100×80 viewBox.


- **[`function VolleyballLines()`](../../frontend/src/components/shared/court-art.tsx#L38)**


  Chalk lines of a volleyball court (boundary, net, attack lines) in the 100×80 viewBox.


- **[`function BadmintonLines()`](../../frontend/src/components/shared/court-art.tsx#L50)**


  Chalk lines of a badminton court (boundaries, net, service lines) in the 100×80 viewBox.


- **[`function CourtArt({ sport, indoor, className, compact = false, imageUrl, loading = "lazy", hideMeta = false }: CourtArtProps)`](../../frontend/src/components/shared/court-art.tsx#L91)**


  Renders a court's cover: the uploaded photo (resolved via `assetUrl`) when there is one, otherwise the painted plan for its sport with a sport label. Shows an indoor/outdoor chip when `indoor` is given, unless `compact`/`hideMeta`.



### `components/shared/court-card.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/court-card.tsx)


- **[`function RatingInline({ court, className }:`](../../frontend/src/components/shared/court-card.tsx#L14)**


  Star + average rating + review count for a court, or a translated "no reviews" note when it has none.


- **[`function Price({ court, className }:`](../../frontend/src/components/shared/court-card.tsx#L29)**


  Court's hourly price (CZK), or a "price not set" note when `price_per_hour` is null.


- **[`function AmenityIcons({ court, max = 4 }:`](../../frontend/src/components/shared/court-card.tsx#L41)**


  Up to `max` amenity icons with tooltips, then a "+N" for the rest; renders nothing for a court without amenities.


- **[`function CourtCard({ court, selected = false, onSelect, href, compact = false, isFavorite, onToggleFavorite, className }: CourtCardProps)`](../../frontend/src/components/shared/court-card.tsx#L80)**


  A court in one of three forms: with `href` (and not `compact`) a showcase card with cover art, rating, price, amenities and an optional favourite toggle; with `href` + `compact` a linked row; without `href` a selectable row button (`aria-pressed`) that calls `onSelect` (disabled when no `onSelect` is given).



### `components/shared/empty-state.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/empty-state.tsx)


- **[`function EmptyState({ title, description, action, icon: Icon, size = "default", className }: EmptyStateProps)`](../../frontend/src/components/shared/empty-state.tsx#L18)**


  "Nothing here yet" — always says why it's empty and, where possible, what to do next.



### `components/shared/error-state.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/error-state.tsx)


- **[`function ErrorState({ title, description, onRetry, size = "default", className }: ErrorStateProps)`](../../frontend/src/components/shared/error-state.tsx#L18)**


  Shared "this failed to load" state — the error-path sibling of `EmptyState`, for a query that came back `isError` rather than empty.



### `components/shared/feature-item.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/feature-item.tsx)


- **[`function FeatureItem({ icon: Icon, title, description, active = true, className }: FeatureItemProps)`](../../frontend/src/components/shared/feature-item.tsx#L15)**


  Icon tile + title + short description, used in the About and Help pages' feature lists; greyed out when `active` is false.



### `components/shared/filter-chip.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/filter-chip.tsx)


- **[`function FilterChip(`](../../frontend/src/components/shared/filter-chip.tsx#L7)**


  Toggleable pill for multi-facet filters (amenities, status).



### `components/shared/footer.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/footer.tsx)


- **[`function Footer()`](../../frontend/src/components/shared/footer.tsx#L15)**


  Public-site footer: tagline, three link columns (product, sports, company), the big Courtly wordmark and a copyright bar. The "Book" link goes to `/app/book` for a signed-in user and to `/register` otherwise.



### `components/shared/index.ts`

[Zdrojový soubor](../../frontend/src/components/shared/index.ts)



### `components/shared/language-switcher.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/language-switcher.tsx)


- **[`function LanguageSwitcher({ className }:`](../../frontend/src/components/shared/language-switcher.tsx#L12)**


  "EN / CS" set like a programme's edition marker. Inherits the text colour, so it works on paper and on the forest panel alike.



### `components/shared/logo.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/logo.tsx)


- **[`function LogoMark({ className }:`](../../frontend/src/components/shared/logo.tsx#L7)**


  The Courtly mark — a court plan (outline + net) with a clay ball, on a forest tile. Mirrors public/favicon.svg.


- **[`function Logo({ className, to = "/" }:`](../../frontend/src/components/shared/logo.tsx#L19)**


  Logo mark + "Courtly" wordmark as a router link (to `/` by default).



### `components/shared/marketing.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/marketing.tsx)


- **[`function MarketingSection({ id, children, className, size = "default" }:`](../../frontend/src/components/shared/marketing.tsx#L9)**


  Width/padding wrapper for a marketing page section.


- **[`function FaqList({ items }:`](../../frontend/src/components/shared/marketing.tsx#L19)**


  Native &lt;details&gt; accordion — keyboard/screen-reader accessible for free. Set as a ruled list: numbered questions between hairlines.


- **[`function CtaBand({ title, description, cta, to }:`](../../frontend/src/components/shared/marketing.tsx#L40)**


  Closing call-to-action band — the forest programme cover, with a chalk court plan running off the right edge.



### `components/shared/navbar.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/navbar.tsx)


- **[`function NavItem({ to, children, onClick }:`](../../frontend/src/components/shared/navbar.tsx#L16)**


  Desktop navbar link; the active route gets an ink underline that slides in from the left.


- **[`function Navbar()`](../../frontend/src/components/shared/navbar.tsx#L37)**


  Sticky navbar of the public site: logo, page links, log in / sign up (or "Open app" + account menu when signed in), language and theme switches, and a slide-out sheet with the same links on mobile. Its bottom rule darkens once the page is scrolled. The signed-in product uses the masthead shell instead (app-nav.tsx via app-layout.tsx).



### `components/shared/notifications-bell.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/notifications-bell.tsx)


- **[`function iconFor(type: NotificationType): LucideIcon`](../../frontend/src/components/shared/notifications-bell.tsx#L83)**


  Icon of the category a notification type belongs to; the plain bell for an uncategorised type.


- **[`function NotificationRow({ notification, onOpen }:`](../../frontend/src/components/shared/notifications-bell.tsx#L89)**


  One notification in the popover — category icon, title, message, relative time; unread rows are bold with a clay dot.


- **[`function NotificationsBell()`](../../frontend/src/components/shared/notifications-bell.tsx#L125)**


  Bell button with an unread-count badge (polled every 20 s) that opens the notification popover. When the count rises it refetches the reservation lists, since a notification signals a status change. The list is only fetched while the popover is open and can be filtered to unread; "mark all read" and a link to notification settings sit in its header. Opening a notification marks it read and navigates by type (`NOTIFICATION_DESTINATION`).



### `components/shared/occupancy-timeline.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/occupancy-timeline.tsx)


- **[`function OccupancyTimeline({ opensAt, closesAt, busy, className, compact = false, pick }: OccupancyTimelineProps)`](../../frontend/src/components/shared/occupancy-timeline.tsx#L36)**


  One-day strip from opening to closing time with every busy interval drawn on it.



### `components/shared/page-header.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/page-header.tsx)


- **[`function PageContainer(`](../../frontend/src/components/shared/page-header.tsx#L8)**


  Width + padding wrapper every page body sits in.


- **[`function PageHeader({ title, description, eyebrow, actions, back, className, children }: PageHeaderProps)`](../../frontend/src/components/shared/page-header.tsx#L45)**


  The top of every app page, set like a programme masthead: mono kicker, condensed poster title, a heavy ink rule underneath, then the standfirst.



### `components/shared/password-input.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/password-input.tsx)


- **[`function PasswordInput({ className, ...props }: React.ComponentProps<typeof Input>)`](../../frontend/src/components/shared/password-input.tsx#L10)**


  `Input` with an eye button that toggles the value between masked and plain text. The toggle is skipped in the tab order so keyboard users go straight from field to field; its aria-label is translated.



### `components/shared/pay-dialog.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/pay-dialog.tsx)


- **[`function PayDialog({ reservation, open, onOpenChange }:`](../../frontend/src/components/shared/pay-dialog.tsx#L17)**


  Pay a reservation's quoted price online (ADR-010). The gateway is a test one for now, so the dialog says so and lets you try a declined card.



### `components/shared/player-search.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/player-search.tsx)


- **[`function PlayerSearch(`](../../frontend/src/components/shared/player-search.tsx#L17)**


  Debounced (250 ms) player autocomplete for inviting/adding people. Searches once at least 2 characters are typed (`api.searchPlayers`, needs a signed-in token), hides `excludeIds`, supports ↑/↓/Enter and closes on an outside click. Picking a player calls `onSelect` and clears the field. The result list stays in normal layout flow on purpose so it works inside dialogs (see the inline comment).



### `components/shared/protected-route.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/protected-route.tsx)


- **[`function SessionUnavailable()`](../../frontend/src/components/shared/protected-route.tsx#L18)**


  Shown instead of a redirect to /login when a stored session could not be checked because the server did not answer: the user is still signed in, the check retries on its own, and the button retries at once.


- **[`function ProtectedRoute(`](../../frontend/src/components/shared/protected-route.tsx#L36)**


  Route guard for `/app/*`. While the auth check runs it shows a loading fallback; a signed-out visitor is redirected to `/login` with the original location in `state.from` (so login can send them back); a signed-in user whose role is not in `requireRole` gets a "forbidden" toast and is redirected to `/app`. This is UX only — the backend enforces roles on every endpoint.


- **[`function RedirectIfAuthed({ children }:`](../../frontend/src/components/shared/protected-route.tsx#L64)**


  The inverse of ProtectedRoute — for /login and /register, which a signed-in user shouldn't be able to land back on and resubmit.



### `components/shared/reservation-card.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/reservation-card.tsx)


- **[`function SplitCostDialog(`](../../frontend/src/components/shared/reservation-card.tsx#L66)**


  Shows how the reservation's quoted price splits between the booker and guests (`api.splitReservationCost`, fetched only while open): per-person share, total and each participant's share, or a note when no price is set.


- **[`function ReportResultDialog(`](../../frontend/src/components/shared/reservation-card.tsx#L133)**


  Lets a participant report the result of a completed match (win / loss / draw) via `api.reportMatchResult`. Only possible when the reservation has exactly one guest (the opponent); on success it refreshes the rating queries (`ratings-mine`, `ratings-leaderboard`).


- **[`function OpenToJoinDialog(`](../../frontend/src/components/shared/reservation-card.tsx#L223)**


  Toggles whether a confirmed reservation is an open game other players may ask to join, with an optional note (max 200 chars). Saving hands `(openToJoin, trimmed note)` to `onSave` and closes the dialog.


- **[`function ReviewDialog(`](../../frontend/src/components/shared/reservation-card.tsx#L288)**


  Review form for a completed reservation: 1–5 stars, an optional comment (max 1000 chars) and up to `MAX_REVIEW_IMAGES` photos with local previews (object URLs are revoked when the list changes). Submitting hands everything to `onSubmit`; the upload itself is the caller's job.


- **[`function RescheduleDialog(`](../../frontend/src/components/shared/reservation-card.tsx#L392)**


  Picks a new start for the reservation on the same court, keeping its duration: a day strip, the occupancy timeline and slot grid from `api.getCourtAvailability`, with the reservation's own slot removed from the busy list so it does not block itself. Saving passes the new ISO start/end to `onSubmit` (only when it changed).


- **[`function DateBlock({ iso, muted = false }:`](../../frontend/src/components/shared/reservation-card.tsx#L505)**


  Date block — the scannable anchor on the left of every reservation row.


- **[`function ReservationCard(`](../../frontend/src/components/shared/reservation-card.tsx#L557)**


  One reservation as a "ticket": sport-coloured date stub, court name, status/payment/recurring/open-game badges, price, and a live countdown for a PENDING hold (BR-06) or the decision deadline of a PENDING_APPROVAL request.

  Shows one primary action by status (confirm or request approval, check in on the day, rate it, book again) and an overflow menu with the rest: pay online (ADR-010), invite a guest, open to join, reschedule, download `.ics`, split the cost, report a result and cancel. Cancel/reschedule mirror BR-03 (not once started, and a CONFIRMED one not inside `CANCEL_CUTOFF_HOURS`) and BR-11 (an approved booking on an approval-required court can't be moved) — UX only, the backend enforces the rules. The actual mutations are the caller's callbacks; this component owns only the dialogs and the `.ics` download.



### `components/shared/reservation-detail-dialog.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/reservation-detail-dialog.tsx)


- **[`function Section({ title, count, children }:`](../../frontend/src/components/shared/reservation-detail-dialog.tsx#L52)**


  Titled block inside the reservation sheet, with an optional item count after the title.


- **[`function ReservationTimeline({ reservationId, enabled = true }:`](../../frontend/src/components/shared/reservation-detail-dialog.tsx#L66)**


  Shared timeline used by the reservation sheet and the admin history dialog: every status event of a reservation (`api.getReservationHistory`) with time, actor (or "system") and note. `enabled={false}` defers the fetch.


- **[`function ReservationDetailDialog({ reservation, onClose }: ReservationDetailDialogProps)`](../../frontend/src/components/shared/reservation-detail-dialog.tsx#L112)**


  Side sheet with everything about one reservation: when/where, who's playing, join requests, cost, and the full status timeline.

  Guests can be removed (after a `ConfirmDialog`) while the reservation is PENDING, CONFIRMED or CHECKED_IN; pending join requests are listed only for an open-to-join game and can be accepted or declined; "open chat" creates/opens the reservation's conversation and navigates to it. Payments are fetched only when a price was quoted, and the section stays hidden when the backend refuses them (not the booker or venue staff).



### `components/shared/search-input.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/search-input.tsx)


- **[`function SearchInput(`](../../frontend/src/components/shared/search-input.tsx#L10)**


  Controlled search field with a leading magnifier and a clear (X) button that appears once there is text. Takes the plain string via `onValueChange` instead of a change event; `inputClassName` styles the inner `<input>`.



### `components/shared/section-header.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/section-header.tsx)


- **[`function SectionHeader({ eyebrow, title, description, align = "center", action, className }: SectionHeaderProps)`](../../frontend/src/components/shared/section-header.tsx#L16)**


  Marketing-page section heading (landing, about, help). App pages use PageHeader.



### `components/shared/slot-picker.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/slot-picker.tsx)


- **[`function DayStrip(`](../../frontend/src/components/shared/slot-picker.tsx#L12)**


  Horizontal strip of bookable days (today + MAX_ADVANCE_DAYS).


- **[`function SlotGrid(`](../../frontend/src/components/shared/slot-picker.tsx#L101)**


  Grid of start times grouped by part of day. Free slots select; taken ones can still be clicked (when `onTakenSelect` is given) to offer the waitlist.



### `components/shared/sport-icon.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/sport-icon.tsx)


- **[`function SportIcon({ sport, className }:`](../../frontend/src/components/shared/sport-icon.tsx#L15)**


  Bare Lucide icon for a sport (tennis → circle-dot, volleyball, badminton → feather).


- **[`function SportTile({ sport, size = "md", className }:`](../../frontend/src/components/shared/sport-icon.tsx#L29)**


  The sport's icon in chalk on its court colour — the same surface the painted court illustrations use, so a sport reads the same everywhere.


- **[`function useSportLabels(): Record<SportType, string>`](../../frontend/src/components/shared/sport-icon.tsx#L47)**


  Localized sport display names — read live from the current language.



### `components/shared/sport-picker.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/sport-picker.tsx)


- **[`function SportPicker({ value, onChange }:`](../../frontend/src/components/shared/sport-picker.tsx#L10)**


  Single-choice sport chips with an "any sport" option (team forms, discovery filters).



### `components/shared/star-rating.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/star-rating.tsx)


- **[`function StarRating({ value, className, size = "sm" }: StarRatingProps)`](../../frontend/src/components/shared/star-rating.tsx#L15)**


  Read-only star display for an average rating.


- **[`function StarRatingInput({ value, onChange, className }: StarRatingInputProps)`](../../frontend/src/components/shared/star-rating.tsx#L37)**


  Interactive 1-5 star picker for submitting a review.



### `components/shared/stat-tile.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/stat-tile.tsx)


- **[`function StatTile({ label, value, icon: Icon, hint, tone = "default", to, className }: StatTileProps)`](../../frontend/src/components/shared/stat-tile.tsx#L22)**


  A figure from the programme's "by the numbers" box: a heavy rule on top, mono label, a big condensed numeral, an optional note. No card around it — put several in a grid and the rules line up into a scoreboard.



### `components/shared/status-badge.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/status-badge.tsx)


- **[`function StatusBadge({ status, className }:`](../../frontend/src/components/shared/status-badge.tsx#L7)**


  Badge for a reservation status — translated label, colour from `STATUS_VARIANT`, with a leading dot.


- **[`function PaymentBadge({ status, className }:`](../../frontend/src/components/shared/status-badge.tsx#L17)**


  Badge for a reservation's payment status — translated label, colour from `PAYMENT_STATUS_VARIANT`.



### `components/shared/subsection-heading.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/subsection-heading.tsx)


- **[`function SubsectionHeading({ title, description, action, count, className }: SubsectionHeadingProps)`](../../frontend/src/components/shared/subsection-heading.tsx#L15)**


  Heading for a block inside a page (a dashboard column, an admin panel).



### `components/shared/theme-toggle.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/theme-toggle.tsx)


- **[`function ThemeToggle({ className }:`](../../frontend/src/components/shared/theme-toggle.tsx#L10)**


  Icon button that switches between light and dark theme (`useTheme`); sun/moon icons cross-fade and the tooltip names the target theme.



### `components/shared/time-of-day-select.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/time-of-day-select.tsx)


- **[`function TimeOfDaySelect(`](../../frontend/src/components/shared/time-of-day-select.tsx#L6)**


  Dropdown of half-hour `HH:MM` times from 00:00 to 24:00 (`HALF_HOURS`), used by the admin venue opening-hours and price-rule editors. `label` becomes the trigger's aria-label since the select has no visible label of its own.



### `components/shared/user-avatar.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/user-avatar.tsx)


- **[`function UserAvatar(`](../../frontend/src/components/shared/user-avatar.tsx#L16)**


  The one avatar for a person or team — image when there is one, initials otherwise.



### `components/shared/user-menu.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/user-menu.tsx)


- **[`function UserMenu({ onNavigate }:`](../../frontend/src/components/shared/user-menu.tsx#L19)**


  Signed-in account menu — an avatar button in the masthead / navbar.



### `components/shared/week-calendar.tsx`

[Zdrojový soubor](../../frontend/src/components/shared/week-calendar.tsx)


- **[`function startOfWeek(date: Date): Date`](../../frontend/src/components/shared/week-calendar.tsx#L20)**


  Local midnight of the Monday of `date`'s week.


- **[`function minutesOfDay(reservation: Reservation):`](../../frontend/src/components/shared/week-calendar.tsx#L31)**


  A reservation's start and end as local minutes since its start day's midnight; an end on a later day counts as 24:00, so a booking running to midnight still has a positive length.


- **[`function visibleHours(reservations: Reservation[]):`](../../frontend/src/components/shared/week-calendar.tsx#L42)**


  The hour range to draw: the default {@link OPEN_HOUR}–{@link CLOSE_HOUR}, widened to whole hours so that every one of `reservations` fits (opening hours are per venue, ADR-009).


- **[`function blockStyle(status: Reservation["status"]): string`](../../frontend/src/components/shared/week-calendar.tsx#L54)**


  Colour classes of a reservation block by status; cancelled/expired/other statuses are muted and struck through.


- **[`function layoutDay(reservations: Reservation[], openHour: number, closeHour: number): PositionedReservation[]`](../../frontend/src/components/shared/week-calendar.tsx#L82)**


  Lays out one day's reservations on the `openHour`–`closeHour` grid: clips them to the drawn hours, drops those fully outside, and assigns each the first free lane (greedy, by start time) so overlapping reservations sit side by side. Every block of the day shares the same lane count; blocks are at least 3 % tall.


- **[`function WeekCalendar({ reservations, onSelectReservation }: WeekCalendarProps)`](../../frontend/src/components/shared/week-calendar.tsx#L127)**


  Monday–Sunday calendar of the user's reservations (07:00–22:00 grid by default, widened to fit the shown week's reservations) with previous/this/next-week navigation, a live "now" line and per-status colouring. Below `sm` it shows one day at a time with a day switcher.



## UI primitiva (components/ui/)


### `components/ui/avatar.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/avatar.tsx)


- **[`function Avatar(`](../../frontend/src/components/ui/avatar.tsx#L7)**


  Square-cut avatar frame (Radix Avatar root); `size` (`sm`/`default`/`lg`) also scales the fallback initials via `data-size`.


- **[`function AvatarImage({ className, ...props }: React.ComponentProps<typeof AvatarPrimitive.Image>)`](../../frontend/src/components/ui/avatar.tsx#L28)**


  The avatar's image; Radix only shows it once it has loaded, otherwise the fallback stays.


- **[`function AvatarFallback({ className, ...props }: React.ComponentProps<typeof AvatarPrimitive.Fallback>)`](../../frontend/src/components/ui/avatar.tsx#L39)**


  Initials shown while the image loads or when there is none — uppercase display type sized to the parent avatar.


- **[`function AvatarBadge({ className, ...props }: React.ComponentProps<"span">)`](../../frontend/src/components/ui/avatar.tsx#L53)**


  Small status dot pinned to the avatar's bottom-right corner.


- **[`function AvatarGroup({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/avatar.tsx#L67)**


  Horizontal overlapping stack of avatars, each ringed in the card colour to separate them.



### `components/ui/badge.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/badge.tsx)


- **[`export interface BadgeProps extends React.ComponentProps<"span">, VariantProps<typeof badgeVariants>`](../../frontend/src/components/ui/badge.tsx#L33)**


  Props of `Badge`: span props + a `variant`, `asChild` (render the child element via Radix Slot) and `dot`.


- **[`function Badge({ className, variant, asChild = false, dot = false, children, ...props }: BadgeProps)`](../../frontend/src/components/ui/badge.tsx#L40)**


  Mono, uppercase, square-cut status/metadata chip; `variant` picks the tone, `dot` adds a leading dot in the same colour.



### `components/ui/button.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/button.tsx)


- **[`export interface ButtonProps`](../../frontend/src/components/ui/button.tsx#L50)**


  Props of `Button`: native button attributes + `variant`/`size`, `asChild` and `isLoading`.


- **[`function Button({ className, variant, size, asChild = false, isLoading = false, children, disabled, ...props }: ButtonProps)`](../../frontend/src/components/ui/button.tsx#L60)**


  The app's button. `asChild` renders the child element (e.g. a router `Link`) via Radix Slot instead of a `<button>`; `isLoading` prepends a spinner, sets `aria-busy` and disables the button (not applied with `asChild`).



### `components/ui/card.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/card.tsx)


- **[`function Card({ className, interactive = false, ...props }: React.ComponentProps<"div"> &`](../../frontend/src/components/ui/card.tsx#L8)**


  Surface container — a sheet of programme paper: hairline rule, sharp corners, no shadow (DESIGN.md "Elevation"). Pass `interactive` for a clickable card; its rule darkens to ink on hover.


- **[`function CardHeader({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/card.tsx#L23)**


  Card header grid: title/description column, plus a right-aligned column when a `CardAction` is present.


- **[`function CardTitle({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/card.tsx#L37)**


  Card heading text.


- **[`function CardDescription({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/card.tsx#L48)**


  Muted secondary line under the card title.


- **[`function CardAction({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/card.tsx#L53)**


  Slot for a control (button, menu) aligned to the top-right of the card header.


- **[`function CardContent({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/card.tsx#L64)**


  Card body wrapper.


- **[`function CardFooter({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/card.tsx#L69)**


  Bottom row of the card, for actions or summary text.



### `components/ui/dialog.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/dialog.tsx)


- **[`function Dialog(props: React.ComponentProps<typeof DialogPrimitive.Root>)`](../../frontend/src/components/ui/dialog.tsx#L9)**


  Modal dialog root (Radix Dialog) — owns the open state.


- **[`function DialogTrigger(props: React.ComponentProps<typeof DialogPrimitive.Trigger>)`](../../frontend/src/components/ui/dialog.tsx#L14)**


  Element that opens the dialog on click.


- **[`function DialogPortal(props: React.ComponentProps<typeof DialogPrimitive.Portal>)`](../../frontend/src/components/ui/dialog.tsx#L19)**


  Portals dialog content to the end of `document.body`.


- **[`function DialogClose(props: React.ComponentProps<typeof DialogPrimitive.Close>)`](../../frontend/src/components/ui/dialog.tsx#L24)**


  Element that closes the dialog on click.


- **[`function DialogOverlay({ className, ...props }: React.ComponentProps<typeof DialogPrimitive.Overlay>)`](../../frontend/src/components/ui/dialog.tsx#L29)**


  Dimmed backdrop rendered behind dialog and sheet content.


- **[`function CloseButton({ className }:`](../../frontend/src/components/ui/dialog.tsx#L43)**


  Top-right X button shared by `DialogContent` and `SheetContent`; its screen-reader label is translated (`common.close`).


- **[`function DialogContent(`](../../frontend/src/components/ui/dialog.tsx#L61)**


  Dialog panel with overlay: a bottom sheet on mobile, a centred modal from `sm` up. `showCloseButton={false}` hides the built-in X (e.g. when the footer already has a Cancel button).


- **[`function SheetContent(`](../../frontend/src/components/ui/dialog.tsx#L91)**


  Side panel — for a detail view that keeps the list it came from in context.


- **[`function DialogHeader({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/dialog.tsx#L120)**


  Stack for the dialog title and description.


- **[`function DialogFooter({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/dialog.tsx#L125)**


  Action row of a dialog — stacked full-width on mobile, right-aligned from `sm` up.


- **[`function DialogTitle({ className, ...props }: React.ComponentProps<typeof DialogPrimitive.Title>)`](../../frontend/src/components/ui/dialog.tsx#L136)**


  Dialog heading; Radix wires it to the dialog's `aria-labelledby`.


- **[`function DialogDescription({ className, ...props }: React.ComponentProps<typeof DialogPrimitive.Description>)`](../../frontend/src/components/ui/dialog.tsx#L147)**


  Muted supporting text; Radix wires it to the dialog's `aria-describedby`.



### `components/ui/dropdown-menu.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/dropdown-menu.tsx)


- **[`function DropdownMenu(props: React.ComponentProps<typeof DropdownMenuPrimitive.Root>)`](../../frontend/src/components/ui/dropdown-menu.tsx#L8)**


  Dropdown menu root (Radix DropdownMenu) — owns the open state.


- **[`function DropdownMenuPortal(props: React.ComponentProps<typeof DropdownMenuPrimitive.Portal>)`](../../frontend/src/components/ui/dropdown-menu.tsx#L13)**


  Portals menu content to the end of `document.body`.


- **[`function DropdownMenuTrigger(props: React.ComponentProps<typeof DropdownMenuPrimitive.Trigger>)`](../../frontend/src/components/ui/dropdown-menu.tsx#L18)**


  Element that toggles the menu.


- **[`function DropdownMenuGroup(props: React.ComponentProps<typeof DropdownMenuPrimitive.Group>)`](../../frontend/src/components/ui/dropdown-menu.tsx#L23)**


  Groups related menu items (no visual chrome of its own).


- **[`function DropdownMenuContent(`](../../frontend/src/components/ui/dropdown-menu.tsx#L28)**


  The floating menu panel, portalled and animated.


- **[`function DropdownMenuItem(`](../../frontend/src/components/ui/dropdown-menu.tsx#L51)**


  A selectable menu row; supports `inset` alignment and a `destructive` variant.


- **[`function DropdownMenuCheckboxItem(`](../../frontend/src/components/ui/dropdown-menu.tsx#L77)**


  Menu row with a toggleable check mark (`checked` / `onCheckedChange`).


- **[`function DropdownMenuRadioGroup(props: React.ComponentProps<typeof DropdownMenuPrimitive.RadioGroup>)`](../../frontend/src/components/ui/dropdown-menu.tsx#L104)**


  Holds radio items; exactly one value is selected (`value` / `onValueChange`).


- **[`function DropdownMenuRadioItem(`](../../frontend/src/components/ui/dropdown-menu.tsx#L109)**


  Menu row in a radio group, with a check mark when selected.


- **[`function DropdownMenuLabel(`](../../frontend/src/components/ui/dropdown-menu.tsx#L134)**


  Non-interactive section heading inside the menu; `inset` aligns it with icon-bearing items.


- **[`function DropdownMenuSeparator({ className, ...props }: React.ComponentProps<typeof DropdownMenuPrimitive.Separator>)`](../../frontend/src/components/ui/dropdown-menu.tsx#L150)**


  Hairline between menu sections.


- **[`function DropdownMenuShortcut({ className, ...props }: React.ComponentProps<"span">)`](../../frontend/src/components/ui/dropdown-menu.tsx#L161)**


  Right-aligned keyboard-shortcut hint inside a menu item.


- **[`function DropdownMenuSub(props: React.ComponentProps<typeof DropdownMenuPrimitive.Sub>)`](../../frontend/src/components/ui/dropdown-menu.tsx#L172)**


  Root of a nested sub-menu.


- **[`function DropdownMenuSubTrigger(`](../../frontend/src/components/ui/dropdown-menu.tsx#L177)**


  Menu row that opens a sub-menu; shows a trailing chevron.


- **[`function DropdownMenuSubContent(`](../../frontend/src/components/ui/dropdown-menu.tsx#L201)**


  Floating panel of a nested sub-menu.



### `components/ui/field-styles.ts`

[Zdrojový soubor](../../frontend/src/components/ui/field-styles.ts)


- **[`export const fieldBase =`](../../frontend/src/components/ui/field-styles.ts#L2)**


  Shared look for text-entry fields (Input, Textarea, chat composer).



### `components/ui/input.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/input.tsx)


- **[`function Input({ className, type, ...props }: React.ComponentProps<"input">)`](../../frontend/src/components/ui/input.tsx#L8)**


  Single-line text input styled with the shared `fieldBase` look; also styles native file inputs.



### `components/ui/kbd.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/kbd.tsx)


- **[`function Kbd({ className, ...props }: React.ComponentProps<"kbd">)`](../../frontend/src/components/ui/kbd.tsx#L6)**


  Inline keyboard-key cap (e.g. the ⌘K hint), rendered as a `<kbd>`.



### `components/ui/label.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/label.tsx)


- **[`function Label({ className, ...props }: React.ComponentProps<typeof LabelPrimitive.Root>)`](../../frontend/src/components/ui/label.tsx#L7)**


  Form label (Radix Label) — clicking it focuses the associated control; dims when the peer control is disabled.



### `components/ui/popover.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/popover.tsx)


- **[`function Popover(props: React.ComponentProps<typeof PopoverPrimitive.Root>)`](../../frontend/src/components/ui/popover.tsx#L7)**


  Popover root (Radix Popover) — owns the open state.


- **[`function PopoverTrigger(props: React.ComponentProps<typeof PopoverPrimitive.Trigger>)`](../../frontend/src/components/ui/popover.tsx#L12)**


  Element that toggles the popover.


- **[`function PopoverContent(`](../../frontend/src/components/ui/popover.tsx#L17)**


  Floating, portalled popover panel; keeps 12px from viewport edges (`collisionPadding`).



### `components/ui/progress.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/progress.tsx)


- **[`function Progress(`](../../frontend/src/components/ui/progress.tsx#L7)**


  Thin progress bar (Radix Progress). `value` is a 0–100 percentage, clamped; `tone` picks the fill colour.



### `components/ui/select.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/select.tsx)


- **[`function Select(props: React.ComponentProps<typeof SelectPrimitive.Root>)`](../../frontend/src/components/ui/select.tsx#L8)**


  Select root (Radix Select) — owns the chosen value and open state.


- **[`function SelectGroup(props: React.ComponentProps<typeof SelectPrimitive.Group>)`](../../frontend/src/components/ui/select.tsx#L13)**


  Groups related options, optionally with a `SelectLabel`.


- **[`function SelectValue(props: React.ComponentProps<typeof SelectPrimitive.Value>)`](../../frontend/src/components/ui/select.tsx#L18)**


  Renders the selected option's text (or the placeholder) inside the trigger.


- **[`function SelectTrigger(`](../../frontend/src/components/ui/select.tsx#L23)**


  The field-like button that opens the select, with a trailing chevron.


- **[`function SelectContent(`](../../frontend/src/components/ui/select.tsx#L46)**


  Portalled option list; defaults to `popper` positioning so it is at least as wide as the trigger.


- **[`function SelectLabel({ className, ...props }: React.ComponentProps<typeof SelectPrimitive.Label>)`](../../frontend/src/components/ui/select.tsx#L77)**


  Non-interactive heading for a group of options.


- **[`function SelectItem({ className, children, ...props }: React.ComponentProps<typeof SelectPrimitive.Item>)`](../../frontend/src/components/ui/select.tsx#L88)**


  One selectable option, with a check mark when chosen.


- **[`function SelectSeparator({ className, ...props }: React.ComponentProps<typeof SelectPrimitive.Separator>)`](../../frontend/src/components/ui/select.tsx#L109)**


  Hairline between option groups.


- **[`function SelectScrollUpButton({ className, ...props }: React.ComponentProps<typeof SelectPrimitive.ScrollUpButton>)`](../../frontend/src/components/ui/select.tsx#L120)**


  Scroll affordance shown at the top of a long option list.


- **[`function SelectScrollDownButton(`](../../frontend/src/components/ui/select.tsx#L133)**


  Scroll affordance shown at the bottom of a long option list.



### `components/ui/separator.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/separator.tsx)


- **[`function Separator(`](../../frontend/src/components/ui/separator.tsx#L7)**


  Hairline divider (Radix Separator); decorative by default, so screen readers skip it.



### `components/ui/skeleton.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/skeleton.tsx)


- **[`function Skeleton({ className, ...props }: React.ComponentProps<"div">)`](../../frontend/src/components/ui/skeleton.tsx#L4)**


  Shimmering placeholder — mirror the shape of the content it stands in for.



### `components/ui/sonner.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/sonner.tsx)


- **[`function Toaster(props: ToasterProps)`](../../frontend/src/components/ui/sonner.tsx#L9)**


  App-wide toast host (sonner), themed to the current light/dark theme with the app's status icons and colours; sits higher on mobile so toasts clear the bottom navigation.



### `components/ui/switch.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/switch.tsx)


- **[`function Switch(`](../../frontend/src/components/ui/switch.tsx#L7)**


  On/off toggle (Radix Switch) — square-cut track that fills with ink when checked; `size` `sm` for dense rows.



### `components/ui/tabs.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/tabs.tsx)


- **[`function Tabs({ className, ...props }: React.ComponentProps<typeof TabsPrimitive.Root>)`](../../frontend/src/components/ui/tabs.tsx#L7)**


  Tabs root (Radix Tabs) — owns the active tab value.


- **[`function TabsList(`](../../frontend/src/components/ui/tabs.tsx#L15)**


  `segmented` — a ruled toggle strip for switching views of the same data (filters, list/calendar); the active cell fills with ink. `line` — an underlined bar for page-level sections; the active tab gets a thick ink underline, like a programme's section marker.


- **[`function TabsTrigger({ className, ...props }: React.ComponentProps<typeof TabsPrimitive.Trigger>)`](../../frontend/src/components/ui/tabs.tsx#L40)**


  One tab button inside a `TabsList`; styling follows the list's `variant`.


- **[`function TabsContent({ className, ...props }: React.ComponentProps<typeof TabsPrimitive.Content>)`](../../frontend/src/components/ui/tabs.tsx#L58)**


  Panel shown while its matching tab is active.



### `components/ui/textarea.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/textarea.tsx)


- **[`function Textarea({ className, ...props }: React.ComponentProps<"textarea">)`](../../frontend/src/components/ui/textarea.tsx#L7)**


  Multi-line text input styled with the shared `fieldBase` look.



### `components/ui/tooltip.tsx`

[Zdrojový soubor](../../frontend/src/components/ui/tooltip.tsx)


- **[`function TooltipProvider({ delayDuration = 250, ...props }: React.ComponentProps<typeof TooltipPrimitive.Provider>)`](../../frontend/src/components/ui/tooltip.tsx#L7)**


  Shares tooltip timing for its subtree; mounted once near the app root (250 ms default delay).


- **[`function TooltipContent(`](../../frontend/src/components/ui/tooltip.tsx#L12)**


  Portalled, ink-coloured tooltip bubble.


- **[`function Tooltip(`](../../frontend/src/components/ui/tooltip.tsx#L36)**


  One-shot tooltip: wraps a single focusable trigger.

