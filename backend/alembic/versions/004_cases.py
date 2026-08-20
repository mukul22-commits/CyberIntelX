"""Cases module

Revision ID: 004_cases
Revises: 003_user_profile
Create Date: 2026-08-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "004_cases"
down_revision: Union[str, None] = "003_user_profile"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    case_status = postgresql.ENUM(
        "OPEN", "IN_PROGRESS", "UNDER_INVESTIGATION", "PENDING_REVIEW", "CLOSED",
        name="casestatus",
        create_type=False,
    )
    case_status.create(op.get_bind(), checkfirst=True)

    case_priority = postgresql.ENUM(
        "LOW", "MEDIUM", "HIGH", "CRITICAL",
        name="casepriority",
        create_type=False,
    )
    case_priority.create(op.get_bind(), checkfirst=True)

    complaint_category = postgresql.ENUM(
        "financial_fraud", "upi_payment_fraud", "phishing", "account_compromise",
        "identity_theft", "social_media_abuse", "cyber_stalking", "extortion",
        "malware", "ransomware", "data_theft", "ecommerce_fraud",
        "investment_scam", "impersonation", "other_cyber_enabled",
        name="complaintcategory",
        create_type=False,
    )

    op.create_table(
        "cases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("case_number", sa.String(24), unique=True, nullable=False, index=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("category", complaint_category, nullable=False),
        sa.Column("priority", case_priority, server_default="MEDIUM", nullable=False),
        sa.Column("status", case_status, server_default="OPEN", nullable=False),
        sa.Column("status_changed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("source_complaint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("complaints.id"), nullable=True),
        sa.Column("assigned_officer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_index("ix_cases_status", "cases", ["status"])
    op.create_index("ix_cases_priority", "cases", ["priority"])
    op.create_index("ix_cases_assigned_officer", "cases", ["assigned_officer_id"])

    op.create_table(
        "case_status_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("old_status", case_status, nullable=True),
        sa.Column("new_status", case_status, nullable=False),
        sa.Column("actor", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("note", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "case_notes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("is_internal", sa.Boolean, server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "case_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("officer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assigned_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.String(200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("case_assignments")
    op.drop_table("case_notes")
    op.drop_table("case_status_history")
    op.drop_table("cases")
    sa.Enum(name="casepriority").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="casestatus").drop(op.get_bind(), checkfirst=True)