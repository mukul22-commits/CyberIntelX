"""Intel engine module

Revision ID: 007_intel
Revises: 006_iocs
Create Date: 2026-08-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "007_intel"
down_revision: Union[str, None] = "006_iocs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    ioc_severity = postgresql.ENUM(
        "LOW", "MEDIUM", "HIGH", "CRITICAL",
        name="iocseverity",
        create_type=False,
    )
    collector_status = postgresql.ENUM(
        "SUCCESS", "FAILED",
        name="collectorstatus",
        create_type=False,
    )
    collector_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "intel_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source", sa.String(100), nullable=False, index=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("link", sa.String(500), nullable=True),
        sa.Column("severity", ioc_severity, nullable=False, server_default="MEDIUM"),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("threat_score", sa.Integer, nullable=True),
        sa.Column("sentiment", sa.String(20), nullable=True),
        sa.Column("raw_data", postgresql.JSONB, nullable=True),
        sa.Column("related_iocs", postgresql.JSONB, nullable=True),
        sa.Column("fingerprint", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_intel_events_severity", "intel_events", ["severity"])

    op.create_table(
        "collector_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("collector_name", sa.String(100), nullable=False, index=True),
        sa.Column("status", collector_status, nullable=False),
        sa.Column("items_added", sa.Integer, nullable=False, server_default="0"),
        sa.Column("items_skipped", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error", sa.String(500), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("collector_runs")
    op.drop_table("intel_events")
    sa.Enum(name="collectorstatus").drop(op.get_bind(), checkfirst=True)