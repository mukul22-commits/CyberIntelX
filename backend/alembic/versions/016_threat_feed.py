"""Add threat_feed table for threat monitoring dashboard.

Revision ID: 016
Revises: 015_rbac
Create Date: 2026-08-22
"""
from alembic import op
import sqlalchemy as sa

revision = "016_threat_feed"
down_revision = "015_rbac"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "threat_feed",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source", sa.String(100), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("link", sa.String(500), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_threat_feed_source", "threat_feed", ["source"])
    op.create_index("ix_threat_feed_created_at", "threat_feed", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_threat_feed_created_at", table_name="threat_feed")
    op.drop_index("ix_threat_feed_source", table_name="threat_feed")
    op.drop_table("threat_feed")
