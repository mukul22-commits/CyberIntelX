import uuid
from datetime import datetime, timezone

from sqlalchemy import BigInteger, Column, DateTime, Enum, ForeignKey, Index, String, Text
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import JSONB, UUID
from backend.app.models.enums import CustodyStatus, EvidenceCategory, EvidenceStatus


class Evidence(Base):
    __tablename__ = "evidence"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id"), nullable=False, index=True)
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    evidence_number = Column(String(30), unique=True, nullable=False)
    original_filename = Column(String(300), nullable=False)
    stored_filename = Column(String(100), unique=True, nullable=False)
    content_type = Column(String(100), nullable=False)
    size_bytes = Column(BigInteger, nullable=False)
    sha256 = Column(String(64), nullable=False)

    status = Column(Enum(EvidenceStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]), default=EvidenceStatus.UPLOADED, nullable=False)
    custody_status = Column(Enum(CustodyStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]), default=CustodyStatus.IN_CUSTODY, nullable=False)
    category = Column(Enum(EvidenceCategory, native_enum=False, values_callable=lambda x: [e.value for e in x]), default=EvidenceCategory.OTHER, nullable=False)
    source_device = Column(String(200), nullable=True)
    collector_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    collected_at = Column(DateTime(timezone=True), nullable=True)
    sealed_at = Column(DateTime(timezone=True), nullable=True)
    av_status = Column(String(20), nullable=True)  # CLEAN | INFECTED | ERROR | PENDING_SCAN | NOT_SCANNED
    av_scanned_at = Column(DateTime(timezone=True), nullable=True)
    analysis = Column(JSONB, nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    case = relationship("Case", backref="evidence")

    __table_args__ = (
        Index("ix_evidence_sha256", "sha256"),
        Index("ix_evidence_status", "status"),
    )