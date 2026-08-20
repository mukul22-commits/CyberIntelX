import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.request_id import get_request_id
from backend.app.db.models.audit import AuditLog

logger = logging.getLogger(__name__)


class AuditError(Exception):
    pass


def client_ip(request) -> Optional[str]:
    if request is None or request.client is None:
        return None
    return request.client.host


def _canonical_ts(dt: datetime) -> str:
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.isoformat()


class AuditService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def record(
        self,
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        actor: Optional[dict] = None,
        before: Optional[dict] = None,
        after: Optional[dict] = None,
        result: Optional[str] = None,
        severity: Optional[str] = None,
        retention_expires_at: Optional[datetime] = None,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> AuditLog:
        chain_result = await self.db.execute(
            select(AuditLog).order_by(AuditLog.block_index.desc()).limit(1)
        )
        prev = chain_result.scalar_one_or_none()

        block_index = (prev.block_index + 1) if prev else 0
        prev_hash = prev.block_hash if prev else None
        created_at = datetime.now(timezone.utc)

        payload = {
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "before": before,
            "after": after,
            "ip": ip_address,
            "request_id": request_id or get_request_id(),
            "block_index": block_index,
            "created_at": _canonical_ts(created_at),
        }
        # Only include optional extensions when set, so pre-existing rows
        # (NULL columns) recompute to the identical hash (backward compatible).
        if result is not None:
            payload["result"] = result
        if severity is not None:
            payload["severity"] = severity
        if retention_expires_at is not None:
            payload["retention_expires_at"] = _canonical_ts(retention_expires_at)
        block_hash = self._compute_hash(prev_hash, payload)

        actor_id = None
        if actor and actor.get("sub"):
            try:
                actor_id = uuid.UUID(actor["sub"])
            except (ValueError, TypeError, AttributeError):
                actor_id = None

        entry = AuditLog(
            actor_id=actor_id,
            actor_role=actor.get("role") if actor else None,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id)[:100] if resource_id else None,
            before=before,
            after=after,
            result=result,
            severity=severity,
            retention_expires_at=retention_expires_at,
            ip_address=ip_address,
            request_id=request_id or get_request_id(),
            block_index=block_index,
            prev_block_hash=prev_hash,
            block_hash=block_hash,
            created_at=created_at,
        )
        self.db.add(entry)
        await self.db.flush()
        return entry

    async def list_logs(
        self,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        actor_id: Optional[uuid.UUID] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditLog]:
        stmt = select(AuditLog)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        if resource_type:
            stmt = stmt.where(AuditLog.resource_type == resource_type)
        if actor_id:
            stmt = stmt.where(AuditLog.actor_id == actor_id)
        stmt = stmt.order_by(AuditLog.block_index.desc()).limit(limit).offset(offset)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_log(self, log_id: uuid.UUID) -> AuditLog:
        result = await self.db.execute(select(AuditLog).where(AuditLog.id == log_id))
        entry = result.scalar_one_or_none()
        if not entry:
            raise AuditError("Audit log entry not found")
        return entry

    async def verify_chain(self) -> dict:
        result = await self.db.execute(select(AuditLog).order_by(AuditLog.block_index.asc()))
        rows = list(result.scalars().all())
        violations: list[dict] = []
        prev_hash: Optional[str] = None
        for index, entry in enumerate(rows):
            expected_prev = prev_hash
            if entry.block_index != index:
                violations.append(
                    {"block_index": entry.block_index, "reason": "out-of-sequence block index"}
                )
            if entry.prev_block_hash != expected_prev:
                violations.append(
                    {
                        "block_index": entry.block_index,
                        "reason": "previous hash mismatch",
                        "expected": expected_prev,
                        "found": entry.prev_block_hash,
                    }
                )
            payload = {
                "action": entry.action,
                "resource_type": entry.resource_type,
                "resource_id": entry.resource_id,
                "before": entry.before,
                "after": entry.after,
                "ip": entry.ip_address,
                "request_id": entry.request_id,
                "block_index": entry.block_index,
                "created_at": _canonical_ts(entry.created_at),
            }
            if entry.result is not None:
                payload["result"] = entry.result
            if entry.severity is not None:
                payload["severity"] = entry.severity
            if entry.retention_expires_at is not None:
                payload["retention_expires_at"] = _canonical_ts(entry.retention_expires_at)
            recomputed = self._compute_hash(expected_prev, payload)
            if recomputed != entry.block_hash:
                violations.append(
                    {
                        "block_index": entry.block_index,
                        "reason": "block hash mismatch (row content altered)",
                        "expected": recomputed,
                        "found": entry.block_hash,
                    }
                )
            prev_hash = entry.block_hash

        return {
            "total_entries": len(rows),
            "integrity_ok": len(violations) == 0,
            "violations": violations,
        }

    @staticmethod
    def _compute_hash(prev_hash: Optional[str], payload: dict) -> str:
        digest = hashlib.sha256()
        if prev_hash:
            digest.update(prev_hash.encode("utf-8"))
        digest.update(json.dumps(payload, sort_keys=True, default=str).encode("utf-8"))
        return digest.hexdigest()