"""ORM model package: re-exports every SQLAlchemy model, enum and status set.

Importing this package registers every table on `db.Base.metadata`, which is
what Alembic's `env.py` and the migration tests compare the migrations against
(ADR-006). Import models from here (`from reservations.models import ...`)."""

from reservations.models.achievement import UserAchievement
from reservations.models.activity_event import ActivityEvent
from reservations.models.audit_log import AuditAction, AuditLog
from reservations.models.challenge import Challenge, ChallengeMetric
from reservations.models.challenge_completion import ChallengeCompletion
from reservations.models.conversation import Conversation, ConversationKind
from reservations.models.conversation_participant import ConversationParticipant
from reservations.models.court import Amenity, Court, SportType
from reservations.models.court_image import CourtImage
from reservations.models.facility_block import FacilityBlock
from reservations.models.favorite import Favorite
from reservations.models.join_request import JoinRequest, JoinRequestStatus
from reservations.models.match_result import MatchResult
from reservations.models.message import Message
from reservations.models.message_reaction import ALLOWED_REACTION_EMOJI, MessageReaction
from reservations.models.notification import Notification, NotificationType
from reservations.models.opening_hours import VenueOpeningHours
from reservations.models.payment import (
    LIVE_PAYMENT_STATUSES,
    Payment,
    PaymentMethod,
    PaymentStatus,
)
from reservations.models.player_follow import PlayerFollow
from reservations.models.price_rule import CourtPriceRule
from reservations.models.push_delivery import PushDelivery, PushDeliveryStatus
from reservations.models.push_subscription import PushSubscription
from reservations.models.reservation import (
    ACTIVE_RESERVATION_STATUSES,
    Reservation,
    ReservationStatus,
)
from reservations.models.reservation_event import ReservationEvent, ReservationEventType
from reservations.models.reservation_guest import ReservationGuest
from reservations.models.reservation_series import ReservationSeries
from reservations.models.review import Review
from reservations.models.review_comment import ReviewComment
from reservations.models.review_image import ReviewImage
from reservations.models.review_vote import ReviewVote
from reservations.models.skill_rating import SkillRating
from reservations.models.team import Team, TeamRole
from reservations.models.team_join_request import TeamJoinRequest, TeamJoinRequestStatus
from reservations.models.team_member import TeamMember
from reservations.models.user import User, UserRole
from reservations.models.venue import Venue, VenueManager
from reservations.models.waitlist import WaitlistEntry, WaitlistStatus

__all__ = [
    "Venue",
    "VenueManager",
    "VenueOpeningHours",
    "CourtPriceRule",
    "Payment",
    "PaymentMethod",
    "PaymentStatus",
    "LIVE_PAYMENT_STATUSES",
    "Court",
    "SportType",
    "Amenity",
    "CourtImage",
    "User",
    "UserRole",
    "Reservation",
    "ReservationStatus",
    "ACTIVE_RESERVATION_STATUSES",
    "ReservationEvent",
    "ReservationEventType",
    "Notification",
    "NotificationType",
    "PushSubscription",
    "PushDelivery",
    "PushDeliveryStatus",
    "WaitlistEntry",
    "WaitlistStatus",
    "ReservationSeries",
    "FacilityBlock",
    "Review",
    "ReviewComment",
    "ReviewImage",
    "ReviewVote",
    "Favorite",
    "ReservationGuest",
    "UserAchievement",
    "JoinRequest",
    "JoinRequestStatus",
    "PlayerFollow",
    "Conversation",
    "ConversationKind",
    "ConversationParticipant",
    "Message",
    "MessageReaction",
    "ALLOWED_REACTION_EMOJI",
    "Team",
    "TeamRole",
    "TeamMember",
    "TeamJoinRequest",
    "TeamJoinRequestStatus",
    "SkillRating",
    "MatchResult",
    "Challenge",
    "ChallengeMetric",
    "ChallengeCompletion",
    "ActivityEvent",
    "AuditAction",
    "AuditLog",
]
