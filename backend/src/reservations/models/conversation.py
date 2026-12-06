"""`Conversation` and `ConversationKind` — a chat thread (ADR-004)."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from reservations.db import Base


class ConversationKind(enum.StrEnum):
    """Which of the three chat thread types a `Conversation` is: a direct
    message between two users, a reservation's thread, or a team's thread."""

    DM = "DM"
    RESERVATION = "RESERVATION"
    TEAM = "TEAM"


class Conversation(Base):
    """A chat thread (ADR-004). Exactly one of the kind-specific keys is set:
    `dm_key` for DM, `reservation_id` for RESERVATION, `team_id` for TEAM —
    each is unique, so there is at most one thread per user pair, per
    reservation and per team. Who may read/post is decided by
    `ConversationParticipant` rows, not by this table."""

    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind: Mapped[ConversationKind] = mapped_column(
        Enum(ConversationKind, name="conversation_kind")
    )
    # Only set for kind=DM: a stable "smaller-uuid:larger-uuid" key so an
    # existing DM between two users can be looked up idempotently with one
    # indexed query instead of a participants join. Null for RESERVATION/
    # TEAM kinds, which look themselves up by reservation_id/team_id instead.
    dm_key: Mapped[str | None] = mapped_column(String(73), unique=True, default=None)
    reservation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reservations.id"), unique=True, default=None
    )
    team_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("teams.id"), unique=True, default=None
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
