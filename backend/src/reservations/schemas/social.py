"""Response and request schemas for player search, profiles and follows."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from reservations.models import SportType
from reservations.schemas.achievement import AchievementOut
from reservations.schemas.auth import UserOut
from reservations.schemas.rating import SkillRatingOut


class PlayerSearchResult(BaseModel):
    """A player as found by `GET /users/search` — just enough to show and pick them."""

    id: uuid.UUID
    name: str
    avatar_url: str | None = None


class RecentMatchOut(BaseModel):
    """One recently completed reservation on a player's profile, with the opponent and
    result when it was a 1-on-1 game."""

    reservation_id: uuid.UUID
    court_name: str
    sport_type: SportType
    played_at: datetime
    # Both only set for a 1-on-1 reservation (booker + exactly one guest) —
    # same scope restriction as MatchResult/ratings.py, since a group
    # booking has no well-defined opponent.
    opponent: PlayerSearchResult | None = None
    result: Literal["win", "loss", "draw"] | None = None


class PlayerProfileStats(BaseModel):
    """The statistics part of a player profile: play counts, weekly streak,
    achievements, ratings and recent matches."""

    completed_reservations: int
    distinct_courts_played: int
    sports_played: int
    current_streak_weeks: int
    achievements: list[AchievementOut]
    ratings: list[SkillRatingOut]
    recent_matches: list[RecentMatchOut]


class PlayerProfileOut(BaseModel):
    """A player's profile as the caller may see it (`GET /users/{id}/profile`).

    `stats` and the bio are withheld (None) when the profile is private and the
    caller is neither its owner nor an admin; name, avatar and follow counts
    are always shown.
    """

    user: UserOut
    bio: str | None
    profile_public: bool
    is_self: bool
    is_following: bool
    followers_count: int
    following_count: int
    # None when the profile is private and the viewer isn't its owner —
    # the profile itself (name/avatar/follow button) still resolves, only
    # the stats/bio are withheld.
    stats: PlayerProfileStats | None


class FollowerOut(BaseModel):
    """A user in a followers/following list and when the follow started."""

    user: UserOut
    followed_at: datetime


class ProfileUpdate(BaseModel):
    """Body of `PUT /users/me/profile` — the caller's bio and whether their profile is
    public."""

    bio: str | None = Field(default=None, max_length=300)
    profile_public: bool | None = None
