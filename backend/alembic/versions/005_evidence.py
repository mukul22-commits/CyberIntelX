"""Evidence module

Revision ID: 005_evidence
Revises: 004_cases
Create Date: 2026-08-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "005_evidence"
down_revision: Union[str, None] = "004_cases"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    evidence_status = postgresql.ENUM(
        "UPLOADED", "PROCESSING", "ANALYZED", "FAILED",
        name="evidencestatus",
        create_type=False,
    )
    evidence_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cases.id"), nullable=False, index=True),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("original_filename", sa.String(300), nullable=False),
        sa.Column("stored_filename", sa.String(100), unique=True, nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.BigInteger, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False, index=True),
        sa.Column("status", evidence_status, server_default="UPLOADED", nullable=False),
        sa.Column("analysis", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_index("ix_evidence_sha256", "evidence", ["sha256"])
    op.create_index("ix_evidence_status", "evidence", ["status"])


def downgrade() -> None:
    op.drop_table("evidence")
    sa.Enum(name="evidencestatus").drop(op.get_bind(), checkfirst=True)