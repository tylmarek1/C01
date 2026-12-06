"""Request/response schemas for chat conversations, messages and reactions (ADR-004)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from reservations.models import ConversationKind
from reservations.schemas.auth import UserOut


class MessageCreate(BaseModel):
    """Body of a new chat message: 1–1000 characters of text."""

    body: str = Field(min_length=1, max_length=1000)


class ReactionToggle(BaseModel):
    """Body of the reaction toggle: the emoji to add or remove on a message.

    Only the emoji in `ALLOWED_REACTION_EMOJI` are accepted; that check is in
    the route handler.
    """

    # Checked against ALLOWED_REACTION_EMOJI in the route handler.
    emoji: str = Field(min_length=1, max_length=8)


class MessageReactionSummary(BaseModel):
    """One emoji's reactions on a message: how many, and whether the caller is among
    them."""

    emoji: str
    count: int
    reacted_by_me: bool


class MessageOut(BaseModel):
    """One chat message as delivered over REST and the WebSocket.

    `deleted_at` marks a soft-deleted message (its content is cleared);
    `image_url` is set for an image attachment; `reactions` is aggregated per emoji.
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    conversation_id: uuid.UUID
    sender: UserOut
    body: str
    image_url: str | None
    deleted_at: datetime | None
    created_at: datetime
    # Always attached explicitly by the bulk-query-then-transient-attribute
    # pattern (api/chat.py's _attach_reactions) before serialization — the
    # default here is only a safety net, not a real "no reactions" default.
    reactions: list[MessageReactionSummary] = []


class ConversationOut(BaseModel):
    """A conversation in the caller's inbox — DM, reservation chat or team chat.

    Carries its participants, the newest message (None for an empty
    conversation) and how many messages the caller hasn't read yet.
    """

    id: uuid.UUID
    kind: ConversationKind
    participants: list[UserOut]
    last_message: MessageOut | None
    unread_count: int
    created_at: datetime
