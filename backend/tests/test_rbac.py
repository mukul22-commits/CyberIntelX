"""Tests for RBAC service — permission checking, role assignment, require_permission."""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.rbac_data import DEFAULT_PERMISSIONS, DEFAULT_ROLES, ROLE_DESCRIPTIONS
from backend.app.db.models.rbac import (
    RBACPermission,
    RBACRole,
    RBACRolePermission,
    RBACUserRole,
)
from backend.app.db.models.users import User
from backend.app.services.auth import AuthService
from backend.app.services.rbac import RBACService
from backend.app.models.enums import UserRole


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _seed_rbac(db: AsyncSession) -> None:
    """Seed default permissions + roles into the test DB."""
    perm_map: dict[tuple[str, str], RBACPermission] = {}
    for resource, action, desc in DEFAULT_PERMISSIONS:
        p = RBACPermission(resource=resource, action=action, description=desc)
        db.add(p)
        perm_map[(resource, action)] = p
    await db.flush()

    for role_name, perms in DEFAULT_ROLES.items():
        r = RBACRole(
            name=role_name,
            description=ROLE_DESCRIPTIONS.get(role_name),
            is_system=True,
        )
        db.add(r)
        await db.flush()
        if role_name == "admin":
            # admin gets ALL permissions
            for p in perm_map.values():
                db.add(RBACRolePermission(role_id=r.id, permission_id=p.id))
        else:
            for resource, action in perms:
                if (resource, action) in perm_map:
                    db.add(RBACRolePermission(role_id=r.id, permission_id=perm_map[(resource, action)].id))
    await db.commit()


async def _create_officer(db: AsyncSession, email: str = "rbac@test.com") -> User:
    svc = AuthService(db)
    user = await svc.create_user(
        email=email, full_name="RBAC Test", password="StrongPass123!", role=UserRole.OFFICER,
    )
    await db.commit()
    return user


# ---------------------------------------------------------------------------
# Permission model tests
# ---------------------------------------------------------------------------

class TestRBACModels:
    @pytest.mark.asyncio
    async def test_seed_and_query(self, db_session: AsyncSession):
        await _seed_rbac(db_session)

        roles = (await db_session.execute(select(RBACRole))).scalars().all()
        assert len(roles) == 6

        perms = (await db_session.execute(select(RBACPermission))).scalars().all()
        assert len(perms) == len(DEFAULT_PERMISSIONS)

    @pytest.mark.asyncio
    async def test_admin_has_all_permissions(self, db_session: AsyncSession):
        await _seed_rbac(db_session)
        admin_role = (await db_session.execute(
            select(RBACRole).where(RBACRole.name == "admin")
        )).scalar_one()
        role_perms = (await db_session.execute(
            select(RBACRolePermission).where(RBACRolePermission.role_id == admin_role.id)
        )).scalars().all()
        assert len(role_perms) == len(DEFAULT_PERMISSIONS)

    @pytest.mark.asyncio
    async def test_system_auditor_limited(self, db_session: AsyncSession):
        await _seed_rbac(db_session)
        sa_role = (await db_session.execute(
            select(RBACRole).where(RBACRole.name == "system_auditor")
        )).scalar_one()
        role_perms = (await db_session.execute(
            select(RBACRolePermission).where(RBACRolePermission.role_id == sa_role.id)
        )).scalars().all()
        # system_auditor should NOT have users:create or cases:create
        perm_ids = {rp.permission_id for rp in role_perms}
        all_perms = {p.id: p for p in (await db_session.execute(select(RBACPermission))).scalars().all()}
        forbidden = {(p.resource, p.action) for pid, p in all_perms.items() if pid in perm_ids}
        assert ("users", "create") not in forbidden
        assert ("cases", "create") not in forbidden
        assert ("audit_logs", "read") in forbidden
        assert ("audit_logs", "verify") in forbidden


# ---------------------------------------------------------------------------
# RBACService tests
# ---------------------------------------------------------------------------

class TestRBACService:
    @pytest.mark.asyncio
    async def test_has_permission_after_role_assign(self, db_session: AsyncSession):
        await _seed_rbac(db_session)
        user = await _create_officer(db_session)
        svc = RBACService(db_session)

        # Assign officer role
        await svc.assign_role(user.id, "officer")

        assert await svc.has_permission(user.id, "cases", "create")
        assert await svc.has_permission(user.id, "evidence", "upload")
        assert not await svc.has_permission(user.id, "users", "create")
        assert not await svc.has_permission(user.id, "system", "manage")

    @pytest.mark.asyncio
    async def test_require_permission_raises(self, db_session: AsyncSession):
        await _seed_rbac(db_session)
        user = await _create_officer(db_session)
        svc = RBACService(db_session)

        await svc.assign_role(user.id, "officer")

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            await svc.require_permission(user.id, "system", "manage")
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_get_user_permissions(self, db_session: AsyncSession):
        await _seed_rbac(db_session)
        user = await _create_officer(db_session)
        svc = RBACService(db_session)

        await svc.assign_role(user.id, "analyst")
        perms = await svc.get_user_permissions(user.id)
        assert ("cases", "read") in perms
        assert ("analytics", "read") in perms
        assert ("cases", "create") not in perms

    @pytest.mark.asyncio
    async def test_remove_role(self, db_session: AsyncSession):
        await _seed_rbac(db_session)
        user = await _create_officer(db_session)
        svc = RBACService(db_session)

        await svc.assign_role(user.id, "officer")
        assert await svc.has_permission(user.id, "cases", "create")

        await svc.remove_role(user.id, "officer")
        assert not await svc.has_permission(user.id, "cases", "create")

    @pytest.mark.asyncio
    async def test_multiple_roles(self, db_session: AsyncSession):
        await _seed_rbac(db_session)
        user = await _create_officer(db_session)
        svc = RBACService(db_session)

        await svc.assign_role(user.id, "officer")
        await svc.assign_role(user.id, "analyst")

        # officer + analyst: should have analyst:read + officer:create
        assert await svc.has_permission(user.id, "cases", "create")  # from officer
        assert await svc.has_permission(user.id, "analytics", "read")  # from analyst

    @pytest.mark.asyncio
    async def test_idempotent_assign(self, db_session: AsyncSession):
        await _seed_rbac(db_session)
        user = await _create_officer(db_session)
        svc = RBACService(db_session)

        await svc.assign_role(user.id, "officer")
        await svc.assign_role(user.id, "officer")  # no error

        user_roles = (await db_session.execute(
            select(RBACUserRole).where(RBACUserRole.user_id == user.id)
        )).scalars().all()
        assert len(user_roles) == 1
