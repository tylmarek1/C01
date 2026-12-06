"""Response and request schemas for in-app notifications and their preferences."""

import uuid
from datetime import datetime

from pydantic import BaseModel

from reservations.models import NotificationType


class NotificationOut(BaseModel):
    """One in-app notification; `read_at` is None until the user marks it read."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    type: NotificationType
    title: str
    message: str
    read_at: datetime | None
    created_at: datetime


class NotificationPreferencesOut(BaseModel):
    """The notification types the user has muted; `notify` creates no notification (and
    no push) of those types."""

    muted_types: list[NotificationType]


class NotificationPreferencesUpdate(BaseModel):
    """Body of `PUT /notifications/preferences` — the complete new list of muted types,
    replacing the old one."""

    muted_types: list[NotificationType]
