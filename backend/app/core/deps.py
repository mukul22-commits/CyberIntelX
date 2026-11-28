import uuid
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import decode_access_token
from backend.app.db.models.users import User
from backend.app.db.session import get_db

security_scheme = HTTPBearer(auto_error=False)

PUBLIC_ROLES = {"public"}
OFFICER_ROLES = {"officer", "investigator", "analyst", "supervisor"}
ADMIN_ROLES = {"admin", "system_auditor"}


async def _validate_live_token(db: AsyncSession, payload: dict) -> None:
    """Reject stale/revoked tokens via the token_version claim."""
    if "ver" not in payload:
        return
    try:
        user_id = uuid.UUID(payload["sub"])
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active or user.token_version != payload["ver"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token revoked or user inactive",
        )


async def _authenticate(credentials: HTTPAuthorizationCredentials, db: AsyncSession) -> dict:
    """Decode + validate token, returning the JWT payload."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    await _validate_live_token(db, payload)
    return payload


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> Optional[dict]:
    if credentials is None:
        return None
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        return None
    return payload


async def require_public_role(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> dict:
    if credentials is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public endpoints must not carry auth tokens",
        )
    return {"role": "public", "sub": "anonymous"}


async def require_officer_role(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await _authenticate(credentials, db)
    role = payload.get("role", "")
    if role not in OFFICER_ROLES and role not in ADMIN_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Officer role required")
    return payload


async def require_authenticated(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await _authenticate(credentials, db)
    role = payload.get("role", "")
    if role not in OFFICER_ROLES and role not in ADMIN_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Authenticated role required")
    return payload


async def require_admin_role(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> dict:
    payload = await _authenticate(credentials, db)
    role = payload.get("role", "")
    if role not in ADMIN_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return payload


# ---------------------------------------------------------------------------
# RBAC-aware dependency factory
# ---------------------------------------------------------------------------

def require_permission(resource: str, action: str):
    """Return a FastAPI dependency that checks ``{resource}:{action}``.

    Enforcement uses the versioned role→permission matrix in
    ``backend/app/core/rbac_data.py``. The JWT role is trusted only after
    ``_validate_live_token`` has confirmed the token version, so role changes
    invalidate outstanding tokens.

    Usage in a router:
        @router.post("/", dependencies=[Depends(require_permission("cases", "create"))])
        async def create_case(...):
    """
    from backend.app.core.rbac_data import role_has_permission

    async def _dep(
        credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
        db: AsyncSession = Depends(get_db),
    ) -> dict:
        payload = await _authenticate(credentials, db)
        role = payload.get("role", "")
        if not role_has_permission(role, resource, action):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: {resource}:{action}",
            )
        return payload

    return _dep