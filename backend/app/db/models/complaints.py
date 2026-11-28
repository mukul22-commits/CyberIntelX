import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import JSONB, UUID
from backend.app.models.enums import ComplaintCategory, ComplaintStatus


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reference_number = Column(String(20), unique=True, nullable=False, index=True)

    category = Column(Enum(ComplaintCategory, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False)
    subcategory = Column(String(100), nullable=True)
    description = Column(Text, nullable=False)

    incident_datetime = Column(DateTime(timezone=True), nullable=False)
    incident_location = Column(JSONB, nullable=True)

    contact_name = Column(String(200), nullable=False)
    contact_phone = Column(String(20), nullable=True)
    contact_email = Column(String(255), nullable=True)
    contact_consent = Column(Boolean, default=False, nullable=False)

    suspected_channel = Column(String(100), nullable=True)
    evidence_files = Column(JSONB, default=list)

    status = Column(Enum(ComplaintStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]), default=ComplaintStatus.SUBMITTED, nullable=False)
    status_changed_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    notification_in_app = Column(Boolean, default=True, nullable=False)
    notification_email = Column(Boolean, default=False, nullable=False)

    internal_notes = Column(Text, nullable=True)
    officer_assigned = Column(String(100), nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    updates = relationship("ComplaintUpdate", back_populates="complaint", cascade="all, delete-orphan")
    audit_logs = relationship("ComplaintAuditLog", back_populates="complaint", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_complaints_category", "category"),
        Index("ix_complaints_status", "status"),
        Index("ix_complaints_created_at", "created_at"),
    )


class ComplaintUpdate(Base):
    __tablename__ = "complaint_updates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    complaint_id = Column(UUID(as_uuid=True), ForeignKey("complaints.id"), nullable=False)
    message = Column(Text, nullable=False)
    visible_to_public = Column(Boolean, default=True, nullable=False)
    created_by = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    complaint = relationship("Complaint", back_populates="updates")


class ComplaintAuditLog(Base):
    __tablename__ = "complaint_audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    complaint_id = Column(UUID(as_uuid=True), ForeignKey("complaints.id"), nullable=False)
    action = Column(String(50), nullable=False)
    actor = Column(String(100), nullable=False)
    details = Column(JSONB, nullable=True)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    complaint = relationship("Complaint", back_populates="audit_logs")
