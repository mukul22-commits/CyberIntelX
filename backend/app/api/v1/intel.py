import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_admin_role, require_officer_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.models.intel import CollectorRun
from backend.app.db.session import get_db
from backend.app.models.enums import CollectorStatus, IOCSeverity
from backend.app.services.audit import AuditService, client_ip
from backend.app.services.intel import COLLECTORS, IntelError, IntelService

logger = logging.getLogger(__name__)
router = APIRouter()


class IntelEventResponse(BaseModel):
    id: str
    source: str
    title: str
    link: Optional[str] = None
    severity: str
    confidence: float
    threat_score: Optional[int] = None
    sentiment: Optional[str] = None
    related_iocs: list[str] = []
    created_at: str


class CollectorRunResponse(BaseModel):
    id: str
    collector_name: str
    status: str
    items_added: int
    items_skipped: int
    error: Optional[str] = None
    started_at: str
    finished_at: Optional[str] = None


class CollectorStatusResponse(BaseModel):
    name: str
    label: str
    last_status: Optional[str] = None
    last_run_at: Optional[str] = None
    items_added: int = 0


class CorrelateResponse(BaseModel):
    value: str
    events: list[dict]
    iocs: list[dict]


def _to_event_response(event) -> IntelEventResponse:
    return IntelEventResponse(
        id=str(event.id),
        source=event.source,
        title=event.title,
        link=event.link,
        severity=event.severity.value,
        confidence=event.confidence,
        threat_score=event.threat_score,
        sentiment=event.sentiment,
        related_iocs=event.related_iocs or [],
        created_at=event.created_at.isoformat(),
    )


def _to_run_response(run: CollectorRun) -> CollectorRunResponse:
    return CollectorRunResponse(
        id=str(run.id),
        collector_name=run.collector_name,
        status=run.status.value,
        items_added=run.items_added,
        items_skipped=run.items_skipped,
        error=run.error,
        started_at=run.started_at.isoformat(),
        finished_at=run.finished_at.isoformat() if run.finished_at else None,
    )


@router.get("/events", response_model=list[IntelEventResponse], summary="List intel events")
async def list_events(
    source: Optional[str] = None,
    severity: Optional[IOCSeverity] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = IntelService(db)
    events = await service.list_events(source, severity, limit, offset)
    return [_to_event_response(e) for e in events]


@router.get("/events/{event_id}", response_model=IntelEventResponse, summary="Get a single intel event")
async def get_event(
    event_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = IntelService(db)
    try:
        event = await service.get_event(event_id)
    except IntelError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return _to_event_response(event)


@router.get("/correlate", response_model=CorrelateResponse, summary="Correlate events and IOCs by value")
async def correlate(
    value: str = Query(..., min_length=2),
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = IntelService(db)
    return await service.correlate(value)


@router.get("/collectors", response_model=list[CollectorStatusResponse], summary="Collector registry + last runs (admin)")
async def list_collectors(
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(CollectorRun).order_by(CollectorRun.started_at.desc()))
    runs = list(result.scalars().all())
    last_by_name: dict[str, CollectorRun] = {}
    for run in runs:
        if run.collector_name not in last_by_name:
            last_by_name[run.collector_name] = run

    response = []
    for name, definition in COLLECTORS.items():
        last = last_by_name.get(name)
        response.append(
            CollectorStatusResponse(
                name=name,
                label=definition["label"],
                last_status=last.status.value if last else None,
                last_run_at=last.finished_at.isoformat() if last and last.finished_at else None,
                items_added=last.items_added if last else 0,
            )
        )
    return response


@router.post(
    "/collectors/{name}/run",
    response_model=CollectorRunResponse,
    summary="Run a collector job (admin)",
)
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def run_collector(
    request: Request,
    name: str,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = IntelService(db)
    try:
        run = await service.run_collector(name)
    except IntelError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    await AuditService(db).record(
        action="collector.run",
        resource_type="collector",
        resource_id=name,
        actor=current,
        after={"status": run.status.value, "added": run.items_added, "skipped": run.items_skipped},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info(
        "Collector %s run by %s: added=%s skipped=%s",
        name,
        current.get("sub"),
        run.items_added,
        run.items_skipped,
    )
    return _to_run_response(run)