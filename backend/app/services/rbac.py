"""RBAC service — permission checking backed by database tables.

Usage:
    from backend.app.services.rbac import RBACService
    svc = RBACService(db)
    await svc.has_permission(user_id, "cases", "create")
    await svc.require_permission(user_id, "iocs", "delete")
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.db.models.rbac import (
    RBACPermission,
    RBACRole,
    RBACRolePermission,
    RBACUserRole,
)

LOG = logging.getLogger(__name__)


class RBACService:
    """Permission checker backed by rbac_* tables."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def has_permission(
        self, user_id, resource: str, action: str
    ) -> bool:
        """Check if user has a specific permission (fast path via join)."""
        stmt = (
            select(RBACPermission.id)
            .join(RBACRolePermission, RBACRolePermission.permission_id == RBACPermission.id)
            .join(RBACUserRole, RBACUserRole.role_id == RBACRolePermission.role_id)
            .where(
                RBACUserRole.user_id == user_id,
                RBACPermission.resource == resource,
                RBACPermission.action == action,
            )
            .limit(1)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def has_any_permission(self, user_id, permissions: list[tuple[str, str]]) -> bool:
        """Check if user has ANY of the given (resource, action) pairs."""
        if not permissions:
            return True
        stmt = (
            select(RBACPermission.id)
            .join(RBACRolePermission, RBACRolePermission.permission_id == RBACPermission.id)
            .join(RBACUserRole, RBACUserRole.role_id == RBACRolePermission.role_id)
            .where(
                RBACUserRole.user_id == user_id,
                *[RBACPermission.resource.resolved_name == r  # type: ignore[union-attr]
                  for r, _ in permissions],
            )
            .limit(1)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def get_user_permissions(self, user_id) -> set[tuple[str, str]]:
        """Return all (resource, action) pairs for a user."""
        stmt = (
            select(RBACPermission.resource, RBACPermission.action)
            .join(RBACRolePermission, RBACRolePermission.permission_id == RBACPermission.id)
            .join(RBACUserRole, RBACUserRole.role_id == RBACRolePermission.role_id)
            .where(RBACUserRole.user_id == user_id)
        )
        result = await self.db.execute(stmt)
        return {(row[0], row[1]) for row in result.all()}

    async def require_permission(self, user_id, resource: str, action: str) -> None:
        """Raise 403 if user lacks the permission."""
        if not await self.has_permission(user_id, resource, action):
            LOG.warning(
                "Permission denied: user=%s resource=%s action=%s",
                user_id, resource, action,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: {resource}:{action}",
            )

    async def assign_role(self, user_id, role_name: str) -> None:
        """Assign a role to a user (idempotent)."""
        role = await self._get_role(role_name)
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Role '{role_name}' not found",
            )
        existing = await self.db.execute(
            select(RBACUserRole).where(
                RBACUserRole.user_id == user_id,
                RBACUserRole.role_id == role.id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            return  # already assigned
        self.db.add(RBACUserRole(user_id=user_id, role_id=role.id))
        await self.db.commit()

    async def remove_role(self, user_id, role_name: str) -> None:
        """Remove a role from a user."""
        role = await self._get_role(role_name)
        if role is None:
            return
        result = await self.db.execute(
            select(RBACUserRole).where(
                RBACUserRole.user_id == user_id,
                RBACUserRole.role_id == role.id,
            )
        )
        ur = result.scalar_one_or_none()
        if ur:
            await self.db.delete(ur)
            await self.db.commit()

    async def _get_role(self, name: str) -> Optional[RBACRole]:
        result = await self.db.execute(
            select(RBACRole).where(RBACRole.name == name)
        )
        return result.scalar_one_or_none()
