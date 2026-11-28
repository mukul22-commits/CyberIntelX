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
from sqlalchemy import and_, or_, select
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

    async def _role_names(self, user_id) -> set[str]:
        stmt = (
            select(RBACRole.name)
            .join(RBACUserRole, RBACUserRole.role_id == RBACRole.id)
            .where(RBACUserRole.user_id == user_id)
        )
        result = await self.db.execute(stmt)
        return {row[0] for row in result.all()}

    async def has_permission(
        self, user_id, resource: str, action: str
    ) -> bool:
        """Check if user has a specific permission (fast path via join).

        The ``admin`` role is a documented wildcard that is not materialised as
        individual ``rbac_role_permissions`` rows, so it is resolved first.
        """
        if "admin" in await self._role_names(user_id):
            return True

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
        if "admin" in await self._role_names(user_id):
            return True

        conditions = [
            and_(RBACPermission.resource == resource, RBACPermission.action == action)
            for resource, action in permissions
        ]
        stmt = (
            select(RBACPermission.id)
            .join(RBACRolePermission, RBACRolePermission.permission_id == RBACPermission.id)
            .join(RBACUserRole, RBACUserRole.role_id == RBACRolePermission.role_id)
            .where(
                RBACUserRole.user_id == user_id,
                or_(*conditions),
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


async def seed_defaults(db: AsyncSession) -> dict:
    """Idempotently seed RBAC permissions, roles and user-role assignments.

    Migration 015 only creates the tables — this function materialises
    ``rbac_data.DEFAULT_PERMISSIONS`` / ``DEFAULT_ROLES`` so the permission
    system is usable in a freshly migrated database. Safe to run on every
    startup.
    """
    from backend.app.core.rbac_data import DEFAULT_PERMISSIONS, DEFAULT_ROLES, ROLE_DESCRIPTIONS

    existing = {
        (p.resource, p.action): p
        for p in (await db.execute(select(RBACPermission))).scalars().all()
    }
    for resource, action, description in DEFAULT_PERMISSIONS:
        if (resource, action) not in existing:
            perm = RBACPermission(resource=resource, action=action, description=description)
            db.add(perm)
            existing[(resource, action)] = perm
    await db.flush()

    roles = {
        r.name: r for r in (await db.execute(select(RBACRole))).scalars().all()
    }
    for role_name, permissions in DEFAULT_ROLES.items():
        role = roles.get(role_name)
        if role is None:
            role = RBACRole(
                name=role_name,
                description=ROLE_DESCRIPTIONS.get(role_name),
                is_system=True,
            )
            db.add(role)
            roles[role_name] = role
            await db.flush()

        if role_name == "admin":
            continue  # wildcard — no rows required

        assigned = {
            row[0]
            for row in (
                await db.execute(
                    select(RBACRolePermission.permission_id).where(
                        RBACRolePermission.role_id == role.id
                    )
                )
            ).all()
        }
        for resource, action in permissions:
            perm = existing.get((resource, action))
            if perm is not None and perm.id not in assigned:
                db.add(RBACRolePermission(role_id=role.id, permission_id=perm.id))

    await db.flush()

    # Mirror the coarse users.role column into rbac_user_roles so tokens can be
    # checked by the fine-grained layer.
    from backend.app.db.models.users import User

    users = (await db.execute(select(User))).scalars().all()
    linked = {
        (row[0], row[1])
        for row in (
            await db.execute(select(RBACUserRole.user_id, RBACUserRole.role_id))
        ).all()
    }
    for user in users:
        role = roles.get(user.role.value)
        if role is not None and (user.id, role.id) not in linked:
            db.add(RBACUserRole(user_id=user.id, role_id=role.id))

    await db.flush()
    return {"permissions": len(existing), "roles": len(roles), "users": len(users)}
