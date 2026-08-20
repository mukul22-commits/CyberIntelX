import logging
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.deps import require_public_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.models.enums import (
    STATUS_PUBLIC_LABELS,
    ComplaintCategory,
    ComplaintStatus,
)
from backend.app.services.audit import AuditService
from backend.app.services.complaints import ComplaintService

logger = logging.getLogger(__name__)
router = APIRouter()
settings = get_settings()


class ComplaintCreateRequest(BaseModel):
    category: ComplaintCategory
    description: str = Field(..., min_length=20, max_length=5000)
    incident_datetime: datetime
    incident_location: Optional[dict] = None
    contact_name: str = Field(..., min_length=2, max_length=200)
    contact_phone: Optional[str] = Field(None, max_length=20)
    contact_email: Optional[EmailStr] = None
    contact_consent: bool = False
    suspected_channel: Optional[str] = Field(None, max_length=100)
    subcategory: Optional[str] = Field(None, max_length=100)


class ComplaintResponse(BaseModel):
    id: str
    reference_number: str
    category: str
    status: str
    status_label: str
    created_at: str


class ComplaintDetailResponse(BaseModel):
    id: str
    reference_number: str
    category: str
    subcategory: Optional[str]
    description: str
    incident_datetime: str
    incident_location: Optional[dict]
    status: str
    status_label: str
    evidence_files: list[dict]
    created_at: str
    updated_at: str


class ComplaintUpdateResponse(BaseModel):
    id: str
    message: str
    created_at: str
    created_by: Optional[str]


class NotificationPrefsRequest(BaseModel):
    in_app: Optional[bool] = None
    email: Optional[bool] = None


class NotificationPrefsResponse(BaseModel):
    notification_in_app: bool
    notification_email: bool


@router.post(
    "/complaints",
    response_model=ComplaintResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new complaint",
)
@limiter.limit(rate_limit("PUBLIC_RATE_LIMIT"))
async def create_complaint(
    request: Request,
    complaint_data: ComplaintCreateRequest,
    _: dict = Depends(require_public_role),
    db: AsyncSession = Depends(get_db),
):
    service = ComplaintService(db)
    complaint = await service.create_complaint(
        category=complaint_data.category,
        description=complaint_data.description,
        incident_datetime=complaint_data.incident_datetime,
        contact_name=complaint_data.contact_name,
        incident_location=complaint_data.incident_location,
        contact_phone=complaint_data.contact_phone,
        contact_email=complaint_data.contact_email,
        contact_consent=complaint_data.contact_consent,
        suspected_channel=complaint_data.suspected_channel,
        subcategory=complaint_data.subcategory,
        ip_address=request.client.host if request.client else None,
    )

    await db.commit()
    await AuditService(db).record(
        action="complaint.submit",
        resource_type="complaint",
        resource_id=str(complaint.id),
        after={"reference_number": complaint.reference_number, "category": complaint.category.value},
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()

    logger.info("Complaint created: %s", complaint.reference_number)

    return ComplaintResponse(
        id=str(complaint.id),
        reference_number=complaint.reference_number,
        category=complaint.category.value,
        status=complaint.status.value,
        status_label=STATUS_PUBLIC_LABELS[complaint.status],
        created_at=complaint.created_at.isoformat(),
    )


@router.post(
    "/complaints/{reference_number}/evidence",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    summary="Upload evidence for a complaint",
)
async def upload_evidence(
    reference_number: str,
    file: UploadFile = File(...),
    _: dict = Depends(require_public_role),
    db: AsyncSession = Depends(get_db),
):
    service = ComplaintService(db)
    complaint = await service.get_complaint_by_reference(reference_number)
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    if file.size and file.size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit",
        )

    allowed_types = {
        "image/jpeg", "image/png", "image/gif", "image/webp",
        "application/pdf", "video/mp4", "video/quicktime",
        "text/plain", "application/zip",
    }
    if file.content_type and file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"File type '{file.content_type}' not allowed",
        )

    content = await file.read()
    stored_name = await service.add_evidence_file(complaint.id, file.filename, content)
    await db.commit()

    logger.info("Evidence uploaded for %s: %s", reference_number, file.filename)

    return {"filename": file.filename, "stored_name": stored_name}


@router.get(
    "/complaints/{reference_number}",
    response_model=ComplaintDetailResponse,
    summary="Track complaint status by reference number",
)
async def track_complaint(
    reference_number: str,
    _: dict = Depends(require_public_role),
    db: AsyncSession = Depends(get_db),
):
    service = ComplaintService(db)
    complaint = await service.get_complaint_by_reference(reference_number)
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    return ComplaintDetailResponse(
        id=str(complaint.id),
        reference_number=complaint.reference_number,
        category=complaint.category.value,
        subcategory=complaint.subcategory,
        description=complaint.description,
        incident_datetime=complaint.incident_datetime.isoformat(),
        incident_location=complaint.incident_location,
        status=complaint.status.value,
        status_label=STATUS_PUBLIC_LABELS[complaint.status],
        evidence_files=complaint.evidence_files or [],
        created_at=complaint.created_at.isoformat(),
        updated_at=complaint.updated_at.isoformat(),
    )


@router.get(
    "/complaints/{reference_number}/updates",
    response_model=list[ComplaintUpdateResponse],
    summary="Get public updates for a complaint",
)
async def get_complaint_updates(
    reference_number: str,
    _: dict = Depends(require_public_role),
    db: AsyncSession = Depends(get_db),
):
    service = ComplaintService(db)
    complaint = await service.get_complaint_by_reference(reference_number)
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    updates = await service.get_public_updates(complaint.id)

    return [
        ComplaintUpdateResponse(
            id=str(u.id),
            message=u.message,
            created_at=u.created_at.isoformat(),
            created_by=u.created_by,
        )
        for u in updates
    ]


@router.put(
    "/complaints/{reference_number}/notification-preferences",
    response_model=NotificationPrefsResponse,
    summary="Update notification preferences",
)
async def update_notification_prefs(
    reference_number: str,
    prefs: NotificationPrefsRequest,
    _: dict = Depends(require_public_role),
    db: AsyncSession = Depends(get_db),
):
    service = ComplaintService(db)
    complaint = await service.get_complaint_by_reference(reference_number)
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    updated = await service.update_notification_preferences(
        complaint.id,
        in_app=prefs.in_app,
        email=prefs.email,
    )
    await db.commit()

    return NotificationPrefsResponse(
        notification_in_app=updated.notification_in_app,
        notification_email=updated.notification_email,
    )
