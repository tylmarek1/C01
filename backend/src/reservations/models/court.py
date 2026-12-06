"""`Court`, `SportType` and `Amenity` — the bookable resource of the system."""

import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from reservations.db import Base
from reservations.models.venue import Venue


class SportType(enum.StrEnum):
    """The sports the system books courts for; also reused by `Challenge`,
    `Team` and `SkillRating` (one shared Postgres enum `sport_type`)."""

    TENNIS = "TENNIS"
    VOLLEYBALL = "VOLLEYBALL"
    BADMINTON = "BADMINTON"


class Amenity(enum.StrEnum):
    """Allowed values for `Court.amenities` (stored as plain strings in an array)."""

    LIGHTING = "LIGHTING"
    PARKING = "PARKING"
    SHOWERS = "SHOWERS"
    LOCKERS = "LOCKERS"
    EQUIPMENT_RENTAL = "EQUIPMENT_RENTAL"
    SEATING = "SEATING"
    WHEELCHAIR_ACCESSIBLE = "WHEELCHAIR_ACCESSIBLE"
    CAFE = "CAFE"


class Court(Base):
    """A bookable court — the Resource of the specification. Belongs to one
    `Venue` (ADR-008), whose opening hours bound its slots (BR-04). `name`
    is unique system-wide. An inactive court (`active=False`) cannot be
    booked or confirmed (REQ-01, REQ-04); `requires_approval` switches the
    Confirm outcome to PENDING_APPROVAL (BR-11). `price_per_hour` is the
    base rate that `CourtPriceRule` rows override per time window (ADR-009)."""

    __tablename__ = "courts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    venue_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("venues.id"), index=True)
    sport_type: Mapped[SportType] = mapped_column(Enum(SportType, name="sport_type"))
    indoor: Mapped[bool] = mapped_column(default=False)
    active: Mapped[bool] = mapped_column(default=True)
    # When set, a player's Confirm only submits the reservation for a venue
    # manager's approval (PENDING_APPROVAL); CONFIRMED is reachable only via
    # Approve (BR-11 in docs/specification.md).
    requires_approval: Mapped[bool] = mapped_column(default=False)
    description: Mapped[str | None] = mapped_column(String(500), default=None)
    # Optional override photo; when unset the frontend renders a branded
    # illustration for the court's sport_type instead.
    image_url: Mapped[str | None] = mapped_column(String(500), default=None)
    amenities: Mapped[list[str]] = mapped_column(ARRAY(String(50)), default=list)
    # Base hourly rate; CourtPriceRule rows override it per weekday/time
    # window (ADR-009). Null means "price not published".
    price_per_hour: Mapped[float | None] = mapped_column(Numeric(8, 2), default=None)

    venue: Mapped[Venue] = relationship()
