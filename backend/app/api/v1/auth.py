import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_authenticated
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.models.enums import UserRole
from backend.app.services.audit import AuditService, client_ip
from backend.app.services.auth import AuthError, AuthService

logger = logging.getLogger(__name__)
router = APIRouter()


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=200)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=20, max_length=500)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    designation: Optional[str] = None
    phone: Optional[str] = None
    mfa_enabled: bool = False


class LoginResponse(BaseModel):
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: Optional[int] = None
    mfa_required: bool = False
    mfa_token: Optional[str] = None
    # Included so first-party clients (Streamlit API mode) can read the
    # authenticated user's role without a second round-trip.
    user: Optional[UserResponse] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class LogoutRequest(BaseModel):
    refresh_token: str = Field(..., min_length=20, max_length=500)


class MfaEnrollRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=200)


class MfaCodeRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class MfaVerifyRequest(BaseModel):
    mfa_token: str = Field(..., min_length=20, max_length=500)
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


def _client_context(request: Request) -> tuple[Optional[str], Optional[str]]:
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent") if request.headers else None
    return ip, (user_agent[:300] if user_agent else None)


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Authenticate and receive access + refresh tokens (or an MFA challenge)",
)
@limiter.limit(rate_limit("AUTH_RATE_LIMIT"))
async def login(
    request: Request,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    ip, user_agent = _client_context(request)
    result = await service.authenticate(
        payload.email, payload.password, ip_address=ip, user_agent=user_agent
    )

    if result["status"] != "ok":
        await AuditService(db).record(
            action="auth.login_failed",
            resource_type="user",
            resource_id=payload.email,
            before={"email": payload.email, "reason": result["status"]},
            ip_address=client_ip(request),
        )
        await db.commit()  # persist lockout counters / login history / audit
        logger.warning("Failed login attempt for %s (%s)", payload.email, result["status"])
        if result["status"] == "locked":
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account temporarily locked due to repeated failed attempts",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    user = result["user"]
    if result["mfa_required"]:
        mfa_token = service.create_mfa_token(user)
        await AuditService(db).record(
            action="auth.login_mfa_challenge",
            resource_type="user",
            resource_id=str(user.id),
            actor={"sub": str(user.id), "role": user.role.value},
            ip_address=ip,
        )
        await db.commit()
        return LoginResponse(mfa_required=True, mfa_token=mfa_token)

    tokens = await service.create_token_pair(user, ip_address=ip, user_agent=user_agent)
    await AuditService(db).record(
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        actor={"sub": str(user.id), "role": user.role.value},
        after={"email": user.email},
        ip_address=ip,
    )
    await db.commit()

    logger.info("Login successful: %s (%s)", user.email, user.role.value)
    return LoginResponse(
        **tokens,
        user=UserResponse(
            id=str(user.id),
            email=user.email,
            full_name=user.full_name,
            role=user.role.value,
            is_active=user.is_active,
            designation=user.designation,
            phone=user.phone,
            mfa_enabled=False,
        ),
    )


@router.post(
    "/mfa/verify",
    response_model=TokenResponse,
    summary="Complete MFA challenge and receive token pair",
)
@limiter.limit(rate_limit("AUTH_RATE_LIMIT"))
async def mfa_verify(
    request: Request,
    payload: MfaVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    from backend.app.core.security import decode_access_token

    claims = decode_access_token(payload.mfa_token)
    if not claims or claims.get("scope") != "mfa":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA token")
    try:
        user_id = uuid.UUID(claims["sub"])
    except (ValueError, TypeError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA token")

    service = AuthService(db)
    user = await service.get_user_by_id(user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    try:
        await service.verify_mfa_code(user_id, payload.code)
    except AuthError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA code")

    ip, user_agent = _client_context(request)
    tokens = await service.create_token_pair(user, ip_address=ip, user_agent=user_agent)
    await AuditService(db).record(
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        actor={"sub": str(user.id), "role": user.role.value},
        after={"email": user.email, "mfa": True},
        ip_address=ip,
    )
    await db.commit()
    return tokens


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate a refresh token for a new token pair",
)
@limiter.limit(rate_limit("AUTH_RATE_LIMIT"))
async def refresh(
    request: Request,
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    ip, user_agent = _client_context(request)
    try:
        tokens = await service.refresh(payload.refresh_token, ip_address=ip, user_agent=user_agent)
    except AuthError as exc:
        await db.commit()  # persist security events (e.g. refresh_reuse) before raising
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        )
    await AuditService(db).record(
        action="auth.refresh",
        resource_type="session",
        actor={"sub": tokens.get("sub") or "", "role": tokens.get("role")},
        ip_address=ip,
    )
    await db.commit()

    logger.info("Refresh token rotated")
    return tokens


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke a refresh token",
)
@limiter.limit(rate_limit("AUTH_RATE_LIMIT"))
async def logout(
    request: Request,
    payload: LogoutRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    await service.logout(payload.refresh_token)
    await AuditService(db).record(
        action="auth.logout",
        resource_type="session",
        ip_address=client_ip(request),
    )
    await db.commit()
    return None


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the currently authenticated user",
)
async def me(
    current: dict = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    try:
        user = await service.get_user_by_id(uuid.UUID(current["sub"]))
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    mfa = await service.get_mfa_state(user.id)
    return UserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        is_active=user.is_active,
        designation=user.designation,
        phone=user.phone,
        mfa_enabled=mfa["enabled"],
    )


@router.post(
    "/mfa/enroll",
    summary="Generate a TOTP secret for the current user (requires password)",
)
async def mfa_enroll(
    request: Request,
    payload: MfaEnrollRequest,
    current: dict = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    try:
        user_id = uuid.UUID(current["sub"])
        result = await service.enroll_mfa(user_id, payload.password)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except AuthError as exc:
        if "already" in str(exc):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    await AuditService(db).record(
        action="auth.mfa_enroll",
        resource_type="user",
        resource_id=str(user_id),
        actor=current,
        ip_address=client_ip(request),
    )
    await db.commit()
    return result


@router.post(
    "/mfa/confirm",
    summary="Confirm TOTP enrollment and activate MFA",
)
async def mfa_confirm(
    request: Request,
    payload: MfaCodeRequest,
    current: dict = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    try:
        user_id = uuid.UUID(current["sub"])
        await service.confirm_mfa(user_id, payload.code)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    await AuditService(db).record(
        action="auth.mfa_confirm",
        resource_type="user",
        resource_id=str(user_id),
        actor=current,
        ip_address=client_ip(request),
    )
    await db.commit()
    return {"enabled": True}


@router.post(
    "/mfa/disable",
    summary="Disable MFA for the current user (requires TOTP code)",
)
async def mfa_disable(
    request: Request,
    payload: MfaCodeRequest,
    current: dict = Depends(require_authenticated),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    try:
        user_id = uuid.UUID(current["sub"])
        await service.disable_mfa(user_id, payload.code)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    await AuditService(db).record(
        action="auth.mfa_disable",
        resource_type="user",
        resource_id=str(user_id),
        actor=current,
        ip_address=client_ip(request),
    )
    await db.commit()
    return {"enabled": False}