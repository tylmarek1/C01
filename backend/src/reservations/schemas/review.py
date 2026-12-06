"""Request/response schemas for court reviews, manager replies, photos and comments."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from reservations.schemas.auth import UserOut


class ReviewCreate(BaseModel):
    """Body of `POST /reviews` — a 1–5 star rating of a court, tied to one of the
    caller's own COMPLETED reservations, with an optional comment.
    """

    reservation_id: uuid.UUID
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


class ReviewReplyCreate(BaseModel):
    """Body of a venue manager's public reply to a review."""

    reply: str = Field(min_length=1, max_length=1000)


class ReviewImageOut(BaseModel):
    """One photo attached to a review."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    url: str


class ReviewCommentCreate(BaseModel):
    """Body of a comment on a review: 1–500 characters."""

    body: str = Field(min_length=1, max_length=500)


class ReviewCommentOut(BaseModel):
    """One comment on a review: author, text and when it was posted."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    user: UserOut
    body: str
    created_at: datetime


class ReviewOut(BaseModel):
    """A review of a court, with the author and any manager reply.

    `helpful_count`, `voted_helpful_by_me`, `images` and `comment_count` are
    filled in by the list endpoints; elsewhere they keep their defaults.
    """

    model_config = {"from_attributes": True}

    id: uuid.UUID
    court_id: uuid.UUID
    reservation_id: uuid.UUID
    rating: int
    comment: str | None
    created_at: datetime
    user: UserOut
    manager_reply: str | None = None
    manager_reply_at: datetime | None = None
    # Populated only by the list endpoints (one aggregate query per page) —
    # left at defaults wherever a review is nested inside another response.
    helpful_count: int = 0
    voted_helpful_by_me: bool = False
    images: list[ReviewImageOut] = []
    comment_count: int = 0
