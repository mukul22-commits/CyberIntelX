import uuid
from datetime import datetime, timezone

from sqlalchemy import BigInteger, Column, DateTime, Enum, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import JSONB, UUID
from backend.app.models.enums import EnrichmentStatus, IOCSeverity, IOCType, IOCVerdict


class IOC(Base):
    __tablename__ = "iocs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    type = Column(Enum(IOCType, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False)
    value = Column(String(512), nullable=False)
    confidence = Column(Float, nullable=False, default=0.5)
    severity = Column(Enum(IOCSeverity, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False, default=IOCSeverity.MEDIUM)
    source = Column(String(100), nullable=True)
    tags = Column(JSONB, nullable=True)
    first_seen = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    last_seen = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    reputations = relationship("IOCReputation", backref="ioc", cascade="all, delete-orphan")
    enrichments = relationship("IOCEnrichment", backref="ioc", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("type", "value", name="uq_iocs_type_value"),
        Index("ix_iocs_type", "type"),
        Index("ix_iocs_severity", "severity"),
    )


class IOCReputation(Base):
    __tablename__ = "ioc_reputation"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ioc_id = Column(UUID(as_uuid=True), ForeignKey("iocs.id"), nullable=False, index=True)
    score = Column(Integer, nullable=False, default=0)
    verdict = Column(Enum(IOCVerdict, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False, default=IOCVerdict.UNKNOWN)
    provider = Column(String(100), nullable=False)
    raw_data = Column(JSONB, nullable=True)
    last_checked = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class IOCEnrichment(Base):
    __tablename__ = "ioc_enrichments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ioc_id = Column(UUID(as_uuid=True), ForeignKey("iocs.id"), nullable=False, index=True)
    provider = Column(String(100), nullable=False)
    status = Column(Enum(EnrichmentStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False, default=EnrichmentStatus.PENDING)
    attempts = Column(Integer, nullable=False, default=0)
    payload = Column(JSONB, nullable=True)
    error = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)