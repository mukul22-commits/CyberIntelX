import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import JSONB, UUID
from backend.app.models.enums import CaseStatus, IOCSeverity, CasePriority


class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(200), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    status = Column(
        Enum(CaseStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=CaseStatus.OPEN,
        nullable=False,
    )
    severity = Column(
        Enum(IOCSeverity, native_enum=False, values_callable=lambda x: [e.value for e in x]),
        default=IOCSeverity.MEDIUM,
        nullable=False,
    )
    confidence = Column(Float, nullable=False, default=0.5)
    source = Column(String(200), nullable=True)  # e.g. "CISA", "analyst", "internal"
    threat_actor = Column(String(200), nullable=True)  # analyst hypothesis; not validated
    activity_timeline = Column(JSONB, nullable=True, default=[])
    related_ioc_ids = Column(JSONB, nullable=True, default=[])  # list of IOC UUID strings
    related_cve_ids = Column(JSONB, nullable=True, default=[])  # list of CVE ID strings
    related_alert_ids = Column(JSONB, nullable=True, default=[])  # list of alert UUID strings
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )

    creator = relationship("User", backref="created_campaigns")

    __table_args__ = (
        Index("ix_campaigns_name", "name"),
        Index("ix_campaigns_status", "status"),
        Index("ix_campaigns_severity", "severity"),
    )