import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_admin_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.services.audit import AuditError, AuditService

logger = logging.getLogger(__name__)
router = APIRouter()


class AuditLogResponse(BaseModel):
    id: str
    actor_id: Optional[str] = None
    actor_role: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    before: Optional[dict] = None
    after: Optional[dict] = None
    result: Optional[str] = None
    severity: Optional[str] = None
    retention_expires_at: Optional[str] = None
    ip_address: Optional[str] = None
    request_id: Optional[str] = None
    block_index: int
    prev_block_hash: Optional[str] = None
    block_hash: str
    created_at: str


class VerifyResponse(BaseModel):
    total_entries: int
    integrity_ok: bool
    violations: list[dict]


def _to_response(entry) -> AuditLogResponse:
    return AuditLogResponse(
        id=str(entry.id),
        actor_id=str(entry.actor_id) if entry.actor_id else None,
        actor_role=entry.actor_role,
        action=entry.action,
        resource_type=entry.resource_type,
        resource_id=entry.resource_id,
        before=entry.before,
        after=entry.after,
        result=entry.result,
        severity=entry.severity,
        retention_expires_at=entry.retention_expires_at.isoformat() if entry.retention_expires_at else None,
        ip_address=entry.ip_address,
        request_id=entry.request_id,
        block_index=entry.block_index,
        prev_block_hash=entry.prev_block_hash,
        block_hash=entry.block_hash,
        created_at=entry.created_at.isoformat(),
    )


@router.get("/", response_model=list[AuditLogResponse], summary="List audit log entries (admin)")
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def list_logs(
    request: Request,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    actor_id: Optional[uuid.UUID] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuditService(db)
    entries = await service.list_logs(action, resource_type, actor_id, limit, offset)
    return [_to_response(e) for e in entries]


@router.get("/verify", response_model=VerifyResponse, summary="Verify tamper-evidence chain (admin)")
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def verify_chain(
    request: Request,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuditService(db)
    return await service.verify_chain()


@router.get("/{log_id}", response_model=AuditLogResponse, summary="Get a single audit entry (admin)")
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def get_log(
    request: Request,
    log_id: uuid.UUID,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuditService(db)
    try:
        entry = await service.get_log(log_id)
    except AuditError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return _to_response(entry)