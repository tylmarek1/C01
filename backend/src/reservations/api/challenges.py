"""Seasonal challenges API — managers publish time-boxed goals, players
read their progress. The metric computation and award logic live in
`reservations.challenges`; this router only lists, creates and reports."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from reservations import challenges as challenges_service
from reservations.deps import get_current_manager, get_current_user, get_db
from reservations.models import Challenge, ChallengeCompletion, User
from reservations.schemas.challenge import (
    ChallengeCreate,
    ChallengeOut,
    ChallengeProgressOut,
)

router = APIRouter(prefix="/challenges", tags=["challenges"])


@router.get("", response_model=list[ChallengeOut])
def list_challenges(
    db: Session = Depends(get_db), _current_user: User = Depends(get_current_user)
) -> list[ChallengeOut]:
    """List every challenge (newest start first) with how many players
    completed it.

    Any signed-in user. Not filtered by date window — past and upcoming
    challenges are included; `completed_count` is the number of
    `ChallengeCompletion` rows for that challenge."""
    all_challenges = list(
        db.scalars(select(Challenge).order_by(Challenge.starts_at.desc()))
    )
    counts = dict(
        db.execute(
            select(ChallengeCompletion.challenge_id, func.count()).group_by(
                ChallengeCompletion.challenge_id
            )
        ).all()
    )
    return [
        ChallengeOut.model_validate(challenge).model_copy(
            update={"completed_count": counts.get(challenge.id, 0)}
        )
        for challenge in all_challenges
    ]


@router.post("", response_model=ChallengeOut, status_code=201)
def create_challenge(
    payload: ChallengeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_manager),
) -> Challenge:
    """Create a new challenge (venue manager or admin only).

    The caller is recorded as `created_by`. Field validation is the
    `ChallengeCreate` schema's; a non-manager gets 403 from
    `get_current_manager`. Commits and returns the new challenge."""
    challenge = Challenge(
        title=payload.title,
        description=payload.description,
        sport_type=payload.sport_type,
        metric=payload.metric,
        target=payload.target,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        created_by=current_user.id,
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return challenge


@router.get("/mine", response_model=list[ChallengeProgressOut])
def my_challenge_progress(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[ChallengeProgressOut]:
    """Return the caller's progress on every challenge, awarding any newly met.

    Side effect on a read: for each challenge the current progress is
    computed fresh and `challenges.evaluate_and_award` inserts a
    `ChallengeCompletion` (plus a CHALLENGE_COMPLETED notification and
    activity event) the first time progress reaches the target. These are
    committed before the response is built, so `completed`/`completed_at`
    reflect awards made by this very call."""
    all_challenges = list(
        db.scalars(select(Challenge).order_by(Challenge.starts_at.desc()))
    )
    progress_by_challenge = {
        c.id: challenges_service.progress(db, current_user.id, c)
        for c in all_challenges
    }
    for challenge in all_challenges:
        challenges_service.evaluate_and_award(
            db, current_user.id, challenge, progress_by_challenge[challenge.id]
        )
    db.commit()

    completed_at_by_challenge: dict[uuid.UUID, ChallengeCompletion] = {
        row.challenge_id: row
        for row in db.scalars(
            select(ChallengeCompletion).where(
                ChallengeCompletion.user_id == current_user.id
            )
        )
    }

    results: list[ChallengeProgressOut] = []
    for challenge in all_challenges:
        completion = completed_at_by_challenge.get(challenge.id)
        results.append(
            ChallengeProgressOut(
                id=challenge.id,
                title=challenge.title,
                description=challenge.description,
                sport_type=challenge.sport_type,
                metric=challenge.metric,
                target=challenge.target,
                starts_at=challenge.starts_at,
                ends_at=challenge.ends_at,
                created_by=challenge.created_by,
                progress=progress_by_challenge[challenge.id],
                completed=completion is not None,
                completed_at=completion.completed_at if completion else None,
            )
        )
    return results
