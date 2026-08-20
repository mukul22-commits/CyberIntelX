"""Alerts module

Revision ID: 008_alerts
Revises: 007_intel
Create Date: 2026-08-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "008_alerts"
down_revision: Union[str, None] = "007_intel"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    ioc_severity = postgresql.ENUM(
        "LOW", "MEDIUM", "HIGH", "CRITICAL",
        name="iocseverity",
        create_type=False,
    )
    alert_status = postgresql.ENUM(
        "NEW", "SEEN", "ACKNOWLEDGED", "RESOLVED",
        name="alertstatus",
        create_type=False,
    )
    alert_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "alert_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("severity", ioc_severity, nullable=False, server_default="MEDIUM"),
        sa.Column("trigger", sa.String(200), nullable=False),
        sa.Column("threshold", sa.Integer, nullable=False, server_default="1"),
        sa.Column("window_minutes", sa.Integer, nullable=False, server_default="10"),
        sa.Column("channels", postgresql.JSONB, nullable=True),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("rule_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("alert_rules.id"), nullable=False, index=True),
        sa.Column("severity", ioc_severity, nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("message", sa.String(1000), nullable=True),
        sa.Column("source_type", sa.String(50), nullable=True),
        sa.Column("source_id", sa.String(100), nullable=True),
        sa.Column("related_value", sa.String(512), nullable=True, index=True),
        sa.Column("status", alert_status, nullable=False, server_default="NEW"),
        sa.Column("channels", postgresql.JSONB, nullable=True),
        sa.Column("hit_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("fingerprint", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_alerts_status", "alerts", ["status"])
    op.create_index("ix_alerts_severity", "alerts", ["severity"])

    op.create_table(
        "alert_hits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("rule_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("alert_rules.id"), nullable=False, index=True),
        sa.Column("related_value", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_alert_hits_rule_created", "alert_hits", ["rule_id", "created_at"])


def downgrade() -> None:
    op.drop_table("alert_hits")
    op.drop_table("alerts")
    op.drop_table("alert_rules")
    sa.Enum(name="alertstatus").drop(op.get_bind(), checkfirst=True)