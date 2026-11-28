import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import JSONB, UUID
from backend.app.models.enums import AlertChannel, AlertStatus, IOCSeverity


class AlertRule(Base):
    __tablename__ = "alert_rules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False, unique=True)
    description = Column(String(500), nullable=True)
    severity = Column(Enum(IOCSeverity, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False, default=IOCSeverity.MEDIUM)
    trigger = Column(String(200), nullable=False)
    threshold = Column(Integer, nullable=False, default=1)
    window_minutes = Column(Integer, nullable=False, default=10)
    channels = Column(JSONB, nullable=True)
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    alerts = relationship("Alert", backref="rule")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_id = Column(UUID(as_uuid=True), ForeignKey("alert_rules.id"), nullable=False, index=True)
    severity = Column(Enum(IOCSeverity, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False)
    title = Column(String(300), nullable=False)
    message = Column(String(1000), nullable=True)
    source_type = Column(String(50), nullable=True)
    source_id = Column(String(100), nullable=True)
    related_value = Column(String(512), nullable=True, index=True)
    status = Column(Enum(AlertStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False, default=AlertStatus.NEW)
    channels = Column(JSONB, nullable=True)
    hit_count = Column(Integer, nullable=False, default=1)
    fingerprint = Column(String(64), nullable=False, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    seen_at = Column(DateTime(timezone=True), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    dismissed_at = Column(DateTime(timezone=True), nullable=True)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id"), nullable=True, index=True)
    assigned_to = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)

    __table_args__ = (
        Index("ix_alerts_status", "status"),
        Index("ix_alerts_severity", "severity"),
    )


class AlertHit(Base):
    __tablename__ = "alert_hits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_id = Column(UUID(as_uuid=True), ForeignKey("alert_rules.id"), nullable=False, index=True)
    related_value = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_alert_hits_rule_created", "rule_id", "created_at"),
    )