"""Favorite courts — a per-user bookmark list over `Court`, mounted under
`/favorites`. Adding and removing are idempotent so the frontend's heart
toggle can fire without first checking the current state."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from reservations.deps import get_current_user, get_db
from reservations.models import Court, Favorite, User
from reservations.schemas.court import CourtOut

router = APIRouter(prefix="/favorites", tags=["favorites"])


@router.get("/mine", response_model=list[CourtOut])
def list_my_favorites(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Court]:
    """List the caller's favorite courts, most recently favorited first.

    Any signed-in user; returns plain `CourtOut` rows (no favorite metadata)."""
    stmt = (
        select(Court)
        .join(Favorite, Favorite.court_id == Court.id)
        .where(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
    )
    return list(db.scalars(stmt))


@router.post("/{court_id}", status_code=status.HTTP_204_NO_CONTENT)
def add_favorite(
    court_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Mark a court as one of the caller's favorites.

    Idempotent: favoriting an already-favorited court is a silent no-op
    (204 either way). Raises 404 if the court does not exist or is inactive
    (same as every other court lookup)."""
    court = db.get(Court, court_id)
    if court is None or not court.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Court not found")

    existing = db.scalar(
        select(Favorite)
        .where(Favorite.user_id == current_user.id)
        .where(Favorite.court_id == court_id)
    )
    if existing is None:
        db.add(Favorite(user_id=current_user.id, court_id=court_id))
        db.commit()


@router.delete("/{court_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favorite(
    court_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Remove a court from the caller's favorites.

    Idempotent: removing a court that isn't a favorite (or doesn't exist)
    still returns 204."""
    existing = db.scalar(
        select(Favorite)
        .where(Favorite.user_id == current_user.id)
        .where(Favorite.court_id == court_id)
    )
    if existing is not None:
        db.delete(existing)
        db.commit()
