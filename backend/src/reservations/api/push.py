"""HTTP API for browser Web Push subscriptions: `/push/...`.

The frontend's service worker subscribes with the server's VAPID public
key and registers the subscription here; pushes themselves are queued by
`notifications.notify` and sent by `push_delivery.py` (ADR-005).
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from reservations.config import settings
from reservations.deps import get_current_user, get_db
from reservations.models import PushSubscription, User
from reservations.schemas.push import PushSubscriptionCreate, VapidPublicKeyOut

router = APIRouter(prefix="/push", tags=["push"])


@router.get("/public-key", response_model=VapidPublicKeyOut)
def get_public_key() -> VapidPublicKeyOut:
    """The server's VAPID public key, which the browser needs to create a push subscription; public."""
    return VapidPublicKeyOut(public_key=settings.vapid_public_key)


@router.post("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
def subscribe(
    payload: PushSubscriptionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Register the caller's browser push subscription (204).

    Upserts on the subscription endpoint: a browser that re-subscribes reuses
    its endpoint, so the existing row is updated (and re-assigned to the
    caller, e.g. after a different user signed in on that browser) instead of
    duplicated.
    """
    # A browser re-subscribing (e.g. after clearing site data) reuses the
    # same endpoint — upsert on it rather than growing duplicate rows.
    existing = db.scalar(
        select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint)
    )
    if existing is not None:
        existing.user_id = current_user.id
        existing.p256dh = payload.p256dh
        existing.auth = payload.auth
    else:
        db.add(
            PushSubscription(
                user_id=current_user.id,
                endpoint=payload.endpoint,
                p256dh=payload.p256dh,
                auth=payload.auth,
            )
        )
    db.commit()


@router.delete("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(
    endpoint: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Remove the caller's push subscription for the given `endpoint` (204).
    Idempotent: succeeds even if the subscription no longer exists or belongs
    to another user, in which case nothing is deleted.
    """
    # Idempotent by design: the frontend calls this on "turn notifications
    # off" without first checking whether a push delivery already deleted
    # the same row as stale (see push_delivery.py).
    subscription = db.scalar(
        select(PushSubscription)
        .where(PushSubscription.endpoint == endpoint)
        .where(PushSubscription.user_id == current_user.id)
    )
    if subscription is not None:
        db.delete(subscription)
        db.commit()
