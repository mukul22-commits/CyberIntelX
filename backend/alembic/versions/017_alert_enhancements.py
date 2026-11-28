"""Add case_id, assigned_to, dismissed_at to alerts table, add DISMISSED status

Revision ID: 017_alert_enhancements
Revises: 016_threat_feed
Create Date: 2026-09-10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "017_alert_enhancements"
down_revision: Union[str, None] = "016_threat_feed"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add DISMISSED to AlertStatus enum
    op.execute("ALTER TYPE alertstatus ADD VALUE IF NOT EXISTS 'DISMISSED'")

    # Add case_id column (FK to cases)
    op.add_column(
        "alerts",
        sa.Column("case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cases.id"), nullable=True, index=True),
    )

    # Add assigned_to column (FK to users)
    op.add_column(
        "alerts",
        sa.Column("assigned_to", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True, index=True),
    )

    # Add dismissed_at timestamp
    op.add_column(
        "alerts",
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("alerts", "dismissed_at")
    op.drop_column("alerts", "assigned_to")
    op.drop_column("alerts", "case_id")
    # Note: Cannot easily remove enum value in PostgreSQL, so we leave DISMISSED