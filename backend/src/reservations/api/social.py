"""Player-facing social API under `/users` — player search/directory,
public profiles with stats, editing one's own profile, and following.

Privacy rule used throughout: a profile's bio, stats and follower lists
are visible only to the player themself, an admin, or anyone when the
profile is public (`User.profile_public`)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from reservations import achievements
from reservations.activity import emit_activity
from reservations.deps import get_current_user, get_db
from reservations.models import (
    MatchResult,
    NotificationType,
    PlayerFollow,
    Reservation,
    ReservationGuest,
    ReservationStatus,
    SkillRating,
    User,
    UserAchievement,
    UserRole,
)
from reservations.notifications import notify
from reservations.schemas.achievement import AchievementOut
from reservations.schemas.auth import UserOut
from reservations.schemas.rating import SkillRatingOut
from reservations.schemas.social import (
    FollowerOut,
    PlayerProfileOut,
    PlayerProfileStats,
    PlayerSearchResult,
    ProfileUpdate,
    RecentMatchOut,
)

RECENT_MATCHES_LIMIT = 5

router = APIRouter(prefix="/users", tags=["social"])


@router.get("/search", response_model=list[PlayerSearchResult])
def search_players(
    q: str = "",
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PlayerSearchResult]:
    """Search players by name, or browse the public-player directory.

    With fewer than 2 characters in `q`, returns public profiles (excluding
    the caller) alphabetically, paged by `limit`/`offset`. Otherwise matches
    public profiles whose name contains `q` (case-insensitive; `%` and `_`
    match literally), plus any user — public or private — whose email
    equals `q` exactly, so the invite-by-email flow keeps working, paged
    the same way. The caller is never included."""
    query = q.strip()

    if len(query) < 2:
        # No search text — browse public profiles instead of an always-empty
        # result, so /app/players is an actual directory (PlayersDirectoryPage)
        # and not only reachable by already knowing someone's name.
        matches = db.scalars(
            select(User)
            .where(User.id != current_user.id)
            .where(User.profile_public.is_(True))
            .order_by(User.name)
            .offset(offset)
            .limit(limit)
        ).all()
        return [
            PlayerSearchResult(id=u.id, name=u.name, avatar_url=u.avatar_url)
            for u in matches
        ]

    # Name search only surfaces public profiles — searching by name must not
    # let someone discover a private profile exists. An exact email match is
    # exempt: the team/guest "invite by email" flow already lets you resolve
    # a private-profile user you already know the address of, so this search
    # box has to keep supporting that same case, not regress it.
    matches = db.scalars(
        select(User)
        .where(User.id != current_user.id)
        .where(
            (
                User.profile_public.is_(True)
                & User.name.icontains(query, autoescape=True)
            )
            | (func.lower(User.email) == query.lower())
        )
        .order_by(User.name)
        .offset(offset)
        .limit(limit)
    ).all()
    return [
        PlayerSearchResult(id=u.id, name=u.name, avatar_url=u.avatar_url)
        for u in matches
    ]


def _follow_count(db: Session, column, user_id: uuid.UUID) -> int:
    """Count `PlayerFollow` rows where `column` equals `user_id` — pass
    `PlayerFollow.followee_id` for followers, `follower_id` for following."""
    return (
        db.scalar(
            select(func.count()).select_from(PlayerFollow).where(column == user_id)
        )
        or 0
    )


def _recent_matches(db: Session, user_id: uuid.UUID) -> list[RecentMatchOut]:
    """Last few COMPLETED reservations this player was part of, as booker or
    guest (a `ReservationGuest` row). Opponent/result are only filled in for
    a 1-on-1 reservation with a reported MatchResult — same scope as
    ratings.py."""
    reservations = db.scalars(
        select(Reservation)
        .outerjoin(ReservationGuest, ReservationGuest.reservation_id == Reservation.id)
        .where(Reservation.status == ReservationStatus.COMPLETED)
        .where(or_(Reservation.user_id == user_id, ReservationGuest.user_id == user_id))
        .order_by(Reservation.start_time.desc())
        .distinct()
        .limit(RECENT_MATCHES_LIMIT)
    ).all()

    matches = []
    for reservation in reservations:
        guest_ids = db.scalars(
            select(ReservationGuest.user_id).where(
                ReservationGuest.reservation_id == reservation.id
            )
        ).all()
        participant_ids = {reservation.user_id, *guest_ids}
        opponent = None
        result = None
        if len(participant_ids) == 2:
            opponent_user = db.get(User, next(iter(participant_ids - {user_id})))
            if opponent_user is not None:
                opponent = PlayerSearchResult(
                    id=opponent_user.id,
                    name=opponent_user.name,
                    avatar_url=opponent_user.avatar_url,
                )
            match_result = db.scalar(
                select(MatchResult).where(MatchResult.reservation_id == reservation.id)
            )
            if match_result is not None:
                result = (
                    "draw"
                    if match_result.winner_user_id is None
                    else "win"
                    if match_result.winner_user_id == user_id
                    else "loss"
                )
        matches.append(
            RecentMatchOut(
                reservation_id=reservation.id,
                court_name=reservation.court.name,
                sport_type=reservation.court.sport_type,
                played_at=reservation.start_time,
                opponent=opponent,
                result=result,
            )
        )
    return matches


def _profile_stats(db: Session, user_id: uuid.UUID) -> PlayerProfileStats:
    """Build the stats block of a player profile: activity counters from
    `achievements.player_stats`, earned achievements (in catalog order, with
    when each was earned), per-sport skill ratings and recent matches."""
    stats = achievements.player_stats(db, user_id)
    earned_at_by_key = dict(
        db.execute(
            select(UserAchievement.key, UserAchievement.earned_at).where(
                UserAchievement.user_id == user_id
            )
        ).all()
    )
    earned = [
        AchievementOut(
            key=a.key,
            title=a.title,
            description=a.description,
            icon=a.icon,
            earned_at=earned_at_by_key[a.key],
        )
        for a in achievements.ACHIEVEMENTS
        if a.key in earned_at_by_key
    ]
    ratings = [
        SkillRatingOut.model_validate(r)
        for r in db.scalars(select(SkillRating).where(SkillRating.user_id == user_id))
    ]
    return PlayerProfileStats(
        completed_reservations=stats.completed_count,
        distinct_courts_played=stats.distinct_courts_played,
        sports_played=stats.sports_played,
        current_streak_weeks=stats.current_streak_weeks,
        achievements=earned,
        ratings=ratings,
        recent_matches=_recent_matches(db, user_id),
    )


@router.get("/{user_id}/profile", response_model=PlayerProfileOut)
def get_player_profile(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PlayerProfileOut:
    """Return a player's profile as seen by the caller.

    Always includes the user summary, follower/following counts and whether
    the caller follows them. `bio` and `stats` are `null` unless the profile
    is visible (own profile, public profile, or caller is an admin). Raises
    404 if the user does not exist."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Player not found")

    is_self = user.id == current_user.id
    followers_count = _follow_count(db, PlayerFollow.followee_id, user.id)
    following_count = _follow_count(db, PlayerFollow.follower_id, user.id)
    is_following = (
        not is_self
        and db.scalar(
            select(PlayerFollow)
            .where(PlayerFollow.follower_id == current_user.id)
            .where(PlayerFollow.followee_id == user.id)
        )
        is not None
    )

    visible = is_self or user.profile_public or current_user.role == UserRole.ADMIN
    return PlayerProfileOut(
        user=UserOut.model_validate(user),
        bio=user.bio if visible else None,
        profile_public=user.profile_public,
        is_self=is_self,
        is_following=is_following,
        followers_count=followers_count,
        following_count=following_count,
        stats=_profile_stats(db, user.id) if visible else None,
    )


@router.put("/me/profile", response_model=PlayerProfileOut)
def update_my_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PlayerProfileOut:
    """Update the caller's own bio and/or profile visibility.

    Fields left out (or `null`) are unchanged; an empty bio string clears
    the bio. Commits and returns the refreshed own profile."""
    if payload.bio is not None:
        current_user.bio = payload.bio or None
    if payload.profile_public is not None:
        current_user.profile_public = payload.profile_public
    db.commit()
    return get_player_profile(current_user.id, db, current_user)


@router.post("/{user_id}/follow", status_code=status.HTTP_204_NO_CONTENT)
def follow_player(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Follow another player.

    Idempotent: following someone already followed is a silent 204. On a new
    follow, notifies the followee (NEW_FOLLOWER) and emits a FOLLOWED_PLAYER
    activity event for the caller. Raises 400 when following yourself, 404
    when the player does not exist."""
    if user_id == current_user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot follow yourself")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Player not found")

    existing = db.scalar(
        select(PlayerFollow)
        .where(PlayerFollow.follower_id == current_user.id)
        .where(PlayerFollow.followee_id == user_id)
    )
    if existing is None:
        db.add(PlayerFollow(follower_id=current_user.id, followee_id=user_id))
        notify(
            db,
            user_id,
            NotificationType.NEW_FOLLOWER,
            "New follower",
            f"{current_user.name} started following you.",
        )
        emit_activity(
            db,
            current_user.id,
            "FOLLOWED_PLAYER",
            followee_id=str(user_id),
            followee_name=target.name,
        )
        db.commit()


@router.delete("/{user_id}/follow", status_code=status.HTTP_204_NO_CONTENT)
def unfollow_player(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Stop following a player. Idempotent — 204 even if not following."""
    existing = db.scalar(
        select(PlayerFollow)
        .where(PlayerFollow.follower_id == current_user.id)
        .where(PlayerFollow.followee_id == user_id)
    )
    if existing is not None:
        db.delete(existing)
        db.commit()


def _require_visible_profile(
    db: Session, user_id: uuid.UUID, current_user: User
) -> User:
    """Same visibility rule get_player_profile applies to bio/stats — a
    private profile's follower/following *list* is at least as sensitive as
    those, so it needs the same gate rather than being open to anyone
    signed in."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Player not found")
    is_self = user.id == current_user.id
    if not (is_self or user.profile_public or current_user.role == UserRole.ADMIN):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This profile is private")
    return user


@router.get("/{user_id}/followers", response_model=list[FollowerOut])
def list_followers(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[FollowerOut]:
    """List who follows the given player, most recent follow first.

    Subject to the profile-visibility rule: 404 if the player does not
    exist, 403 if their profile is private and the caller is neither them
    nor an admin."""
    _require_visible_profile(db, user_id, current_user)
    rows = db.execute(
        select(User, PlayerFollow.created_at)
        .join(PlayerFollow, PlayerFollow.follower_id == User.id)
        .where(PlayerFollow.followee_id == user_id)
        .order_by(PlayerFollow.created_at.desc())
    ).all()
    return [
        FollowerOut(user=UserOut.model_validate(user), followed_at=followed_at)
        for user, followed_at in rows
    ]


@router.get("/{user_id}/following", response_model=list[FollowerOut])
def list_following(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[FollowerOut]:
    """List whom the given player follows, most recent follow first.

    Same visibility rule and errors as `list_followers` (404 / 403)."""
    _require_visible_profile(db, user_id, current_user)
    rows = db.execute(
        select(User, PlayerFollow.created_at)
        .join(PlayerFollow, PlayerFollow.followee_id == User.id)
        .where(PlayerFollow.follower_id == user_id)
        .order_by(PlayerFollow.created_at.desc())
    ).all()
    return [
        FollowerOut(user=UserOut.model_validate(user), followed_at=followed_at)
        for user, followed_at in rows
    ]
