import hashlib
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.db.models.alerts import Alert, AlertHit, AlertRule
from backend.app.models.enums import AlertChannel, AlertStatus, IOCSeverity

logger = logging.getLogger(__name__)

_SEVERITY_ORDER = {
    IOCSeverity.LOW: 1,
    IOCSeverity.MEDIUM: 2,
    IOCSeverity.HIGH: 3,
    IOCSeverity.CRITICAL: 4,
}

TRIGGER_RE = re.compile(r"^(\w+)\s*(>=|>|=|<|<=)\s*([\w.-]+)$")


class AlertError(Exception):
    pass


class AlertBus:
    _handlers: dict[str, list[Callable[[AsyncSession, dict], Awaitable[None]]]] = {}

    @classmethod
    def register(cls, event_type: str, handler: Callable[[AsyncSession, dict], Awaitable[None]]) -> None:
        cls._handlers.setdefault(event_type, []).append(handler)

    @classmethod
    async def publish(cls, event_type: str, db: AsyncSession, payload: dict) -> None:
        for handler in cls._handlers.get(event_type, []):
            try:
                await handler(db, payload)
            except Exception:
                logger.exception("Alert handler failed for event %s", event_type)


class AlertService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_rule(
        self,
        name: str,
        trigger: str,
        severity: IOCSeverity = IOCSeverity.MEDIUM,
        description: Optional[str] = None,
        threshold: int = 1,
        window_minutes: int = 10,
        channels: Optional[list[AlertChannel]] = None,
        enabled: bool = True,
    ) -> AlertRule:
        result = await self.db.execute(select(AlertRule).where(AlertRule.name == name))
        rule = result.scalar_one_or_none()
        if rule:
            rule.trigger = trigger
            rule.severity = severity
            rule.description = description
            rule.threshold = threshold
            rule.window_minutes = window_minutes
            rule.channels = [c.value for c in channels] if channels else rule.channels
            rule.enabled = enabled
            return rule
        rule = AlertRule(
            name=name,
            description=description,
            severity=severity,
            trigger=trigger,
            threshold=threshold,
            window_minutes=window_minutes,
            channels=[c.value for c in channels] if channels else ["in_app"],
            enabled=enabled,
        )
        self.db.add(rule)
        await self.db.flush()
        return rule

    async def update_rule(self, rule_id: uuid.UUID, **fields) -> AlertRule:
        rule = await self.get_rule(rule_id)
        for key, value in fields.items():
            if key == "channels" and value is not None:
                value = [c.value for c in value]
            if value is not None:
                setattr(rule, key, value)
        return rule

    async def toggle_rule(self, rule_id: uuid.UUID, enabled: bool) -> AlertRule:
        rule = await self.get_rule(rule_id)
        rule.enabled = enabled
        return rule

    async def list_rules(self, enabled_only: bool = False) -> list[AlertRule]:
        stmt = select(AlertRule).order_by(AlertRule.created_at.desc())
        if enabled_only:
            stmt = stmt.where(AlertRule.enabled.is_(True))
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_rule(self, rule_id: uuid.UUID) -> AlertRule:
        result = await self.db.execute(select(AlertRule).where(AlertRule.id == rule_id))
        rule = result.scalar_one_or_none()
        if not rule:
            raise AlertError("Alert rule not found")
        return rule

    async def evaluate_payload(self, payload: dict) -> list[Alert]:
        rules = await self.list_rules(enabled_only=True)
        created: list[Alert] = []
        for rule in rules:
            if not self._matches(rule.trigger, payload):
                continue
            alert = await self._process_match(rule, payload)
            if alert is not None:
                created.append(alert)
        return created

    async def _process_match(self, rule: AlertRule, payload: dict) -> Optional[Alert]:
        value_key = (
            payload.get("value")
            or payload.get("source_id")
            or payload.get("source")
            or "event"
        )
        self.db.add(AlertHit(rule_id=rule.id, related_value=str(value_key)[:512]))
        await self.db.flush()

        now = datetime.now(timezone.utc)
        window_start = now - timedelta(minutes=rule.window_minutes)
        hit_result = await self.db.execute(
            select(func.count()).select_from(AlertHit).where(
                AlertHit.rule_id == rule.id,
                AlertHit.created_at >= window_start,
            )
        )
        hits = hit_result.scalar() or 0
        if hits < rule.threshold:
            return None

        fingerprint = self.daily_fingerprint(str(rule.id), str(value_key))
        result = await self.db.execute(select(Alert).where(Alert.fingerprint == fingerprint))
        existing = result.scalar_one_or_none()
        if existing:
            existing.hit_count = hits
            existing.message = f"Repeated match ({hits} hits in {rule.window_minutes} min window)"
            return None

        alert = Alert(
            rule_id=rule.id,
            severity=rule.severity,
            title=payload.get("title") or f"Rule '{rule.name}' matched",
            message=payload.get("message") or (
                f"{rule.name}: {value_key} matched trigger '{rule.trigger}'"
            ),
            source_type=payload.get("type"),
            source_id=str(payload.get("source_id") or "")[:100] or None,
            related_value=str(value_key)[:512],
            status=AlertStatus.NEW,
            channels=rule.channels,
            hit_count=hits,
            fingerprint=fingerprint,
        )
        self.db.add(alert)
        await self.db.flush()
        return alert

    async def list_alerts(
        self,
        status: Optional[AlertStatus] = None,
        severity: Optional[IOCSeverity] = None,
        rule_id: Optional[uuid.UUID] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Alert]:
        stmt = select(Alert)
        if status:
            stmt = stmt.where(Alert.status == status)
        if severity:
            stmt = stmt.where(Alert.severity == severity)
        if rule_id:
            stmt = stmt.where(Alert.rule_id == rule_id)
        stmt = stmt.options(selectinload(Alert.rule)).order_by(Alert.created_at.desc()).limit(limit).offset(offset)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_alert(self, alert_id: uuid.UUID) -> Alert:
        result = await self.db.execute(
            select(Alert).options(selectinload(Alert.rule)).where(Alert.id == alert_id)
        )
        alert = result.scalar_one_or_none()
        if not alert:
            raise AlertError("Alert not found")
        return alert

    async def mark_status(self, alert_id: uuid.UUID, new_status: AlertStatus) -> Alert:
        alert = await self.get_alert(alert_id)

        # Prevent invalid transitions
        if alert.status == AlertStatus.DISMISSED:
            raise AlertError("Cannot change status of a dismissed alert")
        if alert.status == AlertStatus.RESOLVED and new_status != AlertStatus.RESOLVED:
            raise AlertError("Cannot change status of a resolved alert")

        now = datetime.now(timezone.utc)
        alert.status = new_status
        if new_status == AlertStatus.SEEN and alert.seen_at is None:
            alert.seen_at = now
        elif new_status == AlertStatus.ACKNOWLEDGED and alert.acknowledged_at is None:
            alert.acknowledged_at = now
        elif new_status == AlertStatus.RESOLVED and alert.resolved_at is None:
            alert.resolved_at = now
        elif new_status == AlertStatus.DISMISSED and alert.dismissed_at is None:
            alert.dismissed_at = now
        return alert

    async def assign_alert(self, alert_id: uuid.UUID, user_id: uuid.UUID) -> Alert:
        """Assign alert to a user."""
        alert = await self.get_alert(alert_id)
        alert.assigned_to = user_id
        return alert

    async def get_alert_stats(self) -> dict:
        """Get alert statistics."""
        from sqlalchemy import func
        total = await self.db.execute(select(func.count()).select_from(Alert))
        by_status = await self.db.execute(
            select(Alert.status, func.count()).group_by(Alert.status)
        )
        by_severity = await self.db.execute(
            select(Alert.severity, func.count()).group_by(Alert.severity)
        )
        return {
            "total": total.scalar() or 0,
            "by_status": {k.value if hasattr(k, 'value') else str(k): v for k, v in by_status.all()},
            "by_severity": {k.value if hasattr(k, 'value') else str(k): v for k, v in by_severity.all()},
        }

    def _matches(self, trigger: str, payload: dict) -> bool:
        match = TRIGGER_RE.match(trigger.strip())
        if not match:
            logger.warning("Unparsable trigger expression: %s", trigger)
            return False
        field, op, expected = match.groups()

        if field in ("severity", "rule_severity"):
            actual = payload.get("severity")
            if actual is None or actual not in _SEVERITY_ORDER:
                return False
            return _compare(_SEVERITY_ORDER[IOCSeverity(actual)], op, _SEVERITY_ORDER[IOCSeverity(expected)])
        if field in ("threat_score", "confidence"):
            actual = payload.get(field)
            if actual is None:
                return False
            try:
                return _compare(float(actual), op, float(expected))
            except ValueError:
                return False
        if field in ("source", "type", "status"):
            return _compare(str(payload.get(field) or "").lower(), op, expected.lower())
        return False

    @staticmethod
    def daily_fingerprint(rule_id: str, value: str) -> str:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return hashlib.sha256(f"{rule_id}:{value}:{day}".encode("utf-8")).hexdigest()


def _compare(actual, op, expected):
    if op == "=":
        return actual == expected
    if op == ">":
        return actual > expected
    if op == ">=":
        return actual >= expected
    if op == "<":
        return actual < expected
    if op == "<=":
        return actual <= expected
    return False


async def _handle_intel_event(db: AsyncSession, payload: dict) -> None:
    service = AlertService(db)
    await service.evaluate_payload(payload)


AlertBus.register("intel_event", _handle_intel_event)
