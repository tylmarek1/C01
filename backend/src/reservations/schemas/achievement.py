"""Response schema for achievements (badges defined in `achievements.py`)."""

from datetime import datetime

from pydantic import BaseModel, computed_field


class AchievementOut(BaseModel):
    """One achievement as shown to a player, locked or unlocked.

    `key` identifies the definition in `achievements.py`; `earned_at` is when
    the caller unlocked it, or None when they haven't (and on the public
    catalogue, which isn't per-player).
    """

    key: str
    title: str
    description: str
    icon: str
    earned_at: datetime | None = None

    @computed_field
    @property
    def unlocked(self) -> bool:
        """True once the achievement has been earned (`earned_at` is set); serialized as
        a field."""
        return self.earned_at is not None
