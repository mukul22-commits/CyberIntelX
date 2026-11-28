import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import JSONB, UUID
from backend.app.models.enums import CollectorStatus, IOCSeverity


class IntelEvent(Base):
    __tablename__ = "intel_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(100), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    link = Column(String(500), nullable=True)
    severity = Column(Enum(IOCSeverity, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False, default=IOCSeverity.MEDIUM)
    confidence = Column(Float, nullable=False, default=0.5)
    threat_score = Column(Integer, nullable=True)
    sentiment = Column(String(20), nullable=True)
    raw_data = Column(JSONB, nullable=True)
    related_iocs = Column(JSONB, nullable=True)
    fingerprint = Column(String(64), nullable=False, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_intel_events_severity", "severity"),
    )


class CollectorRun(Base):
    __tablename__ = "collector_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collector_name = Column(String(100), nullable=False, index=True)
    status = Column(Enum(CollectorStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False)
    items_added = Column(Integer, nullable=False, default=0)
    items_skipped = Column(Integer, nullable=False, default=0)
    error = Column(String(500), nullable=True)
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    finished_at = Column(DateTime(timezone=True), nullable=True)