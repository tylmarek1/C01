<!-- Generováno skriptem docs/wiki/gen-code-reference.py z docstringů v kódu. Neupravujte ručně: upravte docstring v kódu a skript spusťte znovu. -->

# API: všechny endpointy

[← Domů](README.md) · [Backend: moduly a funkce](08-backend.md) · [Frontend](09-frontend.md)

Každý HTTP a WebSocket endpoint backendu. Popis je první odstavec docstringu obsluhující funkce, odkaz vede na její řádek v kódu. Stejné popisy ukazuje i běžící aplikace na `http://localhost:8000/docs` (Swagger UI) a `/redoc`, protože FastAPI z docstringu skládá popis endpointu.

Zdokumentováno **145 z 145** (100 %).

| Modul | Endpointů |
|---|---|
| [`api/activity.py`](#apiactivitypy) | 1 |
| [`api/admin.py`](#apiadminpy) | 6 |
| [`api/auth.py`](#apiauthpy) | 6 |
| [`api/challenges.py`](#apichallengespy) | 3 |
| [`api/chat.py`](#apichatpy) | 9 |
| [`api/courts.py`](#apicourtspy) | 15 |
| [`api/facility_blocks.py`](#apifacility_blockspy) | 4 |
| [`api/favorites.py`](#apifavoritespy) | 3 |
| [`api/notifications.py`](#apinotificationspy) | 6 |
| [`api/payments.py`](#apipaymentspy) | 6 |
| [`api/push.py`](#apipushpy) | 3 |
| [`api/ratings.py`](#apiratingspy) | 3 |
| [`api/reservations.py`](#apireservationspy) | 26 |
| [`api/reviews.py`](#apireviewspy) | 12 |
| [`api/social.py`](#apisocialpy) | 7 |
| [`api/stats.py`](#apistatspy) | 4 |
| [`api/teams.py`](#apiteamspy) | 17 |
| [`api/venues.py`](#apivenuespy) | 10 |
| [`api/waitlist.py`](#apiwaitlistpy) | 4 |


## api/activity.py

[Zdrojový soubor](../../backend/src/reservations/api/activity.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/activity/feed` | [`get_activity_feed`](../../backend/src/reservations/api/activity.py#L18) | Return recent activity events of the players the caller follows. |


## api/admin.py

[Zdrojový soubor](../../backend/src/reservations/api/admin.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/admin/stats` | [`get_stats`](../../backend/src/reservations/api/admin.py#L68) | Return the dashboard statistics for the caller's venues (ADR-008). |

| `GET` | `/admin/users` | [`list_users`](../../backend/src/reservations/api/admin.py#L169) | List user accounts, newest first, with their reservation counters. |

| `PATCH` | `/admin/users/{user_id}/role` | [`update_user_role`](../../backend/src/reservations/api/admin.py#L222) | Change a user's role (PLAYER, VENUE_MANAGER or ADMIN). |

| `GET` | `/admin/reservations/export.csv` | [`export_reservations_csv`](../../backend/src/reservations/api/admin.py#L310) | Download the caller's venues' reservations as a CSV file. |

| `GET` | `/admin/courts/{court_id}/utilization` | [`get_court_utilization`](../../backend/src/reservations/api/admin.py#L375) | Return a weekday × hour occupancy grid for one court over the last `days` days. |

| `GET` | `/admin/audit-log` | [`list_audit_log`](../../backend/src/reservations/api/admin.py#L466) | List audit-log entries, newest first (ADR-007). |


## api/auth.py

[Zdrojový soubor](../../backend/src/reservations/api/auth.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `POST` | `/auth/register` | [`register`](../../backend/src/reservations/api/auth.py#L49) | Create a player account and sign it in immediately (201 with a token and the user). |

| `POST` | `/auth/login` | [`login`](../../backend/src/reservations/api/auth.py#L83) | Exchange email and password for a JWT bearer token and the user. |

| `GET` | `/auth/me` | [`me`](../../backend/src/reservations/api/auth.py#L112) | The signed-in user's profile (401 without a valid token). |

| `PATCH` | `/auth/me` | [`update_me`](../../backend/src/reservations/api/auth.py#L118) | Change the signed-in user's display name; returns the updated profile. |

| `POST` | `/auth/me/avatar` | [`upload_avatar`](../../backend/src/reservations/api/auth.py#L131) | Upload a new profile picture for the signed-in user. The image is validated and re-compressed by `images.compress_and_store_avatar` (400 for a non-image, an unsupported type, or a file over the size limit); the returned profile carries the new `avatar_url`. |

| `POST` | `/auth/me/calendar-token` | [`issue_calendar_token`](../../backend/src/reservations/api/auth.py#L149) | (Re)issues the opaque token used to authenticate the personal .ics calendar feed URL — regenerating invalidates any link handed out before. |


## api/challenges.py

[Zdrojový soubor](../../backend/src/reservations/api/challenges.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/challenges` | [`list_challenges`](../../backend/src/reservations/api/challenges.py#L24) | List every challenge (newest start first) with how many players completed it. |

| `POST` | `/challenges` | [`create_challenge`](../../backend/src/reservations/api/challenges.py#L52) | Create a new challenge (venue manager or admin only). |

| `GET` | `/challenges/mine` | [`my_challenge_progress`](../../backend/src/reservations/api/challenges.py#L79) | Return the caller's progress on every challenge, awarding any newly met. |


## api/chat.py

[Zdrojový soubor](../../backend/src/reservations/api/chat.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/conversations` | [`list_my_conversations`](../../backend/src/reservations/api/chat.py#L122) | List every conversation the caller participates in, with last message, participants and the caller's unread count. |

| `POST` | `/chat/dm/{user_id}` | [`open_dm`](../../backend/src/reservations/api/chat.py#L173) | Open (get or create) the direct-message conversation with another player. |

| `GET` | `/reservations/{reservation_id}/chat` | [`open_reservation_chat`](../../backend/src/reservations/api/chat.py#L199) | Open (get or create) the group chat attached to a reservation. |

| `GET` | `/conversations/{conversation_id}/messages` | [`list_messages`](../../backend/src/reservations/api/chat.py#L240) | Return up to `limit` (max 200) most recent messages, oldest first, with reaction summaries. |

| `POST` | `/conversations/{conversation_id}/messages` | [`send_message`](../../backend/src/reservations/api/chat.py#L296) | Post a text message to a conversation and push it to other participants. |

| `POST` | `/conversations/{conversation_id}/messages/image` | [`send_message_image`](../../backend/src/reservations/api/chat.py#L329) | Post an image message (multipart: `file`, optional `body` caption). |

| `DELETE` | `/conversations/{conversation_id}/messages/{message_id}` | [`delete_message`](../../backend/src/reservations/api/chat.py#L388) | Soft-delete one of the caller's own messages. |

| `POST` | `/conversations/{conversation_id}/messages/{message_id}/reactions` | [`react_to_message`](../../backend/src/reservations/api/chat.py#L435) | Toggle the caller's emoji reaction on a message. |

| `WS` | `/ws/chat` | [`chat_websocket`](../../backend/src/reservations/api/chat.py#L510) | Real-time push channel for chat (receive-only for the client). |


## api/courts.py

[Zdrojový soubor](../../backend/src/reservations/api/courts.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/courts` | [`list_courts`](../../backend/src/reservations/api/courts.py#L131) | Search courts, ordered by name and paginated; public. |

| `GET` | `/courts/trending` | [`list_trending_courts`](../../backend/src/reservations/api/courts.py#L177) | Most-booked active courts over the last `days` days (by reservations *created* in that window that actually became bookings — confirmed, checked in, completed or no-show), most bookings first; public. Gallery images are not attached. |

| `GET` | `/courts/recommended` | [`list_recommended_courts`](../../backend/src/reservations/api/courts.py#L204) | Courts of the sport the player books most, that they haven't tried yet — a simple, explainable heuristic rather than anything ML-based. Falls back gracefully (any unplayed court, then just top-rated overall) instead of ever coming back empty once someone's a regular. |

| `GET` | `/courts/{court_id}` | [`get_court`](../../backend/src/reservations/api/courts.py#L256) | Detail of one active court with its rating summary and gallery images; public. 404 if missing or inactive. |

| `GET` | `/courts/{court_id}/availability` | [`get_court_availability`](../../backend/src/reservations/api/courts.py#L270) | Busy timeline of one court for a venue-local calendar day; public. |

| `GET` | `/courts/{court_id}/availability/check` | [`check_court_availability`](../../backend/src/reservations/api/courts.py#L355) | OP-02 — is this court free for exactly this interval? Public and read-only; a snapshot, so only Create actually guarantees the slot. |

| `POST` | `/courts` | [`create_court`](../../backend/src/reservations/api/courts.py#L393) | Create a court in a venue the caller manages (ADR-008). |

| `PATCH` | `/courts/{court_id}` | [`update_court`](../../backend/src/reservations/api/courts.py#L424) | Partially update a court (only the fields sent are changed), including `active` to retire or restore it. Manager of the court's venue or admin; 403 otherwise, 404 if the court doesn't exist. |

| `POST` | `/courts/{court_id}/image` | [`upload_court_image`](../../backend/src/reservations/api/courts.py#L444) | Replace the court's main (cover) image. The upload is validated and re-compressed by `images.compress_and_store_court_image` (400 if it isn't an acceptable image). Manager of the court's venue or admin; 403 otherwise, 404 if the court doesn't exist. |

| `POST` | `/courts/{court_id}/images` | [`add_court_gallery_image`](../../backend/src/reservations/api/courts.py#L467) | Append a photo to the court's gallery (201), returning the court with its updated gallery. Manager of the court's venue or admin (403 otherwise), 404 if the court doesn't exist; 400 once the gallery already has `MAX_GALLERY_IMAGES` photos or if the upload isn't an acceptable image. |

| `DELETE` | `/courts/{court_id}/images/{image_id}` | [`delete_court_gallery_image`](../../backend/src/reservations/api/courts.py#L501) | Remove one gallery photo and return the court with its remaining gallery. Manager of the court's venue or admin (403 otherwise); 404 if the court or the image (on this court) isn't found. The stored file is not deleted. |

| `DELETE` | `/courts/{court_id}` | [`delete_court`](../../backend/src/reservations/api/courts.py#L524) | Permanently remove a court — distinct from deactivating one (`active=False`), which is what retires a court that has actually been used. Only ever allowed for a court with no reservation history, so this can't destroy real booking history; the deactivate flag is the tool for that case. |

| `GET` | `/courts/{court_id}/price-rules` | [`get_price_rules`](../../backend/src/reservations/api/courts.py#L600) | The court's time-of-week rates (ADR-009); outside them its `price_per_hour` applies. |

| `PUT` | `/courts/{court_id}/price-rules` | [`replace_price_rules`](../../backend/src/reservations/api/courts.py#L610) | Replaces every rule of the court. Prices already quoted to existing reservations don't change (`Reservation.price_total`). |

| `GET` | `/courts/{court_id}/quote` | [`quote_court_price`](../../backend/src/reservations/api/courts.py#L663) | What a booking of exactly this slot would cost right now. |


## api/facility_blocks.py

[Zdrojový soubor](../../backend/src/reservations/api/facility_blocks.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/facility-blocks` | [`list_facility_blocks`](../../backend/src/reservations/api/facility_blocks.py#L35) | List facility blocks in start-time order, optionally for one court. |

| `POST` | `/facility-blocks` | [`create_facility_block`](../../backend/src/reservations/api/facility_blocks.py#L108) | Close a court for an interval, optionally every week (BR-08). |

| `DELETE` | `/facility-blocks/series/{series_id}` | [`delete_facility_block_series`](../../backend/src/reservations/api/facility_blocks.py#L154) | Delete every occurrence of a recurring facility block. |

| `DELETE` | `/facility-blocks/{block_id}` | [`delete_facility_block`](../../backend/src/reservations/api/facility_blocks.py#L181) | Delete one facility block, reopening the court for that interval. |


## api/favorites.py

[Zdrojový soubor](../../backend/src/reservations/api/favorites.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/favorites/mine` | [`list_my_favorites`](../../backend/src/reservations/api/favorites.py#L19) | List the caller's favorite courts, most recently favorited first. |

| `POST` | `/favorites/{court_id}` | [`add_favorite`](../../backend/src/reservations/api/favorites.py#L35) | Mark a court as one of the caller's favorites. |

| `DELETE` | `/favorites/{court_id}` | [`remove_favorite`](../../backend/src/reservations/api/favorites.py#L60) | Remove a court from the caller's favorites. |


## api/notifications.py

[Zdrojový soubor](../../backend/src/reservations/api/notifications.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/notifications/preferences` | [`get_notification_preferences`](../../backend/src/reservations/api/notifications.py#L28) | The notification types the caller has muted (muted types are neither stored nor pushed). |

| `PUT` | `/notifications/preferences` | [`update_notification_preferences`](../../backend/src/reservations/api/notifications.py#L36) | Replace the caller's set of muted notification types (duplicates removed, stored sorted); returns the stored set. |

| `GET` | `/notifications` | [`list_notifications`](../../backend/src/reservations/api/notifications.py#L51) | The caller's 100 most recent notifications, newest first, read and unread. |

| `GET` | `/notifications/unread-count` | [`unread_count`](../../backend/src/reservations/api/notifications.py#L65) | How many of the caller's notifications are unread, as `{"count": n}` — polled by the frontend's notification badge. |

| `POST` | `/notifications/{notification_id}/read` | [`mark_read`](../../backend/src/reservations/api/notifications.py#L79) | Mark one of the caller's notifications as read and return it. Idempotent: an already-read notification keeps its original `read_at`. 404 if it doesn't exist or belongs to someone else. |

| `POST` | `/notifications/read-all` | [`mark_all_read`](../../backend/src/reservations/api/notifications.py#L99) | Mark every unread notification of the caller as read; returns `{"updated": n}` with how many changed. |


## api/payments.py

[Zdrojový soubor](../../backend/src/reservations/api/payments.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `POST` | `/reservations/{reservation_id}/payments` | [`pay_for_reservation`](../../backend/src/reservations/api/payments.py#L28) | Charge the reservation's quoted price (`price_total`) to its booker. A declined charge answers 402 and leaves a FAILED payment behind. |

| `POST` | `/reservations/{reservation_id}/payments/cash` | [`record_cash_payment`](../../backend/src/reservations/api/payments.py#L59) | A manager of the court's venue took the price at the desk. |

| `GET` | `/reservations/{reservation_id}/payments` | [`list_reservation_payments`](../../backend/src/reservations/api/payments.py#L82) | Every payment of one reservation, newest first — for its booker or a manager of the court's venue (403 otherwise, 404 if it doesn't exist). |

| `GET` | `/payments` | [`list_payments`](../../backend/src/reservations/api/payments.py#L105) | Newest first, for the venues the caller manages (every venue for an admin) — where a manager finds cash to hand back and failed refunds. |

| `POST` | `/payments/{payment_id}/cash-refund` | [`hand_back_cash`](../../backend/src/reservations/api/payments.py#L145) | A released reservation's cash was handed back at the desk: marks a `REFUND_PENDING` cash payment as refunded. Manager of the court's venue or admin (403 otherwise); 404 if the payment doesn't exist, 409 if it isn't a cash payment awaiting its refund. |

| `POST` | `/payments/{payment_id}/retry-refund` | [`retry_failed_refund`](../../backend/src/reservations/api/payments.py#L161) | Give a refund the gateway kept refusing another round of attempts: a `REFUND_FAILED` payment goes back to `REFUND_PENDING` with its attempt counter reset, for the background worker to retry (ADR-010). Manager of the court's venue or admin (403 otherwise); 404 if the payment doesn't exist, 409 unless it is `REFUND_FAILED`. |


## api/push.py

[Zdrojový soubor](../../backend/src/reservations/api/push.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/push/public-key` | [`get_public_key`](../../backend/src/reservations/api/push.py#L21) | The server's VAPID public key, which the browser needs to create a push subscription; public. |

| `POST` | `/push/subscribe` | [`subscribe`](../../backend/src/reservations/api/push.py#L27) | Register the caller's browser push subscription (204). |

| `DELETE` | `/push/subscribe` | [`unsubscribe`](../../backend/src/reservations/api/push.py#L61) | Remove the caller's push subscription for the given `endpoint` (204). Idempotent: succeeds even if the subscription no longer exists or belongs to another user, in which case nothing is deleted. |


## api/ratings.py

[Zdrojový soubor](../../backend/src/reservations/api/ratings.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `POST` | `/reservations/{reservation_id}/result` | [`report_match_result`](../../backend/src/reservations/api/ratings.py#L43) | Report the winner (or a draw) of a completed 1-on-1 reservation. |

| `GET` | `/ratings/me` | [`my_ratings`](../../backend/src/reservations/api/ratings.py#L167) | List the caller's skill ratings — one row per sport they have a rated match in (no row exists for a sport never played). |

| `GET` | `/ratings/leaderboard` | [`rating_leaderboard`](../../backend/src/reservations/api/ratings.py#L178) | Top-rated players for one sport, highest rating first. |


## api/reservations.py

[Zdrojový soubor](../../backend/src/reservations/api/reservations.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `POST` | `/reservations` | [`create_reservation`](../../backend/src/reservations/api/reservations.py#L145) | OP-01 Create — hold a court slot for the caller as a `PENDING` reservation. |

| `GET` | `/reservations` | [`list_my_reservations`](../../backend/src/reservations/api/reservations.py#L214) | List the caller's own reservations, newest start first, paginated with `limit`/`offset`; each item carries the status of its latest payment. |

| `GET` | `/reservations/admin` | [`list_all_reservations`](../../backend/src/reservations/api/reservations.py#L234) | Manager view: reservations on the courts the caller manages (every court for an admin, ADR-008), newest start first, optionally filtered by `status`, paginated. Each item also carries its guests and latest payment status. 403 for a plain player. |

| `GET` | `/reservations/shared-with-me` | [`list_shared_reservations`](../../backend/src/reservations/api/reservations.py#L258) | Reservations on which the caller is a guest (invited or accepted via a join request), newest start first. |

| `GET` | `/reservations/open` | [`list_open_games`](../../backend/src/reservations/api/reservations.py#L272) | "Find a partner" browse — upcoming confirmed reservations the booker has opened up for other players to request a guest spot on. |

| `GET` | `/reservations/frequent-teammates` | [`list_frequent_teammates`](../../backend/src/reservations/api/reservations.py#L303) | People who've shown up on the same reservation as you — either you invited them, or they invited you — ranked by how often, to power a quick-invite list. |

| `GET` | `/reservations/join-requests/mine` | [`list_my_join_requests`](../../backend/src/reservations/api/reservations.py#L340) | The caller's own join requests to other players' open games, with their status, newest first. |

| `GET` | `/reservations/calendar.ics` | [`personal_calendar_feed`](../../backend/src/reservations/api/reservations.py#L353) | A stable, subscribable .ics feed URL — calendar apps can't send a Bearer header, so a long opaque token in the query string stands in for one (see POST /auth/me/calendar-token). |

| `POST` | `/reservations/series` | [`create_reservation_series`](../../backend/src/reservations/api/reservations.py#L382) | Book the same weekly slot for `weeks` consecutive weeks as `PENDING` holds. |

| `GET` | `/reservations/{reservation_id}/history` | [`get_reservation_history`](../../backend/src/reservations/api/reservations.py#L549) | Audit trail of one reservation: every recorded event (created, state transitions, time changes) in chronological order. Owner or a manager of the court's venue; 403 otherwise, 404 if the reservation doesn't exist. |

| `POST` | `/reservations/{reservation_id}/confirm` | [`confirm_reservation`](../../backend/src/reservations/api/reservations.py#L568) | OP-03 Confirm — the player's confirmation of a `PENDING` hold. |

| `POST` | `/reservations/{reservation_id}/approve` | [`approve_reservation`](../../backend/src/reservations/api/reservations.py#L619) | OP-05 Approve — a venue manager accepts a `PENDING_APPROVAL` request. |

| `POST` | `/reservations/{reservation_id}/reject` | [`reject_reservation`](../../backend/src/reservations/api/reservations.py#L659) | OP-06 Reject — a venue manager declines a `PENDING_APPROVAL` request; the slot is released. |

| `POST` | `/reservations/{reservation_id}/check-in` | [`check_in_reservation`](../../backend/src/reservations/api/reservations.py#L705) | Mark a `CONFIRMED` reservation as `CHECKED_IN` (the player has arrived). |

| `POST` | `/reservations/{reservation_id}/cancel` | [`cancel_reservation`](../../backend/src/reservations/api/reservations.py#L727) | OP-04 Cancel — withdraw a `PENDING` hold, a `PENDING_APPROVAL` request or a `CONFIRMED` booking. |

| `PATCH` | `/reservations/{reservation_id}/reschedule` | [`reschedule_reservation`](../../backend/src/reservations/api/reservations.py#L782) | Move a `PENDING` or `CONFIRMED` reservation to a different time on the same court. |

| `GET` | `/reservations/{reservation_id}/guests` | [`list_guests`](../../backend/src/reservations/api/reservations.py#L885) | Guests on a reservation in invitation order. Owner or a manager of the court's venue; 403 otherwise, 404 if missing. |

| `POST` | `/reservations/{reservation_id}/guests` | [`invite_guest`](../../backend/src/reservations/api/reservations.py#L905) | Add a registered user (by `user_id` or `email`) as a guest on a reservation. |

| `DELETE` | `/reservations/{reservation_id}/guests/{user_id}` | [`remove_guest`](../../backend/src/reservations/api/reservations.py#L982) | Remove a guest from a reservation (204). Owner or a manager of the court's venue (403 otherwise); 404 if the reservation or the guest isn't found. |

| `PATCH` | `/reservations/{reservation_id}/open` | [`set_open_to_join`](../../backend/src/reservations/api/reservations.py#L1004) | Open or close a `CONFIRMED` reservation for "find a partner" join requests. |

| `GET` | `/reservations/{reservation_id}/join-requests` | [`list_join_requests`](../../backend/src/reservations/api/reservations.py#L1042) | Join requests received for a reservation, oldest first. Owner or a manager of the court's venue; 403 otherwise, 404 if missing. |

| `POST` | `/reservations/{reservation_id}/join-requests` | [`request_to_join`](../../backend/src/reservations/api/reservations.py#L1062) | Ask to join another player's open game as a guest. |

| `POST` | `/reservations/{reservation_id}/join-requests/{request_id}/accept` | [`accept_join_request`](../../backend/src/reservations/api/reservations.py#L1131) | Accept a pending join request: the requester becomes a guest. |

| `POST` | `/reservations/{reservation_id}/join-requests/{request_id}/decline` | [`decline_join_request`](../../backend/src/reservations/api/reservations.py#L1200) | Decline a pending join request and notify the requester. |

| `GET` | `/reservations/{reservation_id}/ics` | [`download_reservation_ics`](../../backend/src/reservations/api/reservations.py#L1235) | Download one reservation as an .ics calendar file (attachment). Owner or a manager of the court's venue; 403 otherwise, 404 if missing. |

| `GET` | `/reservations/{reservation_id}/split` | [`split_reservation_cost`](../../backend/src/reservations/api/reservations.py#L1252) | A calculator only — nothing is charged. Splits the reservation's `price_total` (the price frozen when it was booked, ADR-009) evenly across the booker and their guests. |


## api/reviews.py

[Zdrojový soubor](../../backend/src/reservations/api/reviews.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `POST` | `/reviews` | [`create_review`](../../backend/src/reservations/api/reviews.py#L119) | Review the court of one of the caller's completed reservations. |

| `GET` | `/courts/{court_id}/reviews` | [`list_court_reviews`](../../backend/src/reservations/api/reviews.py#L160) | List a court's reviews, newest first, with photos, helpful votes and comment counts. |

| `GET` | `/reviews/mine` | [`list_my_reviews`](../../backend/src/reservations/api/reviews.py#L182) | List the reviews the caller has written, newest first, fully decorated like `list_court_reviews`. |

| `POST` | `/reviews/{review_id}/helpful` | [`toggle_review_helpful`](../../backend/src/reservations/api/reviews.py#L199) | Toggle the caller's "helpful" vote on a review and return the updated review. Raises 404 if the review doesn't exist. Voting on your own review is not prevented. |

| `DELETE` | `/reviews/{review_id}` | [`delete_review`](../../backend/src/reservations/api/reviews.py#L228) | Delete one of the caller's own reviews together with its photos' rows, helpful votes and comments (explicit child deletes, since the models have no cascading relationship). Raises 404 / 403 (not the author). Stored image files are not removed from disk. |

| `PUT` | `/reviews/{review_id}/reply` | [`reply_to_review`](../../backend/src/reservations/api/reviews.py#L264) | Set or replace the venue's public reply to a review. |

| `DELETE` | `/reviews/{review_id}/reply` | [`delete_review_reply`](../../backend/src/reservations/api/reviews.py#L290) | Remove the venue's reply from a review. Same access rules and errors as `reply_to_review`. |

| `POST` | `/reviews/{review_id}/images` | [`add_review_image`](../../backend/src/reservations/api/reviews.py#L315) | Attach a photo to one of the caller's own reviews (multipart `file`). |

| `DELETE` | `/reviews/{review_id}/images/{image_id}` | [`delete_review_image`](../../backend/src/reservations/api/reviews.py#L355) | Remove one photo from one of the caller's own reviews and return the updated review. Raises 404 if the review or the photo (within that review) doesn't exist, 403 if the caller isn't the author. |

| `GET` | `/reviews/{review_id}/comments` | [`list_review_comments`](../../backend/src/reservations/api/reviews.py#L382) | List a review's comments, oldest first. Any signed-in user; 404 if the review doesn't exist. |

| `POST` | `/reviews/{review_id}/comments` | [`add_review_comment`](../../backend/src/reservations/api/reviews.py#L406) | Add a comment to a review as the caller. Any signed-in user; 404 if the review doesn't exist; body validation is `ReviewCommentCreate`'s. |

| `DELETE` | `/reviews/{review_id}/comments/{comment_id}` | [`delete_review_comment`](../../backend/src/reservations/api/reviews.py#L430) | Delete a review comment — its author or an admin only (403 otherwise). Raises 404 if the comment doesn't exist or belongs to another review. |


## api/social.py

[Zdrojový soubor](../../backend/src/reservations/api/social.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/users/search` | [`search_players`](../../backend/src/reservations/api/social.py#L48) | Search players by name, or browse the public-player directory. |

| `GET` | `/users/{user_id}/profile` | [`get_player_profile`](../../backend/src/reservations/api/social.py#L214) | Return a player's profile as seen by the caller. |

| `PUT` | `/users/me/profile` | [`update_my_profile`](../../backend/src/reservations/api/social.py#L256) | Update the caller's own bio and/or profile visibility. |

| `POST` | `/users/{user_id}/follow` | [`follow_player`](../../backend/src/reservations/api/social.py#L274) | Follow another player. |

| `DELETE` | `/users/{user_id}/follow` | [`unfollow_player`](../../backend/src/reservations/api/social.py#L316) | Stop following a player. Idempotent — 204 even if not following. |

| `GET` | `/users/{user_id}/followers` | [`list_followers`](../../backend/src/reservations/api/social.py#L349) | List who follows the given player, most recent follow first. |

| `GET` | `/users/{user_id}/following` | [`list_following`](../../backend/src/reservations/api/social.py#L373) | List whom the given player follows, most recent follow first. |


## api/stats.py

[Zdrojový soubor](../../backend/src/reservations/api/stats.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/achievements` | [`list_achievement_catalog`](../../backend/src/reservations/api/stats.py#L24) | Every achievement that can be earned (key, title, description, icon); public, without per-user progress. |

| `GET` | `/achievements/mine` | [`list_my_achievements`](../../backend/src/reservations/api/stats.py#L33) | The full achievement catalog with `earned_at` set on the ones the caller has unlocked (null otherwise). |

| `GET` | `/stats/me` | [`get_my_stats`](../../backend/src/reservations/api/stats.py#L65) | The caller's player statistics: completed reservations, hours played (rounded to 0.1 h), distinct courts and sports played, current weekly streak, and unlocked/total achievement counts. |

| `GET` | `/stats/leaderboard` | [`get_leaderboard`](../../backend/src/reservations/api/stats.py#L104) | Players ranked by number of `COMPLETED` reservations (top `limit`, default 20), with their total hours played. Any authenticated user. Ranks are numbered 1..n over the returned rows, without gaps. |


## api/teams.py

[Zdrojový soubor](../../backend/src/reservations/api/teams.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `POST` | `/teams` | [`create_team`](../../backend/src/reservations/api/teams.py#L133) | Create a team with the caller as its OWNER and set up its chat. |

| `GET` | `/teams/mine` | [`list_my_teams`](../../backend/src/reservations/api/teams.py#L164) | List every team the caller belongs to (any role), newest team first, each with its full roster. |

| `GET` | `/teams/discover` | [`discover_teams`](../../backend/src/reservations/api/teams.py#L185) | Public teams the caller isn't already in — the browsable counterpart to /teams/mine, same "public unless opted out" shape as GET /users/search browsing public player profiles. `q` is a case-insensitive substring of the team name (LIKE wildcards in it are matched literally). |

| `GET` | `/teams/join-requests/mine` | [`list_my_join_requests`](../../backend/src/reservations/api/teams.py#L237) | Every pending request the caller has out, across all teams — lets the discover grid show "Requested" instead of letting them queue up a second request for the same team after a page reload. |

| `GET` | `/teams/{team_id}` | [`get_team`](../../backend/src/reservations/api/teams.py#L253) | Return a team with its roster. Members only: 404 if the team doesn't exist, 403 if the caller isn't on it. |

| `PATCH` | `/teams/{team_id}` | [`update_team`](../../backend/src/reservations/api/teams.py#L266) | Partially update a team's details (only fields sent are changed). |

| `POST` | `/teams/{team_id}/avatar` | [`upload_team_avatar`](../../backend/src/reservations/api/teams.py#L298) | Upload a new team avatar (multipart `file`) — owner or captain only. |

| `GET` | `/teams/{team_id}/chat` | [`get_team_chat`](../../backend/src/reservations/api/teams.py#L319) | Open (get or create) the team's group conversation, re-syncing its participants to the current roster. Members only (404 / 403). |

| `POST` | `/teams/{team_id}/members` | [`add_team_member`](../../backend/src/reservations/api/teams.py#L340) | Add a player to the team directly, by `user_id` or by exact `email`. |

| `PATCH` | `/teams/{team_id}/members/{user_id}/role` | [`set_member_role`](../../backend/src/reservations/api/teams.py#L381) | Promote a member to CAPTAIN or demote a captain back to MEMBER. |

| `DELETE` | `/teams/{team_id}/members/{user_id}` | [`remove_team_member`](../../backend/src/reservations/api/teams.py#L419) | Remove a member from the team, or leave it yourself. |

| `POST` | `/teams/{team_id}/join-requests` | [`request_to_join`](../../backend/src/reservations/api/teams.py#L480) | Ask to join a public team; notifies its owner and captains. |

| `GET` | `/teams/{team_id}/join-requests` | [`list_join_requests`](../../backend/src/reservations/api/teams.py#L543) | List the team's pending join requests, oldest first — owner or captain only (404 / 403). |

| `POST` | `/teams/{team_id}/join-requests/{request_id}/accept` | [`accept_join_request`](../../backend/src/reservations/api/teams.py#L581) | Accept a pending join request — owner or captain only. |

| `POST` | `/teams/{team_id}/join-requests/{request_id}/decline` | [`decline_join_request`](../../backend/src/reservations/api/teams.py#L628) | Decline a pending join request — owner or captain only. |

| `DELETE` | `/teams/{team_id}/join-requests/{request_id}` | [`cancel_join_request`](../../backend/src/reservations/api/teams.py#L659) | Withdraw the caller's own pending join request (hard delete). |

| `DELETE` | `/teams/{team_id}` | [`delete_team`](../../backend/src/reservations/api/teams.py#L681) | Permanently delete a team — owner only (403 otherwise, 404 if missing). |


## api/venues.py

[Zdrojový soubor](../../backend/src/reservations/api/venues.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `GET` | `/venues` | [`list_venues`](../../backend/src/reservations/api/venues.py#L86) | List venues by name, each with its number of active courts. |

| `GET` | `/venues/mine` | [`list_my_venues`](../../backend/src/reservations/api/venues.py#L108) | List the venues the caller manages (ADR-008) — every venue for an admin. |

| `GET` | `/venues/{venue_id}` | [`get_venue`](../../backend/src/reservations/api/venues.py#L125) | Return one venue with its active-court count. |

| `POST` | `/venues` | [`create_venue`](../../backend/src/reservations/api/venues.py#L135) | Create a venue (admin only, ADR-008). |

| `PATCH` | `/venues/{venue_id}` | [`update_venue`](../../backend/src/reservations/api/venues.py#L162) | Partially update a venue's name, address, description or `active` flag. |

| `GET` | `/venues/{venue_id}/managers` | [`list_venue_managers`](../../backend/src/reservations/api/venues.py#L190) | List who manages this venue, oldest assignment first. |

| `PUT` | `/venues/{venue_id}/managers/{user_id}` | [`assign_venue_manager`](../../backend/src/reservations/api/venues.py#L206) | Assign a venue manager to a venue (admin only, ADR-008). Idempotent. |

| `DELETE` | `/venues/{venue_id}/managers/{user_id}` | [`unassign_venue_manager`](../../backend/src/reservations/api/venues.py#L239) | Remove a manager's assignment to a venue (admin only). |

| `GET` | `/venues/{venue_id}/opening-hours` | [`get_opening_hours`](../../backend/src/reservations/api/venues.py#L281) | Return the venue's weekly opening hours (ADR-009, BR-04). |

| `PUT` | `/venues/{venue_id}/opening-hours` | [`replace_opening_hours`](../../backend/src/reservations/api/venues.py#L294) | Replace the venue's whole weekly opening hours (ADR-009, BR-04). |


## api/waitlist.py

[Zdrojový soubor](../../backend/src/reservations/api/waitlist.py)


| Metoda | Cesta | Funkce | Popis |
|---|---|---|---|

| `POST` | `/waitlist` | [`join_waitlist`](../../backend/src/reservations/api/waitlist.py#L73) | Join the waitlist for a slot that is currently taken. |

| `GET` | `/waitlist/mine` | [`list_my_waitlist`](../../backend/src/reservations/api/waitlist.py#L137) | List the caller's waitlist entries in every status, newest first. |

| `POST` | `/waitlist/{entry_id}/accept` | [`accept_waitlist_offer`](../../backend/src/reservations/api/waitlist.py#L150) | Accept a waitlist offer, booking the offered slot for the caller. |

| `POST` | `/waitlist/{entry_id}/cancel` | [`cancel_waitlist_entry`](../../backend/src/reservations/api/waitlist.py#L242) | Leave the waitlist for a slot. |
