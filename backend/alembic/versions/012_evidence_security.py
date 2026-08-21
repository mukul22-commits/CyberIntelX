"""Evidence security: access records, custody chain, examinations, custody fields

Revision ID: 012_evidence_security
Revises: 011_auth_security
Create Date: 2026-08-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "012_evidence_security"
down_revision: Union[str, None] = "011_auth_security"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EVIDENCE_STATUS_ENUM = "evidencestatus"


def upgrade() -> None:
    # Create enum types before referencing them in columns.
    postgresql.ENUM("IN_CUSTODY", "CHECKED_OUT", "RELEASED", "SEALED", name="custodystatus", create_type=False).create(op.get_bind(), checkfirst=True)
    postgresql.ENUM("DEVICE_IMAGE", "DOCUMENT", "LOG", "MEDIA", "OTHER", name="evidencecategory", create_type=False).create(op.get_bind(), checkfirst=True)
    postgresql.ENUM("view", "download", "analyze", "export", "denied", name="evidenceaccessaction", create_type=False).create(op.get_bind(), checkfirst=True)

    op.add_column(
        "evidence",
        sa.Column("evidence_number", sa.String(30), nullable=True),
    )
    op.add_column(
        "evidence",
        sa.Column(
            "custody_status",
            sa.Enum("IN_CUSTODY", "CHECKED_OUT", "RELEASED", "SEALED", name="custodystatus", create_type=False),
            server_default="IN_CUSTODY",
            nullable=False,
        ),
    )
    op.add_column(
        "evidence",
        sa.Column(
            "category",
            sa.Enum("DEVICE_IMAGE", "DOCUMENT", "LOG", "MEDIA", "OTHER", name="evidencecategory", create_type=False),
            server_default="OTHER",
            nullable=False,
        ),
    )
    op.add_column("evidence", sa.Column("source_device", sa.String(200), nullable=True))
    op.add_column("evidence", sa.Column("collector_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("evidence", sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("evidence", sa.Column("sealed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("evidence", sa.Column("av_status", sa.String(20), nullable=True))
    op.add_column("evidence", sa.Column("av_scanned_at", sa.DateTime(timezone=True), nullable=True))

    # Backfill evidence_number for pre-existing rows.
    op.execute(
        """
        UPDATE evidence SET evidence_number = sub.evidence_number
        FROM (
            SELECT id,
                   'EV-' || EXTRACT(YEAR FROM created_at)::text || '-' ||
                   LPAD(row_number() OVER (ORDER BY created_at, id)::text, 6, '0')
                   AS evidence_number
            FROM evidence
        ) sub
        WHERE evidence.id = sub.id
        """
    )
    op.alter_column("evidence", "evidence_number", nullable=False)
    op.create_index("ix_evidence_evidence_number", "evidence", ["evidence_number"], unique=True)

    op.execute(
        """
        CREATE TABLE evidence_access (
            id UUID PRIMARY KEY,
            evidence_id UUID NOT NULL REFERENCES evidence(id),
            user_id UUID NOT NULL REFERENCES users(id),
            action evidenceaccessaction NOT NULL,
            result VARCHAR(10) NOT NULL,
            reason VARCHAR(200),
            ip_address VARCHAR(45),
            request_id VARCHAR(64),
            accessed_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.create_index("ix_evidence_access_evidence_time", "evidence_access", ["evidence_id", "accessed_at"])

    op.create_table(
        "evidence_custody",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("evidence.id"), nullable=False),
        sa.Column("custody_number", sa.Integer(), nullable=False),
        sa.Column("from_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("to_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("transferred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.String(300), nullable=True),
    )
    op.create_index("ix_evidence_custody_evidence", "evidence_custody", ["evidence_id", "custody_number"])

    op.create_table(
        "evidence_examinations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("evidence.id"), nullable=False),
        sa.Column("examiner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("tool", sa.String(100), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("findings_summary", postgresql.JSONB, nullable=True),
    )
    op.create_index("ix_evidence_examinations_evidence", "evidence_examinations", ["evidence_id"])


def downgrade() -> None:
    op.drop_table("evidence_examinations")
    op.drop_table("evidence_custody")
    op.drop_table("evidence_access")
    op.drop_index("ix_evidence_evidence_number", table_name="evidence")
    op.drop_column("evidence", "sealed_at")
    op.drop_column("evidence", "collected_at")
    op.drop_column("evidence", "av_scanned_at")
    op.drop_column("evidence", "av_status")
    op.drop_column("evidence", "collector_id")
    op.drop_column("evidence", "source_device")
    op.drop_column("evidence", "category")
    op.drop_column("evidence", "custody_status")
    op.drop_column("evidence", "evidence_number")
    op.execute("DROP TYPE IF EXISTS custodystatus")
    op.execute("DROP TYPE IF EXISTS evidencecategory")
    op.execute("DROP TYPE IF EXISTS evidenceaccessaction")