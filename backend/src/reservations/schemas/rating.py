"""Request/response schemas for match results and per-sport Elo skill ratings
(`ratings.py`)."""

import uuid
from datetime import datetime

from pydantic import BaseModel

from reservations.models import SportType
from reservations.schemas.auth import UserOut


class MatchResultCreate(BaseModel):
    """Body of a match-result report for a 1-on-1 reservation.

    `winner_user_id` is the booker or the single guest; None records a draw.
    """

    # None means a friendly/draw — no winner.
    winner_user_id: uuid.UUID | None = None


class MatchResultOut(BaseModel):
    """A reported match result: which reservation, who reported it, and the winner (None
    for a draw)."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    reservation_id: uuid.UUID
    reported_by: uuid.UUID
    winner_user_id: uuid.UUID | None
    created_at: datetime


class SkillRatingOut(BaseModel):
    """A player's Elo rating in one sport and how many rated matches it is based on."""

    model_config = {"from_attributes": True}

    sport_type: SportType
    rating: int
    matches_played: int


class RatingLeaderboardEntry(BaseModel):
    """One row of a sport's rating leaderboard, highest rating first.

    `rank` is the 1-based position in that order.
    """

    user: UserOut
    sport_type: SportType
    rating: int
    matches_played: int
    rank: int
