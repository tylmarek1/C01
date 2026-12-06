"""HTTP API for in-app notifications: `/notifications/...`.

Notifications are created by `notifications.notify` inside the business
transactions (ADR-005); this router lets a user read them, mark them read,
and mute notification types. Every endpoint acts only on the caller's own
notifications.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from reservations.deps import get_current_user, get_db
from reservations.models import Notification, User
from reservations.schemas.notification import (
    NotificationOut,
    NotificationPreferencesOut,
    NotificationPreferencesUpdate,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/preferences", response_model=NotificationPreferencesOut)
def get_notification_preferences(
    current_user: User = Depends(get_current_user),
) -> NotificationPreferencesOut:
    """The notification types the caller has muted (muted types are neither stored nor pushed)."""
    return NotificationPreferencesOut(muted_types=current_user.muted_notification_types)


@router.put("/preferences", response_model=NotificationPreferencesOut)
def update_notification_preferences(
    payload: NotificationPreferencesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NotificationPreferencesOut:
    """Replace the caller's set of muted notification types (duplicates removed, stored sorted); returns the stored set."""
    # Dedupe (a repeated type in the payload is harmless but pointless to store).
    current_user.muted_notification_types = sorted(
        {t.value for t in payload.muted_types}
    )
    db.commit()
    return NotificationPreferencesOut(muted_types=current_user.muted_notification_types)


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Notification]:
    """The caller's 100 most recent notifications, newest first, read and unread."""
    stmt = (
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
    )
    return list(db.scalars(stmt))


@router.get("/unread-count")
def unread_count(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> dict[str, int]:
    """How many of the caller's notifications are unread, as `{"count": n}` — polled by the frontend's notification badge."""
    stmt = (
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == current_user.id)
        .where(Notification.read_at.is_(None))
    )
    return {"count": db.scalar(stmt) or 0}


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Notification:
    """Mark one of the caller's notifications as read and return it. Idempotent:
    an already-read notification keeps its original `read_at`. 404 if it
    doesn't exist or belongs to someone else.
    """
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found")
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notification)
    return notification


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> dict[str, int]:
    """Mark every unread notification of the caller as read; returns `{"updated": n}` with how many changed."""
    stmt = (
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .where(Notification.read_at.is_(None))
    )
    now = datetime.now(timezone.utc)
    updated = 0
    for notification in db.scalars(stmt):
        notification.read_at = now
        updated += 1
    db.commit()
    return {"updated": updated}
