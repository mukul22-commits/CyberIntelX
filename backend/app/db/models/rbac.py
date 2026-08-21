"""RBAC models — roles, permissions, role-permission mapping, user-role mapping.

Replaces the coarse role-set membership in deps.py with a fine-grained
permission system. Default role/permission seeds are applied by migration 015.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import relationship

from backend.app.db.session import Base
from backend.app.db.types import UUID


class RBACRole(Base):
    __tablename__ = "rbac_roles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(String(255), nullable=True)
    is_system = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    permissions = relationship("RBACPermission", secondary="rbac_role_permissions", back_populates="roles")
    user_roles = relationship("RBACUserRole", back_populates="role")


class RBACPermission(Base):
    __tablename__ = "rbac_permissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    resource = Column(String(50), nullable=False)
    action = Column(String(50), nullable=False)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_rbac_permissions_resource_action", "resource", "action", unique=True),
    )

    roles = relationship("RBACRole", secondary="rbac_role_permissions", back_populates="permissions")


class RBACRolePermission(Base):
    __tablename__ = "rbac_role_permissions"

    role_id = Column(UUID(as_uuid=True), ForeignKey("rbac_roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id = Column(UUID(as_uuid=True), ForeignKey("rbac_permissions.id", ondelete="CASCADE"), primary_key=True)


class RBACUserRole(Base):
    __tablename__ = "rbac_user_roles"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_id = Column(UUID(as_uuid=True), ForeignKey("rbac_roles.id", ondelete="CASCADE"), primary_key=True)
    assigned_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    role = relationship("RBACRole", back_populates="user_roles")
