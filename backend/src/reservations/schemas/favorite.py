"""Response schema for a favourite court."""

from pydantic import BaseModel

from reservations.schemas.court import CourtOut


class FavoriteOut(BaseModel):
    """A court the caller has marked as a favourite.

    Currently unused: `GET /favorites/mine` returns plain `CourtOut` items.
    """

    court: CourtOut
