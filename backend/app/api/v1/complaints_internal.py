"""Internal complaints API — officer/admin facing CRUD for complaint lifecycle.

Gaps filled (from migration assessment):
  G1: GET /complaints (list/search/filter), GET /complaints/{id} (detail)
  G2: PUT /complaints/{id}/status, PUT /complaints/{id}/assign, PUT /complaints/{id}/notes
  G4: GET /complaints/{id}/timeline
  G6: GET /complaints/summary (notification rollups)
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.deps import require_officer_role, require_permission
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.models.complaints import Complaint, ComplaintAuditLog, ComplaintUpdate
from backend.app.db.models.users import User
from backend.app.db.session import get_db
from backend.app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    VALID_STATUS_TRANSITIONS,
)
from backend.app.services.audit import AuditService, client_ip

logger = logging.getLogger(__name__)
router = APIRouter()
settings = get_settings()


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------

class ComplaintInternalResponse(BaseModel):
    id: str
    reference_number: str
    category: str
    subcategory: Optional[str] = None
    description: str
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    status: str
    officer_assigned: Optional[str] = None
    internal_notes: Optional[str] = None
    evidence_files: list[dict] = []
    created_at: str
    updated_at: str


class ComplaintSummaryResponse(BaseModel):
    total: int
    by_status: dict[str, int]
    pending: int
    resolved: int


class StatusUpdateRequest(BaseModel):
    status: ComplaintStatus
    note: Optional[str] = Field(None, max_length=2000)


class AssignRequest(BaseModel):
    officer_id: Optional[str] = None
    officer_name: Optional[str] = None


class NotesUpdateRequest(BaseModel):
    internal_notes: str = Field(..., max_length=10000)


class ComplaintNoteCreateRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)
    visible_to_public: bool = False


class ComplaintTimelineEvent(BaseModel):
    kind: str
    created_at: str
    actor: str
    detail: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _to_internal(c: Complaint) -> ComplaintInternalResponse:
    return ComplaintInternalResponse(
        id=str(c.id),
        reference_number=c.reference_number,
        category=c.category.value,
        subcategory=c.subcategory,
        description=c.description,
        contact_name=c.contact_name,
        contact_phone=c.contact_phone,
        contact_email=c.contact_email,
        status=c.status.value,
        officer_assigned=c.officer_assigned,
        internal_notes=c.internal_notes,
        evidence_files=c.evidence_files or [],
        created_at=c.created_at.isoformat() if c.created_at else "",
        updated_at=c.updated_at.isoformat() if c.updated_at else "",
    )


def _actor_label(current: dict) -> str:
    return current.get("email") or current.get("sub", "unknown")


# ---------------------------------------------------------------------------
# G1: List / search / filter complaints  (ROOT — before /summary and /{id})
# ---------------------------------------------------------------------------

@router.get(
    "/",
    response_model=list[ComplaintInternalResponse],
    summary="List and search complaints (officer/admin)",
)
async def list_complaints(
    current: dict = Depends(require_officer_role),
    status_filter: Optional[ComplaintStatus] = Query(None, alias="status"),
    category: Optional[ComplaintCategory] = None,
    q: Optional[str] = Query(None, description="Search reference_number or contact_name"),
    assigned_to: Optional[str] = Query(None, description="Filter by officer_assigned value"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Complaint)

    if status_filter:
        stmt = stmt.where(Complaint.status == status_filter)
    if category:
        stmt = stmt.where(Complaint.category == category)
    if assigned_to:
        stmt = stmt.where(Complaint.officer_assigned == assigned_to)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                Complaint.reference_number.ilike(like),
                Complaint.contact_name.ilike(like),
            )
        )

    stmt = stmt.order_by(Complaint.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    complaints = list(result.scalars().all())
    return [_to_internal(c) for c in complaints]


# ---------------------------------------------------------------------------
# G6: Summary — MUST be before /{complaint_id} to avoid path param collision
# ---------------------------------------------------------------------------

@router.get(
    "/summary",
    response_model=ComplaintSummaryResponse,
    summary="Complaint counts and risk summary (for notification center)",
)
async def complaint_summary(
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    total_q = await db.execute(select(func.count(Complaint.id)))
    total = total_q.scalar() or 0

    status_q = await db.execute(
        select(Complaint.status, func.count(Complaint.id)).group_by(Complaint.status)
    )
    by_status = {row[0].value: row[1] for row in status_q.all()}

    pending = by_status.get(ComplaintStatus.SUBMITTED.value, 0) + by_status.get(ComplaintStatus.UNDER_REVIEW.value, 0)
    resolved = by_status.get(ComplaintStatus.CASE_CREATED.value, 0) + by_status.get(ComplaintStatus.CLOSED.value, 0)

    return ComplaintSummaryResponse(
        total=total,
        by_status=by_status,
        pending=pending,
        resolved=resolved,
    )


# ---------------------------------------------------------------------------
# G1: Get single complaint
# ---------------------------------------------------------------------------

@router.get(
    "/{complaint_id}",
    response_model=ComplaintInternalResponse,
    summary="Get complaint detail (officer/admin)",
)
async def get_complaint(
    complaint_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")
    return _to_internal(complaint)


# ---------------------------------------------------------------------------
# G2: Update complaint status
# ---------------------------------------------------------------------------

@router.put(
    "/{complaint_id}/status",
    response_model=ComplaintInternalResponse,
    summary="Update complaint status (validated transitions)",
    dependencies=[Depends(require_permission("complaints", "update"))],
)
async def update_complaint_status(
    request: Request,
    complaint_id: uuid.UUID,
    payload: StatusUpdateRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    allowed = VALID_STATUS_TRANSITIONS.get(complaint.status, [])
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transition: {complaint.status.value} -> {payload.status.value}. "
                   f"Allowed: {[s.value for s in allowed]}",
        )

    old_status = complaint.status
    complaint.status = payload.status
    complaint.status_changed_at = datetime.now(timezone.utc)
    complaint.updated_at = datetime.now(timezone.utc)

    audit = ComplaintAuditLog(
        complaint_id=complaint.id,
        action="STATUS_CHANGED",
        actor=_actor_label(current),
        details={"old_status": old_status.value, "new_status": payload.status.value, "note": payload.note},
        ip_address=client_ip(request),
    )
    db.add(audit)
    await db.commit()

    logger.info("Complaint %s status: %s -> %s by %s", complaint_id, old_status.value, payload.status.value, current.get("sub"))
    return _to_internal(complaint)


# ---------------------------------------------------------------------------
# G2: Assign officer to complaint
# ---------------------------------------------------------------------------

@router.put(
    "/{complaint_id}/assign",
    response_model=ComplaintInternalResponse,
    summary="Assign an officer to a complaint",
)
async def assign_complaint(
    request: Request,
    complaint_id: uuid.UUID,
    payload: AssignRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    officer_name = payload.officer_name
    if payload.officer_id and not officer_name:
        try:
            uid = uuid.UUID(payload.officer_id)
            user_result = await db.execute(select(User).where(User.id == uid))
            user = user_result.scalar_one_or_none()
            if user:
                officer_name = user.full_name or user.email
        except (ValueError, TypeError):
            pass

    if not officer_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="officer_name or valid officer_id required")

    complaint.officer_assigned = officer_name
    complaint.updated_at = datetime.now(timezone.utc)

    audit = ComplaintAuditLog(
        complaint_id=complaint.id,
        action="OFFICER_ASSIGNED",
        actor=_actor_label(current),
        details={"officer_name": officer_name, "officer_id": payload.officer_id},
        ip_address=client_ip(request),
    )
    db.add(audit)
    await db.commit()

    logger.info("Complaint %s assigned to %s by %s", complaint_id, officer_name, current.get("sub"))
    return _to_internal(complaint)


# ---------------------------------------------------------------------------
# G2: Update investigation notes
# ---------------------------------------------------------------------------

@router.put(
    "/{complaint_id}/notes",
    response_model=ComplaintInternalResponse,
    summary="Update internal investigation notes on a complaint",
    dependencies=[Depends(require_permission("complaints", "update"))],
)
async def update_complaint_notes(
    request: Request,
    complaint_id: uuid.UUID,
    payload: NotesUpdateRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    complaint.internal_notes = payload.internal_notes
    complaint.updated_at = datetime.now(timezone.utc)

    audit = ComplaintAuditLog(
        complaint_id=complaint.id,
        action="NOTES_UPDATED",
        actor=_actor_label(current),
        ip_address=client_ip(request),
    )
    db.add(audit)
    await db.commit()

    return _to_internal(complaint)


# ---------------------------------------------------------------------------
# G4: Complaint timeline (audit log)
# ---------------------------------------------------------------------------

@router.get(
    "/{complaint_id}/timeline",
    response_model=list[ComplaintTimelineEvent],
    summary="Get complaint audit timeline",
)
async def get_complaint_timeline(
    complaint_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    audit_result = await db.execute(
        select(ComplaintAuditLog)
        .where(ComplaintAuditLog.complaint_id == complaint_id)
        .order_by(ComplaintAuditLog.created_at.asc())
    )
    logs = list(audit_result.scalars().all())

    return [
        ComplaintTimelineEvent(
            kind=log.action,
            created_at=log.created_at.isoformat() if log.created_at else "",
            actor=log.actor,
            detail=str(log.details) if log.details else None,
        )
        for log in logs
    ]


# ---------------------------------------------------------------------------
# Add complaint update (officer can add visible updates)
# ---------------------------------------------------------------------------

@router.post(
    "/{complaint_id}/updates",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    summary="Add an update to a complaint",
)
async def add_complaint_update(
    complaint_id: uuid.UUID,
    payload: ComplaintNoteCreateRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    update = ComplaintUpdate(
        complaint_id=complaint_id,
        message=payload.message,
        visible_to_public=payload.visible_to_public,
        created_by=_actor_label(current),
    )
    db.add(update)
    await db.commit()

    return {"id": str(update.id), "message": update.message, "created_at": update.created_at.isoformat()}


# ---------------------------------------------------------------------------
# G7: Complaint evidence listing and download
# ---------------------------------------------------------------------------

@router.get(
    "/{complaint_id}/evidence",
    response_model=list[dict],
    summary="List evidence files attached to a complaint",
)
async def list_complaint_evidence(
    complaint_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")
    return complaint.evidence_files or []


@router.get(
    "/{complaint_id}/evidence/{file_index}/download",
    summary="Download a specific evidence file from a complaint",
)
async def download_complaint_evidence(
    complaint_id: uuid.UUID,
    file_index: int,
    request: Request,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    from pathlib import Path

    result = await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    complaint = result.scalar_one_or_none()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    files = complaint.evidence_files or []
    if file_index < 0 or file_index >= len(files):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence file index out of range")

    file_meta = files[file_index]
    stored_name = file_meta.get("stored_name", "")
    file_path = Path(settings.UPLOAD_DIR) / str(complaint_id) / stored_name

    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence file not found on disk")

    audit = ComplaintAuditLog(
        complaint_id=complaint_id,
        action="EVIDENCE_DOWNLOADED",
        actor=_actor_label(current),
        details={"filename": file_meta.get("filename"), "file_index": file_index},
        ip_address=client_ip(request),
    )
    db.add(audit)
    await db.commit()

    from fastapi.responses import FileResponse
    return FileResponse(
        path=str(file_path),
        filename=file_meta.get("filename", stored_name),
        media_type="application/octet-stream",
    )
