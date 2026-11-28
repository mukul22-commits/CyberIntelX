"""Campaign monitoring API endpoints (Phase 13 P1).

Supports campaign registration, IOC/CVE/alert correlation,
search/filtering, and statistics. Relationships are explicit
analyst hypotheses — not verified threat‑actor attribution.
"""
import logging
import uuid
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_

from backend.app.core.deps import require_officer_role, require_admin_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.db.models.campaigns import Campaign
from backend.app.db.models.iocs import IOC
from backend.app.db.models.intel import IntelEvent
from backend.app.db.models.alerts import Alert
from backend.app.db.models.cases import Case
from backend.app.models.enums import CaseStatus, IOCSeverity
from backend.app.services.audit import AuditService, client_ip
from backend.app.services.campaigns import CampaignService

logger = logging.getLogger(__name__)
router = APIRouter()


class CampaignCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=500)
    severity: IOCSeverity = IOCSeverity.MEDIUM
    status: CaseStatus = CaseStatus.OPEN
    source: Optional[str] = Field(None, max_length=100)


class CampaignUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=500)
    severity: Optional[IOCSeverity] = None
    status: Optional[CaseStatus] = None


class CampaignResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    status: str
    severity: str
    confidence: float
    source: Optional[str]
    threat_actor: Optional[str]
    activity_timeline: list
    related_ioc_count: int
    related_cve_count: int
    related_alert_count: int
    created_by: str
    created_at: str
    updated_at: str


def _to_response(campaign) -> CampaignResponse:
    return CampaignResponse(
        id=str(campaign.id),
        name=campaign.name,
        description=campaign.description,
        status=campaign.status.value,
        severity=campaign.severity.value,
        confidence=campaign.confidence,
        source=campaign.source,
        threat_actor=campaign.threat_actor,
        activity_timeline=campaign.activity_timeline or [],
        related_ioc_count=len(campaign.related_ioc_ids or []),
        related_cve_count=len(campaign.related_cve_ids or []),
        related_alert_count=len(campaign.related_alert_ids or []),
        created_by=str(campaign.created_by),
        created_at=campaign.created_at.isoformat(),
        updated_at=campaign.updated_at.isoformat(),
    )


@router.post(
    "/",
    response_model=CampaignResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a campaign (admin or officer)",
)
@limiter.limit(rate_limit("OFFICER_RATE_LIMIT"))
async def create_campaign(
    request: Request,
    payload: CampaignCreateRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CampaignService(db)
    try:
        campaign = await service.create(
            name=payload.name,
            description=payload.description,
            severity=payload.severity,
            status=payload.status,
            source=payload.source,
            user=current,
        )
    except Exception:
        await db.rollback()
        logger.exception("Campaign creation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Campaign creation failed",
        )
    await AuditService(db).record(
        action="campaign.create",
        resource_type="campaign",
        resource_id=str(campaign.id),
        actor=current,
        after={"name": campaign.name, "status": campaign.status.value},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("Campaign %s created by %s", campaign.id, current.get("sub"))
    return _to_response(campaign)


@router.get(
    "/",
    response_model=list[CampaignResponse],
    summary="List campaigns with filtering",
)
@limiter.limit(rate_limit("OFFICER_RATE_LIMIT"))
async def list_campaigns(
    request: Request,
    severity: Optional[IOCSeverity] = Query(None, alias="severity"),
    status: Optional[CaseStatus] = Query(None, alias="status"),
    source: Optional[str] = Query(None, max_length=100, alias="source"),
    related_ioc_min: Optional[int] = Query(None, ge=0, le=1000, alias="related_ioc_min"),
    related_ioc_max: Optional[int] = Query(None, ge=0, le=1000, alias="related_ioc_max"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CampaignService(db)
    items = await service.list(
        severity=severity,
        status=status,
        source=source,
        related_ioc_min=related_ioc_min,
        related_ioc_max=related_ioc_max,
        limit=limit,
        offset=offset,
    )
    return [_to_response(c) for c in items]


@router.get(
    "/{campaign_id}",
    response_model=CampaignResponse,
    summary="Get a single campaign",
)
async def get_campaign(
    campaign_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CampaignService(db)
    try:
        campaign = await service.get(campaign_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return _to_response(campaign)


class CampaignIOCAddRequest(BaseModel):
    ioc_id: uuid.UUID


@router.post(
    "/{campaign_id}/iocs",
    summary="Add an IOC to a campaign",
)
async def add_campaign_ioc(
    request: Request,
    campaign_id: uuid.UUID,
    payload: CampaignIOCAddRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CampaignService(db)
    try:
        campaign = await service.add_ioc(campaign_id, payload.ioc_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    await AuditService(db).record(
        action="campaign.ioc.add",
        resource_type="campaign",
        resource_id=str(campaign_id),
        actor=current,
        after={"ioc_id": str(payload.ioc_id)},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("IOC %s added to campaign %s by %s", payload.ioc_id, campaign_id, current.get("sub"))
    return {"message": "IOC added to campaign"}


class CampaignCVEAddRequest(BaseModel):
    cve_id: str


@router.post(
    "/{campaign_id}/cvEs",
    summary="Add a CVE to a campaign",
)
async def add_campaign_cve(
    request: Request,
    campaign_id: uuid.UUID,
    payload: CampaignCVEAddRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CampaignService(db)
    try:
        await service.add_cve(campaign_id, payload.cve_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    await AuditService(db).record(
        action="campaign.cve.add",
        resource_type="campaign",
        resource_id=str(campaign_id),
        actor=current,
        after={"cve_id": payload.cve_id},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("CVE %s added to campaign %s by %s", payload.cve_id, campaign_id, current.get("sub"))
    return {"message": "CVE added to campaign"}


class CampaignAlertAddRequest(BaseModel):
    alert_id: uuid.UUID


@router.post(
    "/{campaign_id}/alerts",
    summary="Add an alert to a campaign",
)
async def add_campaign_alert(
    request: Request,
    campaign_id: uuid.UUID,
    payload: CampaignAlertAddRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CampaignService(db)
    try:
        await service.add_alert(campaign_id, payload.alert_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    await AuditService(db).record(
        action="campaign.alert.add",
        resource_type="campaign",
        resource_id=str(campaign_id),
        actor=current,
        after={"alert_id": str(payload.alert_id)},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("Alert %s added to campaign %s by %s", payload.alert_id, campaign_id, current.get("sub"))
    return {"message": "Alert added to campaign"}


@router.get(
    "/{campaign_id}/statistics",
    summary="Campaign statistics",
)
async def campaign_statistics(
    campaign_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CampaignService(db)
    try:
        stats = await service.statistics(campaign_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    return stats


@router.post(
    "/{campaign_id}/status",
    summary="Update campaign status",
)
async def update_campaign_status(
    request: Request,
    campaign_id: uuid.UUID,
    payload: CampaignUpdateRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CampaignService(db)
    try:
        campaign = await service.update_status(
            campaign_id,
            status=payload.status,
            severity=payload.severity,
            name=payload.name,
            description=payload.description,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    await AuditService(db).record(
        action="campaign.update",
        resource_type="campaign",
        resource_id=str(campaign_id),
        actor=current,
        after={"status": campaign.status.value, "severity": campaign.severity.value},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("Campaign %s status updated by %s", campaign_id, current.get("sub"))
    return _to_response(campaign)