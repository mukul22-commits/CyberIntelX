import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_admin_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.models.enums import UserRole
from backend.app.services.audit import AuditService, client_ip
from backend.app.services.auth import AuthError, AuthService

logger = logging.getLogger(__name__)
router = APIRouter()


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=200)
    password: str = Field(..., min_length=12, max_length=200)
    role: UserRole
    designation: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=200)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    designation: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)


class PasswordResetRequest(BaseModel):
    new_password: str = Field(..., min_length=12, max_length=200)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    designation: Optional[str] = None
    phone: Optional[str] = None
    created_at: str


def _to_response(user) -> UserResponse:
    return UserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        is_active=user.is_active,
        designation=user.designation,
        phone=user.phone,
        created_at=user.created_at.isoformat(),
    )


def _handle_auth_error(exc: AuthError, conflict_status: int = status.HTTP_409_CONFLICT):
    if "already exists" in str(exc):
        return HTTPException(status_code=conflict_status, detail=str(exc))
    if "not found" in str(exc):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get(
    "/users",
    response_model=list[UserResponse],
    summary="List users (admin)",
)
async def list_users(
    role: Optional[UserRole] = Query(None, description="Filter by role"),
    active_only: bool = Query(False, description="Only active users"),
    _: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    users = await service.list_users(role=role, active_only=active_only)
    return [_to_response(u) for u in users]


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user (admin)",
)
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def create_user(
    request: Request,
    payload: UserCreateRequest,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    try:
        user = await service.create_user(
            email=payload.email,
            full_name=payload.full_name,
            password=payload.password,
            role=payload.role,
            designation=payload.designation,
            phone=payload.phone,
        )
    except AuthError as exc:
        raise _handle_auth_error(exc)
    await AuditService(db).record(
        action="user.create",
        resource_type="user",
        resource_id=str(user.id),
        actor=current,
        after={"email": user.email, "role": user.role.value},
        ip_address=client_ip(request),
    )
    await db.commit()

    logger.info("Admin %s created user %s (%s)", current.get("sub"), user.email, user.role.value)
    return _to_response(user)


@router.get(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="Get a user (admin)",
)
async def get_user(
    user_id: uuid.UUID,
    _: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    user = await service.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return _to_response(user)


@router.put(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="Update a user (admin)",
)
async def update_user(
    request: Request,
    user_id: uuid.UUID,
    payload: UserUpdateRequest,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    target = await service.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if str(target.id) == current.get("sub"):
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own account",
            )
        if payload.role is not None and payload.role != target.role:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot change your own role",
            )

    user = await service.update_user(
        user_id,
        full_name=payload.full_name,
        role=payload.role,
        is_active=payload.is_active,
        designation=payload.designation,
        phone=payload.phone,
    )
    await AuditService(db).record(
        action="user.update",
        resource_type="user",
        resource_id=str(user_id),
        actor=current,
        after={
            "full_name": user.full_name,
            "role": user.role.value,
            "is_active": user.is_active,
        },
        ip_address=client_ip(request),
    )
    await db.commit()

    logger.info("Admin %s updated user %s", current.get("sub"), user.email)
    return _to_response(user)


@router.post(
    "/users/{user_id}/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Reset a user's password (admin)",
)
async def reset_password(
    request: Request,
    user_id: uuid.UUID,
    payload: PasswordResetRequest,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    try:
        await service.reset_password(user_id, payload.new_password)
    except AuthError as exc:
        raise _handle_auth_error(exc)
    await AuditService(db).record(
        action="user.reset_password",
        resource_type="user",
        resource_id=str(user_id),
        actor=current,
        ip_address=client_ip(request),
    )
    await db.commit()

    logger.info("Admin %s reset password for user %s", current.get("sub"), user_id)