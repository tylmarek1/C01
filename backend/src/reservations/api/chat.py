"""Chat API — direct messages, per-reservation chats and team chats share
one `Conversation`/`Message` model (team chats are opened via
`api/teams.py`). Messages are created only through REST; the
`/ws/chat` WebSocket just pushes new messages, deletions and reactions
to connected participants via the in-process `chat_hub` (ADR-004)."""

import asyncio
import uuid
from datetime import datetime, timezone

import jwt
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from reservations import chat, chat_hub, deps
from reservations.deps import get_current_user, get_db
from reservations.images import compress_and_store_chat_attachment
from reservations.models import (
    ALLOWED_REACTION_EMOJI,
    Conversation,
    ConversationParticipant,
    Message,
    MessageReaction,
    Reservation,
    ReservationGuest,
    User,
)
from reservations.schemas.chat import (
    ConversationOut,
    MessageCreate,
    MessageOut,
    MessageReactionSummary,
    ReactionToggle,
)
from reservations.security import decode_access_token

router = APIRouter(tags=["chat"])


def _last_messages(
    db: Session, conversation_ids: list[uuid.UUID]
) -> dict[uuid.UUID, Message]:
    """Return the newest message of each given conversation, keyed by
    conversation id (conversations with no messages are absent). One query
    for all conversations; the first row per conversation wins."""
    if not conversation_ids:
        return {}
    by_conversation: dict[uuid.UUID, Message] = {}
    stmt = (
        select(Message)
        .where(Message.conversation_id.in_(conversation_ids))
        .order_by(Message.conversation_id, Message.created_at.desc())
    )
    for message in db.scalars(stmt):
        by_conversation.setdefault(message.conversation_id, message)
    return by_conversation


def _participants(
    db: Session, conversation_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[User]]:
    """Return the participating users of each given conversation, keyed by
    conversation id, in one query."""
    if not conversation_ids:
        return {}
    by_conversation: dict[uuid.UUID, list[User]] = {}
    stmt = (
        select(ConversationParticipant.conversation_id, User)
        .join(User, User.id == ConversationParticipant.user_id)
        .where(ConversationParticipant.conversation_id.in_(conversation_ids))
    )
    for conversation_id, user in db.execute(stmt).all():
        by_conversation.setdefault(conversation_id, []).append(user)
    return by_conversation


def _attach_reactions(
    db: Session, messages: list[Message], viewer_id: uuid.UUID
) -> list[Message]:
    """Bulk-query-then-transient-attribute pattern (same as reviews.py's
    _attach_images) — one query for the whole message list, not one per
    message. Groups raw MessageReaction rows into per-emoji summaries."""
    if not messages:
        return messages
    message_ids = [message.id for message in messages]
    rows = db.execute(
        select(
            MessageReaction.message_id, MessageReaction.emoji, MessageReaction.user_id
        ).where(MessageReaction.message_id.in_(message_ids))
    ).all()
    by_message: dict[uuid.UUID, dict[str, list[uuid.UUID]]] = {}
    for message_id, emoji, user_id in rows:
        by_message.setdefault(message_id, {}).setdefault(emoji, []).append(user_id)

    for message in messages:
        emoji_map = by_message.get(message.id, {})
        message.reactions = [
            MessageReactionSummary(
                emoji=emoji, count=len(user_ids), reacted_by_me=viewer_id in user_ids
            )
            for emoji, user_ids in sorted(
                emoji_map.items(),
                key=lambda item: ALLOWED_REACTION_EMOJI.index(item[0]),
            )
        ]
    return messages


@router.get("/conversations", response_model=list[ConversationOut])
def list_my_conversations(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[ConversationOut]:
    """List every conversation the caller participates in, with last message,
    participants and the caller's unread count.

    Sorted by most recent activity: the last message's time, or the
    conversation's creation time when it has no messages yet."""
    my_rows = db.execute(
        select(
            ConversationParticipant.conversation_id,
            ConversationParticipant.last_read_at,
        ).where(ConversationParticipant.user_id == current_user.id)
    ).all()
    if not my_rows:
        return []
    last_read_by_conversation = dict(my_rows)
    conversation_ids = list(last_read_by_conversation)

    conversations = list(
        db.scalars(
            select(Conversation)
            .where(Conversation.id.in_(conversation_ids))
            .order_by(Conversation.created_at.desc())
        )
    )
    last_messages = _last_messages(db, conversation_ids)
    participants_by_conversation = _participants(db, conversation_ids)

    results: list[ConversationOut] = []
    for conversation in conversations:
        last_read_at = last_read_by_conversation.get(conversation.id)
        unread_count = chat.count_unread(
            db, conversation.id, current_user.id, last_read_at
        )
        results.append(
            chat.to_conversation_out(
                conversation,
                participants_by_conversation.get(conversation.id, []),
                last_messages.get(conversation.id),
                unread_count,
            )
        )
    results.sort(
        key=lambda c: c.last_message.created_at if c.last_message else c.created_at,
        reverse=True,
    )
    return results


@router.post("/chat/dm/{user_id}", response_model=ConversationOut)
def open_dm(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    """Open (get or create) the direct-message conversation with another player.

    The DM is unique per pair of users, so repeated calls return the same
    conversation. Raises 400 for yourself, 404 if the player doesn't exist."""
    if user_id == current_user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot message yourself")
    other = db.get(User, user_id)
    if other is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Player not found")

    conversation = chat.get_or_create_dm_conversation(db, current_user.id, user_id)
    db.commit()
    participants, last_message, _last_read_at, unread_count = (
        chat.get_conversation_context(db, conversation.id, current_user.id)
    )
    return chat.to_conversation_out(
        conversation, participants, last_message, unread_count
    )


@router.get("/reservations/{reservation_id}/chat", response_model=ConversationOut)
def open_reservation_chat(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationOut:
    """Open (get or create) the group chat attached to a reservation.

    Only the booker or an invited guest may open it (403 otherwise, 404 if
    the reservation doesn't exist). Each call re-syncs participants with
    the reservation's current booker and guests (new guests are added;
    removed ones are not pruned)."""
    reservation = db.get(Reservation, reservation_id)
    if reservation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reservation not found")

    is_booker = reservation.user_id == current_user.id
    is_guest = (
        db.scalar(
            select(ReservationGuest)
            .where(ReservationGuest.reservation_id == reservation_id)
            .where(ReservationGuest.user_id == current_user.id)
        )
        is not None
    )
    if not (is_booker or is_guest):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not part of this reservation")

    conversation = chat.get_or_create_reservation_conversation(db, reservation)
    db.commit()

    participants, last_message, _last_read_at, unread_count = (
        chat.get_conversation_context(db, conversation.id, current_user.id)
    )
    return chat.to_conversation_out(
        conversation, participants, last_message, unread_count
    )


@router.get(
    "/conversations/{conversation_id}/messages", response_model=list[MessageOut]
)
def list_messages(
    conversation_id: uuid.UUID,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Message]:
    """Return up to `limit` (max 200) most recent messages, oldest first, with
    reaction summaries.

    Participants only (403 otherwise). Side effect: marks the conversation
    read for the caller by setting `last_read_at` to the database's `now()`
    and committing."""
    if not chat.is_participant(db, conversation_id, current_user.id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Not a participant in this conversation"
        )

    messages = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(min(limit, 200))
        )
    )
    messages.reverse()
    _attach_reactions(db, messages, current_user.id)

    # Opening a conversation's history marks it read — the same "viewing it
    # is acknowledging it" semantics as a real chat app, one less endpoint
    # than a dedicated POST .../read.
    my_row = db.scalar(
        select(ConversationParticipant)
        .where(ConversationParticipant.conversation_id == conversation_id)
        .where(ConversationParticipant.user_id == current_user.id)
    )
    if my_row is not None:
        # The database's clock, like Message.created_at it is compared with
        # in chat.count_unread: mixing it with the app's clock miscounts a just-read
        # message as unread whenever the two clocks drift apart.
        my_row.last_read_at = func.now()
        db.commit()

    return messages


# Only the endpoints below that touch chat_hub's live socket registry are
# async (send_message, send_message_image, delete_message, react_to_message,
# and the WebSocket route) — the same accepted blocking-DB-call-on-the-
# event-loop tradeoff worker.py's tick() already makes; not warranted at
# this app's scale to bridge threads for it.
@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    """Post a text message to a conversation and push it to other participants.

    Participants only (403 otherwise); body validation is `MessageCreate`'s.
    The message is committed first, then broadcast as a `"message"` event
    over `/ws/chat` to the other participants connected to this process."""
    if not chat.is_participant(db, conversation_id, current_user.id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Not a participant in this conversation"
        )

    message = Message(
        conversation_id=conversation_id, sender_id=current_user.id, body=payload.body
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    message.reactions = []

    await _broadcast_new_message(db, conversation_id, current_user.id, message)
    return message


@router.post(
    "/conversations/{conversation_id}/messages/image",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def send_message_image(
    conversation_id: uuid.UUID,
    file: UploadFile = File(...),
    body: str = Form(default=""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    """Post an image message (multipart: `file`, optional `body` caption).

    Participants only (403). The image is validated, compressed and stored
    by `images.compress_and_store_chat_attachment` (400 for an unsupported,
    oversized or invalid image); the caption is stripped and truncated to
    1000 characters. Committed, then broadcast like `send_message`."""
    if not chat.is_participant(db, conversation_id, current_user.id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Not a participant in this conversation"
        )

    raw = file.file.read()
    image_url = compress_and_store_chat_attachment(file, raw)

    message = Message(
        conversation_id=conversation_id,
        sender_id=current_user.id,
        body=body.strip()[:1000],
        image_url=image_url,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    message.reactions = []

    await _broadcast_new_message(db, conversation_id, current_user.id, message)
    return message


async def _broadcast_new_message(
    db: Session, conversation_id: uuid.UUID, sender_id: uuid.UUID, message: Message
) -> None:
    """Push a just-committed message as a `"message"` WebSocket event to every
    participant except its sender (only those currently connected receive
    it)."""
    recipients = [
        uid for uid in chat.participant_ids(db, conversation_id) if uid != sender_id
    ]
    await chat_hub.broadcast(
        recipients,
        {
            "type": "message",
            "conversation_id": str(conversation_id),
            "message": MessageOut.model_validate(message).model_dump(mode="json"),
        },
    )


@router.delete(
    "/conversations/{conversation_id}/messages/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Soft-delete one of the caller's own messages.

    The row stays as a tombstone: body and image are cleared and
    `deleted_at` is set. Other participants get a `"message_deleted"`
    WebSocket event. Raises 404 if the message isn't in this conversation,
    403 if the caller isn't its sender."""
    message = db.get(Message, message_id)
    if message is None or message.conversation_id != conversation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")
    if message.sender_id != current_user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "You can only delete your own messages"
        )

    # Soft delete: a tombstone reads better mid-conversation than the row
    # just disappearing. Clear the content so a deleted message doesn't
    # keep serving its text/image after the fact.
    message.body = ""
    message.image_url = None
    message.deleted_at = datetime.now(timezone.utc)
    db.commit()

    recipients = [
        uid
        for uid in chat.participant_ids(db, conversation_id)
        if uid != current_user.id
    ]
    await chat_hub.broadcast(
        recipients,
        {
            "type": "message_deleted",
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
        },
    )


@router.post(
    "/conversations/{conversation_id}/messages/{message_id}/reactions",
    response_model=MessageOut,
)
async def react_to_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    payload: ReactionToggle,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    """Toggle the caller's emoji reaction on a message.

    Adds the reaction if absent, removes it if present, then broadcasts a
    `"reaction"` event (with `action` `added`/`removed`) to the other
    participants and returns the message with updated reaction summaries.

    Raises:
        403: caller is not a participant.
        404: message not in this conversation.
        409: message was deleted, or a concurrent duplicate toggle hit the
            unique constraint ("Try again").
        400: emoji is not in `ALLOWED_REACTION_EMOJI`."""
    if not chat.is_participant(db, conversation_id, current_user.id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Not a participant in this conversation"
        )
    message = db.get(Message, message_id)
    if message is None or message.conversation_id != conversation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")
    if message.deleted_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This message was deleted")

    emoji = payload.emoji
    if emoji not in ALLOWED_REACTION_EMOJI:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unsupported reaction")

    existing = db.scalar(
        select(MessageReaction)
        .where(MessageReaction.message_id == message_id)
        .where(MessageReaction.user_id == current_user.id)
        .where(MessageReaction.emoji == emoji)
    )
    if existing is not None:
        db.delete(existing)
        action = "removed"
    else:
        db.add(
            MessageReaction(message_id=message_id, user_id=current_user.id, emoji=emoji)
        )
        action = "added"
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Try again") from exc

    recipients = [
        uid
        for uid in chat.participant_ids(db, conversation_id)
        if uid != current_user.id
    ]
    await chat_hub.broadcast(
        recipients,
        {
            "type": "reaction",
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
            "emoji": emoji,
            "user_id": str(current_user.id),
            "action": action,
        },
    )

    _attach_reactions(db, [message], current_user.id)
    return message


def _websocket_user(user_id: uuid.UUID) -> User | None:
    """Load the socket's user in a session that is closed again at once, so
    the open socket holds no database connection (see `chat_websocket`)."""
    with deps.session_factory() as db:
        return db.get(User, user_id)


@router.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket) -> None:
    """Real-time push channel for chat (receive-only for the client).

    The client must send `{"type": "auth", "token": "<JWT>"}` as its first
    frame within 5 seconds (not a query-string token, ADR-004); a missing,
    invalid or late token, or an unknown user, closes the socket with
    1008 (policy violation). After that the socket is registered in
    `chat_hub` until the client disconnects; incoming frames are ignored.

    The user lookup runs in its own short-lived session that is closed
    before the socket starts waiting: a socket stays open for as long as the
    tab does, and a `get_db` dependency would hold its pooled connection
    (`idle in transaction`) all that time — fifteen open tabs exhausted the
    pool and stalled every other request (multi-agent browser simulation, 2026-12-07)."""
    await websocket.accept()
    try:
        auth_frame = await asyncio.wait_for(websocket.receive_json(), timeout=5)
        token = auth_frame.get("token") if isinstance(auth_frame, dict) else None
        if not token:
            raise ValueError("missing token")
        user_id = uuid.UUID(decode_access_token(token))
    except WebSocketDisconnect:
        # The client is already gone — closing an already-closed socket
        # would itself raise, so there's nothing left to do here.
        return
    except (TimeoutError, ValueError, jwt.PyJWTError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user = await run_in_threadpool(_websocket_user, user_id)
    if user is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    chat_hub.register(user.id, websocket)
    try:
        while True:
            # The client only receives over this socket (sending goes
            # through the REST POST above, one validation path instead of
            # two) — this just blocks until disconnect.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        chat_hub.unregister(user.id, websocket)
