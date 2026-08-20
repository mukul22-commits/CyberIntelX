"""IOC module

Revision ID: 006_iocs
Revises: 005_evidence
Create Date: 2026-08-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "006_iocs"
down_revision: Union[str, None] = "005_evidence"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    ioc_type = postgresql.ENUM(
        "ip", "domain", "url", "sha256", "md5", "email", "phone", "bitcoin_address",
        name="ioctype",
        create_type=False,
    )
    ioc_type.create(op.get_bind(), checkfirst=True)

    ioc_severity = postgresql.ENUM(
        "LOW", "MEDIUM", "HIGH", "CRITICAL",
        name="iocseverity",
        create_type=False,
    )
    ioc_severity.create(op.get_bind(), checkfirst=True)

    ioc_verdict = postgresql.ENUM(
        "MALICIOUS", "SUSPICIOUS", "CLEAN", "UNKNOWN",
        name="iocverdict",
        create_type=False,
    )
    ioc_verdict.create(op.get_bind(), checkfirst=True)

    enrichment_status = postgresql.ENUM(
        "PENDING", "RUNNING", "COMPLETED", "FAILED",
        name="enrichmentstatus",
        create_type=False,
    )
    enrichment_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "iocs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("type", ioc_type, nullable=False),
        sa.Column("value", sa.String(512), nullable=False),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("severity", ioc_severity, nullable=False, server_default="MEDIUM"),
        sa.Column("source", sa.String(100), nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("first_seen", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("type", "value", name="uq_iocs_type_value"),
    )
    op.create_index("ix_iocs_type", "iocs", ["type"])
    op.create_index("ix_iocs_severity", "iocs", ["severity"])

    op.create_table(
        "ioc_reputation",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("ioc_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("iocs.id"), nullable=False, index=True),
        sa.Column("score", sa.Integer, nullable=False, server_default="0"),
        sa.Column("verdict", ioc_verdict, nullable=False, server_default="UNKNOWN"),
        sa.Column("provider", sa.String(100), nullable=False),
        sa.Column("raw_data", postgresql.JSONB, nullable=True),
        sa.Column("last_checked", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "ioc_enrichments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("ioc_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("iocs.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(100), nullable=False),
        sa.Column("status", enrichment_status, nullable=False, server_default="PENDING"),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("payload", postgresql.JSONB, nullable=True),
        sa.Column("error", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("ioc_enrichments")
    op.drop_table("ioc_reputation")
    op.drop_table("iocs")
    sa.Enum(name="enrichmentstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="iocverdict").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="iocseverity").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="ioctype").drop(op.get_bind(), checkfirst=True)