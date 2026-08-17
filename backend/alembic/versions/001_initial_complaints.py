"""Initial complaints schema

Revision ID: 001_initial
Revises:
Create Date: 2026-08-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    complaint_category = postgresql.ENUM(
        "financial_fraud", "upi_payment_fraud", "phishing", "account_compromise",
        "identity_theft", "social_media_abuse", "cyber_stalking", "extortion",
        "malware", "ransomware", "data_theft", "ecommerce_fraud",
        "investment_scam", "impersonation", "other_cyber_enabled",
        name="complaintcategory",
        create_type=False,
    )
    complaint_category.create(op.get_bind(), checkfirst=True)

    complaint_status = postgresql.ENUM(
        "SUBMITTED", "UNDER_REVIEW", "VERIFIED", "CASE_CREATED", "CLOSED",
        name="complaintstatus",
        create_type=False,
    )
    complaint_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "complaints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("reference_number", sa.String(20), unique=True, nullable=False, index=True),
        sa.Column("category", complaint_category, nullable=False),
        sa.Column("subcategory", sa.String(100), nullable=True),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("incident_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("incident_location", postgresql.JSONB, nullable=True),
        sa.Column("contact_name", sa.String(200), nullable=False),
        sa.Column("contact_phone", sa.String(20), nullable=True),
        sa.Column("contact_email", sa.String(255), nullable=True),
        sa.Column("contact_consent", sa.Boolean, default=False, nullable=False),
        sa.Column("suspected_channel", sa.String(100), nullable=True),
        sa.Column("evidence_files", postgresql.JSONB, server_default="[]"),
        sa.Column("status", complaint_status, default="SUBMITTED", nullable=False),
        sa.Column("status_changed_at", sa.DateTime(timezone=True)),
        sa.Column("notification_in_app", sa.Boolean, default=True, nullable=False),
        sa.Column("notification_email", sa.Boolean, default=False, nullable=False),
        sa.Column("internal_notes", sa.Text, nullable=True),
        sa.Column("officer_assigned", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_index("ix_complaints_category", "complaints", ["category"])
    op.create_index("ix_complaints_status", "complaints", ["status"])
    op.create_index("ix_complaints_created_at", "complaints", ["created_at"])

    op.create_table(
        "complaint_updates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("complaints.id"), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("visible_to_public", sa.Boolean, default=True, nullable=False),
        sa.Column("created_by", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "complaint_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("complaints.id"), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("details", postgresql.JSONB, nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("complaint_audit_logs")
    op.drop_table("complaint_updates")
    op.drop_table("complaints")
    sa.Enum(name="complaintstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="complaintcategory").drop(op.get_bind(), checkfirst=True)
