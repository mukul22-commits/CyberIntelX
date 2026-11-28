import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import JSONB, UUID
from backend.app.models.enums import ReportFormat, ReportStatus


class Report(Base):
    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_type = Column(String(50), nullable=False, index=True)
    format = Column(Enum(ReportFormat, native_enum=False, values_callable=lambda x: [e.value for e in x]), nullable=False, default=ReportFormat.CSV)
    status = Column(Enum(ReportStatus, native_enum=False, values_callable=lambda x: [e.value for e in x]), default=ReportStatus.PENDING, nullable=False)
    params = Column(JSONB, nullable=True)
    file_path = Column(String(500), nullable=True)
    row_count = Column(Integer, nullable=True)
    error = Column(String(1000), nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    creator = relationship("User", backref="reports")

    __table_args__ = (
        Index("ix_reports_created_by", "created_by"),
        Index("ix_reports_created_at", "created_at"),
    )