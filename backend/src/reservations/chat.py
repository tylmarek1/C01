"""Chat conversations — DM and per-reservation group chat. This module owns
persistence and membership rules (same split as lifecycle.py/
waitlist_service.py: real logic here, not in the router); live delivery is
chat_hub.py's in-process WebSocket registry."""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from reservations.models import (
    Conversation,
    ConversationKind,
    ConversationParticipant,
    Message,
    Reservation,
    ReservationGuest,
    Team,
    TeamMember,
    User,
)
from reservations.schemas.chat import ConversationOut, MessageOut


def _dm_key(user_a: uuid.UUID, user_b: uuid.UUID) -> str:
    """Order-independent key for the DM between two users (`"<smaller
    uuid>:<larger uuid>"`), so A→B and B→A resolve to the same conversation."""
    a, b = sorted((str(user_a), str(user_b)))
    return f"{a}:{b}"


def get_or_create_dm_conversation(
    db: Session, user_a: uuid.UUID, user_b: uuid.UUID
) -> Conversation:
    """Return the DM conversation between `user_a` and `user_b`, creating it
    with both as participants if it doesn't exist yet.

    Flushes (to get the new conversation's id) but does not commit.
    """
    key = _dm_key(user_a, user_b)
    existing = db.scalar(select(Conversation).where(Conversation.dm_key == key))
    if existing is not None:
        return existing

    conversation = Conversation(kind=ConversationKind.DM, dm_key=key)
    db.add(conversation)
    db.flush()
    db.add(ConversationParticipant(conversation_id=conversation.id, user_id=user_a))
    db.add(ConversationParticipant(conversation_id=conversation.id, user_id=user_b))
    db.flush()
    return conversation


def get_or_create_reservation_conversation(
    db: Session, reservation: Reservation
) -> Conversation:
    """Get-or-create, and re-sync participants to the reservation's current
    booker + guests (its `ReservationGuest` rows) every call — cheaper and less bug-prone than
    keeping a separate membership-change hook in every place a guest is
    added/removed. A guest who's later removed keeps their read history
    (harmless) rather than being pruned."""
    conversation = db.scalar(
        select(Conversation).where(Conversation.reservation_id == reservation.id)
    )
    if conversation is None:
        conversation = Conversation(
            kind=ConversationKind.RESERVATION, reservation_id=reservation.id
        )
        db.add(conversation)
        db.flush()

    current_user_ids = {reservation.user_id} | set(
        db.scalars(
            select(ReservationGuest.user_id).where(
                ReservationGuest.reservation_id == reservation.id
            )
        )
    )
    existing_participant_ids = set(
        db.scalars(
            select(ConversationParticipant.user_id).where(
                ConversationParticipant.conversation_id == conversation.id
            )
        )
    )
    for user_id in current_user_ids - existing_participant_ids:
        db.add(
            ConversationParticipant(conversation_id=conversation.id, user_id=user_id)
        )
    db.flush()
    return conversation


def get_or_create_team_conversation(db: Session, team: Team) -> Conversation:
    """Get-or-create, and fully sync participants to the team's current
    roster every call — unlike a reservation guest, team membership is a
    deliberate, ongoing relationship, so a member removed from the team
    also loses the conversation immediately rather than keeping stale
    access to it."""
    conversation = db.scalar(
        select(Conversation).where(Conversation.team_id == team.id)
    )
    if conversation is None:
        conversation = Conversation(kind=ConversationKind.TEAM, team_id=team.id)
        db.add(conversation)
        db.flush()

    current_user_ids = set(
        db.scalars(select(TeamMember.user_id).where(TeamMember.team_id == team.id))
    )
    existing_rows = list(
        db.scalars(
            select(ConversationParticipant).where(
                ConversationParticipant.conversation_id == conversation.id
            )
        )
    )
    existing_by_user = {row.user_id: row for row in existing_rows}
    for user_id in current_user_ids - set(existing_by_user):
        db.add(
            ConversationParticipant(conversation_id=conversation.id, user_id=user_id)
        )
    for user_id, row in existing_by_user.items():
        if user_id not in current_user_ids:
            db.delete(row)
    db.flush()
    return conversation


def is_participant(db: Session, conversation_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    """True iff `user_id` is a participant of `conversation_id` — the access check
    every chat read/write uses."""
    return (
        db.scalar(
            select(ConversationParticipant)
            .where(ConversationParticipant.conversation_id == conversation_id)
            .where(ConversationParticipant.user_id == user_id)
        )
        is not None
    )


def participant_ids(db: Session, conversation_id: uuid.UUID) -> list[uuid.UUID]:
    """User ids of every participant of `conversation_id` — the recipients for a
    `chat_hub.broadcast`."""
    return list(
        db.scalars(
            select(ConversationParticipant.user_id).where(
                ConversationParticipant.conversation_id == conversation_id
            )
        )
    )


def count_unread(
    db: Session,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    last_read_at: datetime | None,
) -> int:
    """Count the messages in a conversation that `user_id` hasn't read: sent
    by someone else after `last_read_at` (all of them when the user has
    never read it). Tombstoned (deleted) messages are excluded — there is
    nothing left in them to read. One `COUNT(*)` query."""
    stmt = (
        select(func.count())
        .select_from(Message)
        .where(Message.conversation_id == conversation_id)
        .where(Message.sender_id != user_id)
        .where(Message.deleted_at.is_(None))
    )
    if last_read_at is not None:
        stmt = stmt.where(Message.created_at > last_read_at)
    return db.scalar(stmt) or 0


def get_conversation_context(
    db: Session, conversation_id: uuid.UUID, viewer_id: uuid.UUID
) -> tuple[list[User], Message | None, datetime | None, int]:
    """Participants, most recent message, the viewer's last-read time, and
    their unread count for one conversation — the shared assembly a "get me
    this one conversation" endpoint needs, whether it's chat.py's DM/
    reservation routes or teams.py's team-chat route. `list_my_conversations`
    (api/chat.py) has its own bulk-query variant of this for listing many
    conversations at once — not reused here, different access pattern."""
    participants = list(
        db.scalars(
            select(User)
            .join(ConversationParticipant, ConversationParticipant.user_id == User.id)
            .where(ConversationParticipant.conversation_id == conversation_id)
        )
    )
    last_message = db.scalar(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    my_row = db.scalar(
        select(ConversationParticipant)
        .where(ConversationParticipant.conversation_id == conversation_id)
        .where(ConversationParticipant.user_id == viewer_id)
    )
    last_read_at = my_row.last_read_at if my_row else None

    unread_count = count_unread(db, conversation_id, viewer_id, last_read_at)

    return participants, last_message, last_read_at, unread_count


def to_conversation_out(
    conversation: Conversation,
    participants: list[User],
    last_message: Message | None,
    unread_count: int,
) -> ConversationOut:
    """The one canonical way to build a ConversationOut — shared by every
    router that returns one (chat.py's DM/reservation/list endpoints,
    teams.py's team-chat endpoint) so the shape can't drift between them.

    last_message.reactions is always [] here rather than a real per-viewer
    count: the conversation list only ever renders last_message.body as a
    preview snippet, never its reactions, so computing them for every
    conversation in a list would be pure wasted work."""
    if last_message is not None:
        last_message.reactions = []
    return ConversationOut(
        id=conversation.id,
        kind=conversation.kind,
        participants=participants,
        last_message=MessageOut.model_validate(last_message) if last_message else None,
        unread_count=unread_count,
        created_at=conversation.created_at,
    )
