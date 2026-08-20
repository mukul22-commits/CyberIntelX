"""Admin analytics endpoints (Phase 03, blueprint §4.2).

All endpoints are admin-only and time-boxed.
"""
import logging

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_admin_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.services.analytics import AnalyticsService
from backend.app.services.audit import AuditService, client_ip

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/complaints",
    summary="Complaint KPIs: totals, funnel, categories, 30-day trend (admin)",
)
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def complaint_kpis(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AnalyticsService(db)
    return await service.complaints_kpis(days=days)


@router.get(
    "/cases",
    summary="Case KPIs: open/closed, MTTR, by category/priority (admin)",
)
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def case_kpis(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AnalyticsService(db)
    return await service.cases_kpis(days=days)


@router.get(
    "/iocs",
    summary="IOC KPIs: totals, new-IOC rate, top types (admin)",
)
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def ioc_kpis(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AnalyticsService(db)
    return await service.ioc_kpis(days=days)


@router.get(
    "/officers",
    summary="Officer performance: resolved, open, SLA hit rate (admin)",
)
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def officer_kpis(
    request: Request,
    days: int = Query(90, ge=1, le=365),
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AnalyticsService(db)
    return await service.officer_kpis(days=days)