"""Audit/observability extensions: result/severity/retention + request_id

Revision ID: 013_audit_extensions
Revises: 012_evidence_security
Create Date: 2026-08-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "013_audit_extensions"
down_revision: Union[str, None] = "012_evidence_security"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("audit_logs", sa.Column("result", sa.String(10), nullable=True))
    op.add_column("audit_logs", sa.Column("severity", sa.String(10), nullable=True))
    op.add_column("audit_logs", sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("security_events", sa.Column("request_id", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("security_events", "request_id")
    op.drop_column("audit_logs", "retention_expires_at")
    op.drop_column("audit_logs", "severity")
    op.drop_column("audit_logs", "result")