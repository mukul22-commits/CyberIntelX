"""Create campaigns table for Phase 14 threat campaign monitoring.

Revision ID: 018_campaigns
Revises: 017_alert_enhancements
Create Date: 2026-11-16
"""
from alembic import op
import sqlalchemy as sa

revision: str = "018_campaigns"
down_revision: str = "017_alert_enhancements"
branch_labels: None = None
depends_on: None = None


def upgrade() -> None:
    op.create_table(
        "campaigns",
        sa.Column(
            "id", sa.UUID(), nullable=False
        ),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "status", sa.String(20), nullable=False,
        ),
        sa.Column(
            "severity", sa.String(20), nullable=False,
        ),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("source", sa.String(200), nullable=True),
        sa.Column("threat_actor", sa.String(200), nullable=True),
        sa.Column("activity_timeline", sa.JSON(), nullable=True, server_default="[]"),
        sa.Column("related_ioc_ids", sa.JSON(), nullable=True, server_default="[]"),
        sa.Column("related_cve_ids", sa.JSON(), nullable=True, server_default="[]"),
        sa.Column("related_alert_ids", sa.JSON(), nullable=True, server_default="[]"),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now(),
                  onupdate=sa.func.now()),
        sa.Column("__tenant_id__", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.Index("ix_campaigns_status", "status"),
        sa.Index("ix_campaigns_severity", "severity"),
        sa.Index("ix_campaigns_created_by", "created_by"),
    )


def downgrade() -> None:
    op.drop_table("campaigns")