import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import JSONB, UUID
from backend.app.models.enums import EvidenceAccessAction


class EvidenceAccess(Base):
    """One row per evidence access (view/download/analyze/export/denied)."""

    __tablename__ = "evidence_access"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_id = Column(UUID(as_uuid=True), ForeignKey("evidence.id"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    action = Column(Enum(EvidenceAccessAction, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False)
    result = Column(String(10), nullable=False)
    reason = Column(String(200), nullable=True)
    ip_address = Column(String(45), nullable=True)
    request_id = Column(String(64), nullable=True)
    accessed_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    evidence = relationship("Evidence", backref="access_records")

    __table_args__ = (
        Index("ix_evidence_access_evidence_time", "evidence_id", "accessed_at"),
    )


class EvidenceCustody(Base):
    """Chain of custody edges: from_user -> to_user handovers."""

    __tablename__ = "evidence_custody"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_id = Column(UUID(as_uuid=True), ForeignKey("evidence.id"), nullable=False, index=True)
    custody_number = Column(Integer, nullable=False)
    from_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    to_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    transferred_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    received_at = Column(DateTime(timezone=True), nullable=True)
    reason = Column(String(300), nullable=True)

    evidence = relationship("Evidence", backref="custody_records")

    __table_args__ = (
        Index("ix_evidence_custody_evidence", "evidence_id", "custody_number"),
    )


class EvidenceExamination(Base):
    """Analysis run record (examiner, tool, findings)."""

    __tablename__ = "evidence_examinations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_id = Column(UUID(as_uuid=True), ForeignKey("evidence.id"), nullable=False, index=True)
    examiner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    tool = Column(String(100), nullable=False)
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    findings_summary = Column(JSONB, nullable=True)

    evidence = relationship("Evidence", backref="examinations")