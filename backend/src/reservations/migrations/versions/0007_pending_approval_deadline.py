"""A request awaiting approval must have its deadline (risk R-07, BR-12).

Check constraints are not seen by autogenerate, so this one is written by
hand (backend/CLAUDE.md). A PENDING_APPROVAL row without
approval_expires_at would never be expired by the worker and would block its
court; no code path writes one today, so the backfill below is only a safety
net for a hand-edited database: such a request gets the deadline it would
get if it were submitted now (min(now + 24 h, start)).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-05 14:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CONSTRAINT = "reservation_pending_approval_has_deadline"


def upgrade() -> None:
    op.execute(
        "UPDATE reservations "
        "SET approval_expires_at = LEAST(now() + interval '24 hours', start_time) "
        "WHERE status = 'PENDING_APPROVAL' AND approval_expires_at IS NULL"
    )
    op.create_check_constraint(
        CONSTRAINT,
        "reservations",
        "status <> 'PENDING_APPROVAL' OR approval_expires_at IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, "reservations", type_="check")
