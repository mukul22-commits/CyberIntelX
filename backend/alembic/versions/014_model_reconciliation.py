"""Reconcile model/migration drift on audit_logs.

Revision ID: 014_model_reconciliation
Revises: 013_audit_extensions
Create Date: 2026-08-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "014_model_reconciliation"
down_revision: Union[str, None] = "013_audit_extensions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_resource_type", "audit_logs", ["resource_type"])
    op.create_index("ix_audit_logs_resource_id", "audit_logs", ["resource_id"])
    op.create_index("ix_audit_logs_block_hash", "audit_logs", ["block_hash"])


def downgrade() -> None:
    op.drop_index("ix_audit_logs_block_hash", "audit_logs")
    op.drop_index("ix_audit_logs_resource_id", "audit_logs")
    op.drop_index("ix_audit_logs_resource_type", "audit_logs")
    op.drop_index("ix_audit_logs_actor_id", "audit_logs")
