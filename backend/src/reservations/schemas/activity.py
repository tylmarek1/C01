"""Response schema for the activity feed (`GET /activity/feed`)."""

import uuid
from datetime import datetime

from pydantic import BaseModel

from reservations.schemas.auth import UserOut


class ActivityEventOut(BaseModel):
    """One activity-feed item: who did what, and when.

    `type` is a free-form event name chosen by the emitting module (see
    `activity.py` and `models/activity_event.py`); `payload` holds that
    event's details as given to `emit_activity`.
    """

    id: uuid.UUID
    user: UserOut
    type: str
    payload: dict
    created_at: datetime
