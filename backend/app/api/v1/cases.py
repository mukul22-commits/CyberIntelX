import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_officer_role, require_permission
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.models.enums import CasePriority, CaseStatus, ComplaintCategory, UserRole
from backend.app.services.audit import AuditService, client_ip
from backend.app.services.auth import AuthService
from backend.app.services.cases import CaseError, CaseService

logger = logging.getLogger(__name__)
router = APIRouter()


class CaseCreateRequest(BaseModel):
    title: str = Field(..., min_length=5, max_length=300)
    description: str = Field(..., min_length=20, max_length=10000)
    category: ComplaintCategory
    priority: CasePriority = CasePriority.MEDIUM
    source_complaint_id: Optional[uuid.UUID] = None
    auto_assign: bool = True


class AssignRequest(BaseModel):
    officer_id: Optional[uuid.UUID] = None
    reason: Optional[str] = Field(None, max_length=200)


class NoteCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)
    is_internal: bool = True


class StatusChangeRequest(BaseModel):
    status: CaseStatus
    note: Optional[str] = Field(None, max_length=2000)


class CaseResponse(BaseModel):
    id: str
    case_number: str
    title: str
    category: str
    priority: str
    status: str
    assigned_officer_id: Optional[str] = None
    source_complaint_id: Optional[str] = None
    created_at: str
    updated_at: str


class CaseDetailResponse(CaseResponse):
    description: str
    status_changed_at: str


class NoteResponse(BaseModel):
    id: str
    content: str
    is_internal: bool
    author_id: str
    created_at: str


class TimelineEventResponse(BaseModel):
    kind: str
    created_at: str
    actor: str
    old_status: Optional[str] = None
    new_status: Optional[str] = None
    note: Optional[str] = None
    is_internal: Optional[bool] = None


def _to_summary(case) -> CaseResponse:
    return CaseResponse(
        id=str(case.id),
        case_number=case.case_number,
        title=case.title,
        category=case.category.value,
        priority=case.priority.value,
        status=case.status.value,
        assigned_officer_id=str(case.assigned_officer_id) if case.assigned_officer_id else None,
        source_complaint_id=str(case.source_complaint_id) if case.source_complaint_id else None,
        created_at=case.created_at.isoformat(),
        updated_at=case.updated_at.isoformat(),
    )


def _to_detail(case) -> CaseDetailResponse:
    return CaseDetailResponse(
        **_to_summary(case).model_dump(),
        description=case.description,
        status_changed_at=case.status_changed_at.isoformat(),
    )


def _handle_case_error(exc: CaseError):
    if "not found" in str(exc):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if "transition" in str(exc):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post(
    "/",
    response_model=CaseDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a case (officer/admin)",
    dependencies=[Depends(require_permission("cases", "create"))],
)
@limiter.limit(rate_limit("OFFICER_RATE_LIMIT"))
async def create_case(
    request: Request,
    payload: CaseCreateRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CaseService(db)
    try:
        case = await service.create_case(
            title=payload.title,
            description=payload.description,
            category=payload.category,
            created_by=uuid.UUID(current["sub"]),
            priority=payload.priority,
            source_complaint_id=payload.source_complaint_id,
            auto_assign=payload.auto_assign,
        )
    except CaseError as exc:
        raise _handle_case_error(exc)
    await AuditService(db).record(
        action="case.create",
        resource_type="case",
        resource_id=str(case.id),
        actor=current,
        after={"case_number": case.case_number, "category": case.category.value, "priority": case.priority.value},
        ip_address=client_ip(request),
    )
    await db.commit()

    logger.info("Case created: %s by %s", case.case_number, current.get("sub"))
    return _to_detail(case)


@router.get(
    "/",
    response_model=list[CaseResponse],
    summary="List cases (officer sees own, admin sees all)",
)
async def list_cases(
    current: dict = Depends(require_officer_role),
    status_filter: Optional[CaseStatus] = Query(None, alias="status"),
    priority: Optional[CasePriority] = None,
    category: Optional[ComplaintCategory] = None,
    assigned_to_me: bool = False,
    db: AsyncSession = Depends(get_db),
):
    service = CaseService(db)
    cases = await service.list_cases(
        current,
        status=status_filter,
        priority=priority,
        category=category,
        assigned_to_me=assigned_to_me,
    )
    return [_to_summary(c) for c in cases]


# ---------------------------------------------------------------------------
# Officers listing for case assignment (must be before /{case_id})
# ---------------------------------------------------------------------------

class OfficerSummary(BaseModel):
    id: str
    full_name: str
    email: str
    role: str
    designation: Optional[str] = None


_OFFICER_ROLES = {UserRole.OFFICER, UserRole.INVESTIGATOR, UserRole.ANALYST, UserRole.SUPERVISOR}


@router.get(
    "/officers",
    response_model=list[OfficerSummary],
    summary="List active officers available for case assignment",
)
async def list_officers(
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    users = await service.list_users(active_only=True)
    return [
        OfficerSummary(
            id=str(u.id),
            full_name=u.full_name,
            email=u.email,
            role=u.role.value,
            designation=u.designation,
        )
        for u in users
        if u.role in _OFFICER_ROLES
    ]


@router.get(
    "/{case_id}",
    response_model=CaseDetailResponse,
    summary="Get a case (scope enforced)",
)
async def get_case(
    case_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CaseService(db)
    try:
        case = await service.get_case_for_user(case_id, current)
    except CaseError as exc:
        raise _handle_case_error(exc)
    return _to_detail(case)


@router.post(
    "/{case_id}/assign",
    response_model=CaseDetailResponse,
    summary="Assign an officer to a case (manual by admin, auto by anyone)",
)
async def assign_officer(
    case_id: uuid.UUID,
    payload: AssignRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CaseService(db)
    try:
        case = await service.get_case_for_user(case_id, current)
        if payload.officer_id is not None:
            if current.get("role") not in {"admin", "supervisor", "system_auditor"}:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Manual assignment requires admin or supervisor role",
                )
            await service.assign_officer(
                case.id,
                payload.officer_id,
                uuid.UUID(current["sub"]),
                reason=payload.reason,
            )
        else:
            officer = await service.recommend_officer(case.category)
            if not officer:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="No active officers available for assignment",
                )
            await service.assign_officer(
                case.id,
                officer.id,
                uuid.UUID(current["sub"]),
                reason="auto-assign requested",
            )
    except CaseError as exc:
        raise _handle_case_error(exc)
    await db.commit()

    logger.info("Case %s assigned by %s", case_id, current.get("sub"))
    return _to_detail(case)


@router.post(
    "/{case_id}/notes",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a note to a case",
)
async def add_note(
    case_id: uuid.UUID,
    payload: NoteCreateRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CaseService(db)
    try:
        note = await service.add_note(
            case_id,
            current,
            content=payload.content,
            is_internal=payload.is_internal,
        )
    except CaseError as exc:
        raise _handle_case_error(exc)
    await db.commit()

    return NoteResponse(
        id=str(note.id),
        content=note.content,
        is_internal=note.is_internal,
        author_id=str(note.author_id),
        created_at=note.created_at.isoformat(),
    )


@router.get(
    "/{case_id}/notes",
    response_model=list[NoteResponse],
    summary="List notes on a case",
)
async def list_notes(
    case_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CaseService(db)
    try:
        notes = await service.list_notes(case_id, current)
    except CaseError as exc:
        raise _handle_case_error(exc)
    return [
        NoteResponse(
            id=str(n.id),
            content=n.content,
            is_internal=n.is_internal,
            author_id=str(n.author_id),
            created_at=n.created_at.isoformat(),
        )
        for n in notes
    ]


@router.post(
    "/{case_id}/status",
    response_model=CaseDetailResponse,
    summary="Transition a case status (validated)",
    dependencies=[Depends(require_permission("cases", "update"))],
)
async def change_status(
    request: Request,
    case_id: uuid.UUID,
    payload: StatusChangeRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CaseService(db)
    try:
        before = await service.get_case_for_user(case_id, current)
        case = await service.transition_status(
            case_id,
            payload.status,
            current,
            note=payload.note,
        )
    except CaseError as exc:
        raise _handle_case_error(exc)
    await AuditService(db).record(
        action="case.status_change",
        resource_type="case",
        resource_id=str(case_id),
        actor=current,
        before={"status": before.status.value},
        after={"status": payload.status.value, "note": payload.note},
        ip_address=client_ip(request),
    )
    await db.commit()

    logger.info("Case %s -> %s by %s", case_id, payload.status.value, current.get("sub"))
    return _to_detail(case)


@router.get(
    "/{case_id}/timeline",
    response_model=list[TimelineEventResponse],
    summary="Get the full case timeline (status changes + notes)",
)
async def get_timeline(
    case_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = CaseService(db)
    try:
        events = await service.timeline(case_id, current)
    except CaseError as exc:
        raise _handle_case_error(exc)
    return [
        TimelineEventResponse(
            kind=e["kind"],
            created_at=e["created_at"].isoformat(),
            actor=e["actor"],
            old_status=e.get("old_status"),
            new_status=e.get("new_status"),
            note=e.get("note"),
            is_internal=e.get("is_internal"),
        )
        for e in events
]