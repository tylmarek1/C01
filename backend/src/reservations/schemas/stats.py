"""Response schemas for player statistics, leaderboards and court utilization."""

import uuid

from pydantic import BaseModel, computed_field

from reservations.schemas.auth import UserOut


class PlayerStats(BaseModel):
    """The caller's own play statistics (`GET /stats/me`), counted over COMPLETED
    reservations, plus how many achievements they have unlocked out of all.
    """

    completed_reservations: int
    hours_played: float
    distinct_courts_played: int
    sports_played: int
    current_streak_weeks: int
    achievements_unlocked: int
    achievements_total: int


class LeaderboardEntry(BaseModel):
    """One row of the activity leaderboard, ranked by number of COMPLETED reservations;
    `rank` starts at 1."""

    user: UserOut
    completed_reservations: int
    hours_played: float
    rank: int


class TeammateOut(BaseModel):
    """A player the caller often plays with, and how many games they have shared."""

    user: UserOut
    games_together: int


class CourtUtilizationCell(BaseModel):
    """One weekday × venue-local hour cell of a court's utilization heatmap.

    `possible_count` is how many times that hour was open in the analysed
    window, `booked_count` how many reservation-hours fell in it.
    """

    day_of_week: int  # 0 = Monday, matching Python's date.weekday()
    hour: int
    booked_count: int
    possible_count: int

    @computed_field
    @property
    def occupancy(self) -> float:
        """Booked share of the possible slots, rounded to 3 places; 0 when the hour was
        never open."""
        return (
            round(self.booked_count / self.possible_count, 3)
            if self.possible_count
            else 0.0
        )


class CourtUtilization(BaseModel):
    """A court's utilization heatmap over the last `days_analyzed` days.

    Returned by `GET /admin/courts/{id}/utilization`.
    """

    court_id: uuid.UUID
    days_analyzed: int
    cells: list[CourtUtilizationCell]
