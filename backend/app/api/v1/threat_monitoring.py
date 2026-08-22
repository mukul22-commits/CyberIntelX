"""Threat monitoring API — serves threat_feed data for dashboard ticker views.

Fills gap G3: GET /threat-monitoring/feed
"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_officer_role
from backend.app.db.models.threat_feed import ThreatFeed
from backend.app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter()


class ThreatFeedItem(BaseModel):
    id: str
    source: str
    title: str
    link: str
    created_at: str


class ThreatFeedSummary(BaseModel):
    total: int
    by_source: dict[str, int]


@router.get(
    "/feed",
    response_model=list[ThreatFeedItem],
    summary="List threat feed items (officer+)",
)
async def list_threat_feed(
    current: dict = Depends(require_officer_role),
    source: Optional[str] = Query(None, description="Filter by source name"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(ThreatFeed)
    if source:
        stmt = stmt.where(ThreatFeed.source == source)
    stmt = stmt.order_by(ThreatFeed.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(stmt)
    items = list(result.scalars().all())
    return [
        ThreatFeedItem(
            id=str(t.id),
            source=t.source,
            title=t.title,
            link=t.link,
            created_at=t.created_at.isoformat() if t.created_at else "",
        )
        for t in items
    ]


@router.get(
    "/feed/summary",
    response_model=ThreatFeedSummary,
    summary="Threat feed counts by source",
)
async def threat_feed_summary(
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    total_q = await db.execute(select(func.count(ThreatFeed.id)))
    total = total_q.scalar() or 0

    source_q = await db.execute(
        select(ThreatFeed.source, func.count(ThreatFeed.id)).group_by(ThreatFeed.source)
    )
    by_source = {row[0]: row[1] for row in source_q.all()}

    return ThreatFeedSummary(total=total, by_source=by_source)
