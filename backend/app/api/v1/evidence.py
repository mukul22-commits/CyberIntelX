import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.deps import require_officer_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.models.enums import (
    EVIDENCE_ALLOWED_TYPES,
    EvidenceAccessAction,
    EvidenceCategory,
    EvidenceStatus,
)
from backend.app.services.audit import AuditService
from backend.app.services.evidence import (
    ACCESS_DENIED,
    ACCESS_SUCCEEDED,
    EvidenceError,
    EvidenceRejectedError,
    EvidenceService,
)

logger = logging.getLogger(__name__)
router = APIRouter()
settings = get_settings()


class EvidenceResponse(BaseModel):
    id: str
    case_id: str
    uploaded_by: str
    evidence_number: str
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str
    status: str
    custody_status: str
    category: str
    source_device: Optional[str] = None
    collected_at: Optional[str] = None
    sealed_at: Optional[str] = None
    av_status: Optional[str] = None
    av_scanned_at: Optional[str] = None
    analysis: Optional[dict] = None
    created_at: str


class AccessRecordResponse(BaseModel):
    id: str
    evidence_id: str
    user_id: str
    action: str
    result: str
    reason: Optional[str] = None
    ip_address: Optional[str] = None
    request_id: Optional[str] = None
    accessed_at: str


class CustodyRecordResponse(BaseModel):
    id: str
    evidence_id: str
    custody_number: int
    from_user_id: Optional[str] = None
    to_user_id: str
    transferred_at: str
    received_at: Optional[str] = None
    reason: Optional[str] = None


class TransferRequest(BaseModel):
    to_user_id: uuid.UUID
    reason: Optional[str] = Field(None, max_length=300)


class ConfirmTransferRequest(BaseModel):
    custody_id: uuid.UUID


class SealRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=300)


def _to_response(evidence) -> EvidenceResponse:
    return EvidenceResponse(
        id=str(evidence.id),
        case_id=str(evidence.case_id),
        uploaded_by=str(evidence.uploaded_by),
        evidence_number=evidence.evidence_number,
        original_filename=evidence.original_filename,
        content_type=evidence.content_type,
        size_bytes=evidence.size_bytes,
        sha256=evidence.sha256,
        status=evidence.status.value,
        custody_status=evidence.custody_status.value,
        category=evidence.category.value,
        source_device=evidence.source_device,
        collected_at=evidence.collected_at.isoformat() if evidence.collected_at else None,
        sealed_at=evidence.sealed_at.isoformat() if evidence.sealed_at else None,
        av_status=evidence.av_status,
        av_scanned_at=evidence.av_scanned_at.isoformat() if evidence.av_scanned_at else None,
        analysis=evidence.analysis,
        created_at=evidence.created_at.isoformat(),
    )


def _access_to_response(row) -> AccessRecordResponse:
    return AccessRecordResponse(
        id=str(row.id),
        evidence_id=str(row.evidence_id),
        user_id=str(row.user_id),
        action=row.action.value,
        result=row.result,
        reason=row.reason,
        ip_address=row.ip_address,
        request_id=row.request_id,
        accessed_at=row.accessed_at.isoformat(),
    )


def _custody_to_response(row) -> CustodyRecordResponse:
    return CustodyRecordResponse(
        id=str(row.id),
        evidence_id=str(row.evidence_id),
        custody_number=row.custody_number,
        from_user_id=str(row.from_user_id) if row.from_user_id else None,
        to_user_id=str(row.to_user_id),
        transferred_at=row.transferred_at.isoformat(),
        received_at=row.received_at.isoformat() if row.received_at else None,
        reason=row.reason,
    )


def _handle_evidence_error(exc: EvidenceError):
    if "not found" in str(exc):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if "limit" in str(exc):
        return HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        )
    if isinstance(exc, EvidenceRejectedError):
        return HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        )
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


def _client_ip(request: Request) -> Optional[str]:
    return request.client.host if request.client else None


@router.post(
    "/",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload evidence to a case",
)
@limiter.limit(rate_limit("OFFICER_RATE_LIMIT"))
async def upload_evidence(
    request: Request,
    case_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
    category: EvidenceCategory = Form(EvidenceCategory.OTHER),
    source_device: Optional[str] = Form(None, max_length=200),
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    if file.content_type and file.content_type not in EVIDENCE_ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"File type '{file.content_type}' not allowed",
        )
    if file.size and file.size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit",
        )

    content = await file.read()
    service = EvidenceService(db)
    try:
        evidence = await service.upload(
            case_id,
            current,
            original_filename=file.filename or "unnamed",
            content_type=file.content_type or "application/octet-stream",
            content=content,
            category=category,
            source_device=source_device,
        )
        await service.record_access(
            evidence,
            current,
            EvidenceAccessAction.VIEW,
            result=ACCESS_SUCCEEDED,
            ip_address=_client_ip(request),
        )
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    await AuditService(db).record(
        action="evidence.upload",
        resource_type="evidence",
        resource_id=str(evidence.id),
        actor=current,
        after={"evidence_number": evidence.evidence_number, "sha256": evidence.sha256, "size_bytes": evidence.size_bytes},
        ip_address=_client_ip(request),
    )
    await db.commit()

    logger.info(
        "Evidence %s (%s) uploaded to case %s by %s",
        evidence.evidence_number,
        evidence.id,
        case_id,
        current.get("sub"),
    )
    return _to_response(evidence)


@router.get(
    "/",
    response_model=list[EvidenceResponse],
    summary="List evidence for a case",
)
async def list_evidence(
    request: Request,
    case_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        items = await service.list_evidence(case_id, current)
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    return [_to_response(e) for e in items]


@router.get(
    "/{evidence_id}",
    response_model=EvidenceResponse,
    summary="Get evidence metadata (scope enforced, access recorded)",
)
async def get_evidence(
    request: Request,
    evidence_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        evidence = await service.get_evidence(evidence_id, current)
        await service.record_access(
            evidence,
            current,
            EvidenceAccessAction.VIEW,
            ip_address=_client_ip(request),
        )
        await db.commit()
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    return _to_response(evidence)


@router.get(
    "/{evidence_id}/download",
    summary="Download evidence file (integrity re-verified, access recorded)",
)
async def download_evidence(
    request: Request,
    evidence_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        evidence = await service.get_evidence(evidence_id, current)
        if not await service.verify_integrity(evidence):
            await service.record_access(
                evidence,
                current,
                EvidenceAccessAction.DENIED,
                result=ACCESS_DENIED,
                reason="integrity check failed (sha256 mismatch)",
                ip_address=_client_ip(request),
            )
            await AuditService(db).record(
                action="evidence.download_denied",
                resource_type="evidence",
                resource_id=str(evidence_id),
                actor=current,
                before={"sha256": evidence.sha256},
                ip_address=_client_ip(request),
            )
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Evidence integrity check failed; file quarantined from download",
            )
        path = await service.file_path(evidence)
        await service.record_access(
            evidence,
            current,
            EvidenceAccessAction.DOWNLOAD,
            ip_address=_client_ip(request),
        )
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)

    logger.info("Evidence %s downloaded by %s", evidence_id, current.get("sub"))
    await AuditService(db).record(
        action="evidence.download",
        resource_type="evidence",
        resource_id=str(evidence_id),
        actor=current,
        after={"filename": evidence.original_filename},
        ip_address=_client_ip(request),
    )
    await db.commit()
    return FileResponse(
        path,
        media_type=evidence.content_type,
        filename=evidence.original_filename,
    )


@router.post(
    "/{evidence_id}/analyze",
    response_model=EvidenceResponse,
    summary="Run IOC extraction on evidence (access recorded)",
)
async def analyze_evidence(
    request: Request,
    evidence_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        evidence = await service.analyze(evidence_id, current)
        await service.record_access(
            evidence,
            current,
            EvidenceAccessAction.ANALYZE,
            ip_address=_client_ip(request),
        )
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    await AuditService(db).record(
        action="evidence.analyze",
        resource_type="evidence",
        resource_id=str(evidence_id),
        actor=current,
        after={"status": evidence.status.value},
        ip_address=_client_ip(request),
    )
    await db.commit()

    logger.info("Evidence %s analyzed by %s", evidence_id, current.get("sub"))
    return _to_response(evidence)


@router.post(
    "/{evidence_id}/transfer",
    response_model=CustodyRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Initiate a custody transfer (recipient must confirm)",
)
async def transfer_evidence(
    request: Request,
    evidence_id: uuid.UUID,
    payload: TransferRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        record = await service.initiate_transfer(
            evidence_id, current, payload.to_user_id, payload.reason
        )
        evidence = await service.get_evidence(evidence_id, current)
        await service.record_access(
            evidence,
            current,
            EvidenceAccessAction.EXPORT,
            reason=payload.reason,
            ip_address=_client_ip(request),
        )
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    await AuditService(db).record(
        action="evidence.custody_transfer",
        resource_type="evidence",
        resource_id=str(evidence_id),
        actor=current,
        after={"custody_id": str(record.id), "to_user_id": str(payload.to_user_id)},
        ip_address=_client_ip(request),
    )
    await db.commit()
    return _custody_to_response(record)


@router.post(
    "/{evidence_id}/transfer/confirm",
    response_model=CustodyRecordResponse,
    summary="Confirm a custody transfer (recipient only)",
)
async def confirm_transfer(
    request: Request,
    evidence_id: uuid.UUID,
    payload: ConfirmTransferRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        record = await service.confirm_transfer(evidence_id, current, payload.custody_id)
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    await AuditService(db).record(
        action="evidence.custody_confirm",
        resource_type="evidence",
        resource_id=str(evidence_id),
        actor=current,
        after={"custody_id": str(record.id)},
        ip_address=_client_ip(request),
    )
    await db.commit()
    return _custody_to_response(record)


@router.post(
    "/{evidence_id}/seal",
    response_model=EvidenceResponse,
    summary="Seal evidence (immutable; blocks further transfers)",
)
async def seal_evidence(
    request: Request,
    evidence_id: uuid.UUID,
    payload: SealRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        evidence = await service.seal(evidence_id, current, payload.reason)
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    await AuditService(db).record(
        action="evidence.seal",
        resource_type="evidence",
        resource_id=str(evidence_id),
        actor=current,
        after={"custody_status": evidence.custody_status.value},
        ip_address=_client_ip(request),
    )
    await db.commit()
    return _to_response(evidence)


@router.get(
    "/{evidence_id}/access",
    response_model=list[AccessRecordResponse],
    summary="Evidence access history (scope enforced)",
)
async def access_history(
    evidence_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        rows = await service.list_access(evidence_id, current)
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    return [_access_to_response(r) for r in rows]


@router.get(
    "/{evidence_id}/custody",
    response_model=list[CustodyRecordResponse],
    summary="Evidence chain of custody (scope enforced)",
)
async def custody_history(
    evidence_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = EvidenceService(db)
    try:
        rows = await service.list_custody(evidence_id, current)
    except EvidenceError as exc:
        raise _handle_evidence_error(exc)
    return [_custody_to_response(r) for r in rows]