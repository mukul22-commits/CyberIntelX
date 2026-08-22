"""ThreatFeed — lightweight RSS/NEWS feed items from threat monitoring.

Maps to the legacy SQLite `threat_monitoring.db` → `threat_feed` table.
Dashboard reads this for the threat monitoring ticker views.
"""
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Index, String

from backend.app.db.session import Base
from backend.app.db.types import UUID


class ThreatFeed(Base):
    __tablename__ = "threat_feed"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=None)
    source = Column(String(100), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    link = Column(String(500), nullable=False, unique=True, index=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_threat_feed_created_at", "created_at"),
    )
