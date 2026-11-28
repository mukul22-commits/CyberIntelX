import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_admin_role, require_officer_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.models.enums import IOCSeverity, IOCType, IOCVerdict
from backend.app.services.audit import AuditService, client_ip
from backend.app.services.iocs import IOCError, IOCRateLimitError, IOCAuthError, IOCService

logger = logging.getLogger(__name__)
router = APIRouter()


class IOCCreateRequest(BaseModel):
    type: IOCType
    value: str
    confidence: float = 0.5
    severity: IOCSeverity = IOCSeverity.MEDIUM
    source: Optional[str] = None
    tags: Optional[list[str]] = None


class IOCUpdateRequest(BaseModel):
    value: Optional[str] = None
    confidence: Optional[float] = None
    severity: Optional[IOCSeverity] = None
    source: Optional[str] = None
    tags: Optional[list[str]] = None


class IOCResponse(BaseModel):
    id: str
    type: str
    value: str
    confidence: float
    severity: str
    source: Optional[str] = None
    tags: list[str] = []
    first_seen: str
    last_seen: str
    created_at: str


class ReputationResponse(BaseModel):
    id: str
    ioc_id: str
    provider: str
    score: int
    verdict: str
    raw_data: Optional[dict] = None
    last_checked: str


def _to_ioc_response(ioc) -> IOCResponse:
    return IOCResponse(
        id=str(ioc.id),
        type=ioc.type.value,
        value=ioc.value,
        confidence=ioc.confidence,
        severity=ioc.severity.value,
        source=ioc.source,
        tags=ioc.tags or [],
        first_seen=ioc.first_seen.isoformat(),
        last_seen=ioc.last_seen.isoformat(),
        created_at=ioc.created_at.isoformat(),
    )


def _to_reputation_response(rep) -> ReputationResponse:
    return ReputationResponse(
        id=str(rep.id),
        ioc_id=str(rep.ioc_id),
        provider=rep.provider,
        score=rep.score,
        verdict=rep.verdict.value,
        raw_data=rep.raw_data,
        last_checked=rep.last_checked.isoformat(),
    )


def _handle_ioc_error(exc: IOCError):
    if isinstance(exc, IOCRateLimitError):
        return HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))
    if "not found" in str(exc):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/", response_model=list[IOCResponse], summary="List IOCs with filters")
async def list_iocs(
    type: Optional[IOCType] = Query(None, alias="type"),
    severity: Optional[IOCSeverity] = None,
    min_confidence: Optional[float] = Query(None, ge=0.0, le=1.0),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = IOCService(db)
    items = await service.list_iocs(type, severity, min_confidence, limit, offset)
    return [_to_ioc_response(i) for i in items]


@router.post("/", response_model=IOCResponse, status_code=status.HTTP_201_CREATED, summary="Add an IOC")
@limiter.limit(rate_limit("OFFICER_RATE_LIMIT"))
async def create_ioc(
    request: Request,
    payload: IOCCreateRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = IOCService(db)
    try:
        ioc = await service.create_ioc(
            ioc_type=payload.type,
            value=payload.value,
            confidence=payload.confidence,
            severity=payload.severity,
            source=payload.source,
            tags=payload.tags,
            user=current,
        )
    except IOCError as exc:
        raise _handle_ioc_error(exc)
    await AuditService(db).record(
        action="ioc.create",
        resource_type="ioc",
        resource_id=str(ioc.id),
        actor=current,
        after={"type": ioc.type.value, "value": ioc.value, "confidence": ioc.confidence},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("IOC %s %s added by %s", payload.type.value, ioc.value, current.get("sub"))
    return _to_ioc_response(ioc)


@router.get("/search", response_model=list[IOCResponse], summary="Search IOCs by value/source")
async def search_iocs(
    q: str = Query(..., min_length=2),
    limit: int = Query(50, ge=1, le=200),
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = IOCService(db)
    items = await service.search_iocs(q, limit)
    return [_to_ioc_response(i) for i in items]


@router.get("/{ioc_id}", response_model=IOCResponse, summary="Get a single IOC")
async def get_ioc(
    ioc_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = IOCService(db)
    try:
        ioc = await service.get_ioc(ioc_id)
    except IOCError as exc:
        raise _handle_ioc_error(exc)
    return _to_ioc_response(ioc)


@router.get("/{ioc_id}/reputation", response_model=list[ReputationResponse], summary="List reputation records")
async def list_reputation(
    ioc_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    from backend.app.db.models.iocs import IOCReputation
    from sqlalchemy import select

    service = IOCService(db)
    try:
        await service.get_ioc(ioc_id)
    except IOCError as exc:
        raise _handle_ioc_error(exc)
    result = await db.execute(
        select(IOCReputation).where(IOCReputation.ioc_id == ioc_id).order_by(IOCReputation.created_at.desc())
    )
    return [_to_reputation_response(r) for r in result.scalars().all()]


@router.put("/{ioc_id}", response_model=IOCResponse, summary="Update an IOC (admin)")
async def update_ioc(
    request: Request,
    ioc_id: uuid.UUID,
    payload: IOCUpdateRequest,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = IOCService(db)
    try:
        before = await service.get_ioc(ioc_id)
        ioc = await service.update_ioc(
            ioc_id,
            value=payload.value,
            confidence=payload.confidence,
            severity=payload.severity,
            source=payload.source,
            tags=payload.tags,
        )
    except IOCError as exc:
        raise _handle_ioc_error(exc)
    await AuditService(db).record(
        action="ioc.update",
        resource_type="ioc",
        resource_id=str(ioc_id),
        actor=current,
        before={"value": before.value, "confidence": before.confidence, "severity": before.severity.value},
        after={"value": ioc.value, "confidence": ioc.confidence, "severity": ioc.severity.value},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("IOC %s updated by %s", ioc_id, current.get("sub"))
    return _to_ioc_response(ioc)


@router.delete("/{ioc_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an IOC (admin)")
async def delete_ioc(
    request: Request,
    ioc_id: uuid.UUID,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = IOCService(db)
    try:
        await service.delete_ioc(ioc_id)
    except IOCError as exc:
        raise _handle_ioc_error(exc)
    await AuditService(db).record(
        action="ioc.delete",
        resource_type="ioc",
        resource_id=str(ioc_id),
        actor=current,
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("IOC %s deleted by %s", ioc_id, current.get("sub"))


class EnrichIOCRequest(BaseModel):
    use_live_providers: bool = False


@router.post(
    "/{ioc_id}/enrich",
    response_model=ReputationResponse,
    summary="Run enrichment against IOC providers",
)
async def enrich_ioc(
    ioc_id: uuid.UUID,
    request: Request,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = IOCService(db)
    try:
        reputation = await service.enrich_ioc(ioc_id, use_live_providers=True)
    except IOCAuthError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except IOCError as exc:
        raise _handle_ioc_error(exc)
    await db.commit()
    logger.info(
        "IOC %s enriched by %s (verdict=%s, live=%s)",
        ioc_id,
        current.get("sub"),
        reputation.verdict.value,
        reputation.raw_data.get("non_authoritative", False) if reputation.raw_data else False,
    )
    return _to_reputation_response(reputation)


@router.post(
    "/{ioc_id}/enrich/manual",
    response_model=ReputationResponse,
    summary="Run enrichment with optional live providers",
)
async def enrich_ioc_manual(
    ioc_id: uuid.UUID,
    payload: EnrichIOCRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    """Enrich an IOC allowing the caller to opt-in to live providers.

    If ``use_live_providers`` is True and the provider has valid API
    credentials (e.g. ``VT_API_KEY``), the real external API is called.
    Otherwise the result is clearly labelled ``non_authoritative``.
    """
    service = IOCService(db)
    try:
        reputation = await service.enrich_ioc(ioc_id, use_live_providers=payload.use_live_providers)
    except IOCAuthError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except IOCError as exc:
        raise _handle_ioc_error(exc)
    await db.commit()
    logger.info(
        "IOC %s enriched by %s (verdict=%s, live=%s, non_auth=%s)",
        ioc_id,
        current.get("sub"),
        reputation.verdict.value,
        payload.use_live_providers,
        reputation.raw_data.get("non_authoritative", False) if reputation.raw_data else False,
    )
    return _to_reputation_response(reputation)