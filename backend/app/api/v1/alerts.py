import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.deps import require_admin_role, require_officer_role
from backend.app.core.rate_limit import limiter, rate_limit
from backend.app.db.session import get_db
from backend.app.models.enums import AlertChannel, AlertStatus, IOCSeverity
from backend.app.services.alerts import AlertError, AlertService
from backend.app.services.audit import AuditService, client_ip

logger = logging.getLogger(__name__)
router = APIRouter()


class RuleCreateRequest(BaseModel):
    name: str
    trigger: str
    severity: IOCSeverity = IOCSeverity.MEDIUM
    description: Optional[str] = None
    threshold: int = 1
    window_minutes: int = 10
    channels: Optional[list[AlertChannel]] = None
    enabled: bool = True


class RuleUpdateRequest(BaseModel):
    trigger: Optional[str] = None
    severity: Optional[IOCSeverity] = None
    description: Optional[str] = None
    threshold: Optional[int] = None
    window_minutes: Optional[int] = None
    channels: Optional[list[AlertChannel]] = None


class RuleResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    severity: str
    trigger: str
    threshold: int
    window_minutes: int
    channels: list[str]
    enabled: bool
    created_at: str


class AlertResponse(BaseModel):
    id: str
    rule_id: str
    rule_name: Optional[str] = None
    severity: str
    title: str
    message: Optional[str] = None
    source_type: Optional[str] = None
    source_id: Optional[str] = None
    related_value: Optional[str] = None
    status: str
    channels: list[str] = []
    hit_count: int
    created_at: str
    assigned_to: Optional[str] = None


class EvaluateRequest(BaseModel):
    type: str = "manual"
    severity: IOCSeverity = IOCSeverity.MEDIUM
    source: Optional[str] = None
    threat_score: Optional[int] = None
    confidence: Optional[float] = None
    value: Optional[str] = None
    title: Optional[str] = None
    message: Optional[str] = None


def _to_rule_response(rule) -> RuleResponse:
    return RuleResponse(
        id=str(rule.id),
        name=rule.name,
        description=rule.description,
        severity=rule.severity.value,
        trigger=rule.trigger,
        threshold=rule.threshold,
        window_minutes=rule.window_minutes,
        channels=rule.channels or [],
        enabled=rule.enabled,
        created_at=rule.created_at.isoformat(),
    )


def _to_alert_response(alert, rule_name: Optional[str] = None) -> AlertResponse:
    if rule_name is None:
        rule_name = alert.rule.name if "rule" in alert.__dict__ and alert.rule else None
    return AlertResponse(
        id=str(alert.id),
        rule_id=str(alert.rule_id),
        rule_name=rule_name,
        severity=alert.severity.value,
        title=alert.title,
        message=alert.message,
        source_type=alert.source_type,
        source_id=alert.source_id,
        related_value=alert.related_value,
        status=alert.status.value,
        channels=alert.channels or [],
        hit_count=alert.hit_count,
        created_at=alert.created_at.isoformat(),
        assigned_to=str(alert.assigned_to) if alert.assigned_to else None,
    )


def _handle_alert_error(exc: AlertError):
    if "not found" in str(exc):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/rules", response_model=list[RuleResponse], summary="List alert rules")
async def list_rules(
    enabled_only: bool = False,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    rules = await service.list_rules(enabled_only)
    return [_to_rule_response(r) for r in rules]


@router.post("/rules", response_model=RuleResponse, status_code=status.HTTP_201_CREATED, summary="Create alert rule (admin)")
@limiter.limit(rate_limit("ADMIN_RATE_LIMIT"))
async def create_rule(
    request: Request,
    payload: RuleCreateRequest,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    rule = await service.create_rule(
        name=payload.name,
        trigger=payload.trigger,
        severity=payload.severity,
        description=payload.description,
        threshold=payload.threshold,
        window_minutes=payload.window_minutes,
        channels=payload.channels,
        enabled=payload.enabled,
    )
    await AuditService(db).record(
        action="alert_rule.create",
        resource_type="alert_rule",
        resource_id=str(rule.id),
        actor=current,
        after={"name": rule.name, "trigger": rule.trigger, "threshold": rule.threshold},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("Alert rule %s created by %s", rule.name, current.get("sub"))
    return _to_rule_response(rule)


@router.put("/rules/{rule_id}", response_model=RuleResponse, summary="Update alert rule (admin)")
async def update_rule(
    request: Request,
    rule_id: uuid.UUID,
    payload: RuleUpdateRequest,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    try:
        rule = await service.update_rule(
            rule_id,
            trigger=payload.trigger,
            severity=payload.severity,
            description=payload.description,
            threshold=payload.threshold,
            window_minutes=payload.window_minutes,
            channels=payload.channels,
        )
    except AlertError as exc:
        raise _handle_alert_error(exc)
    await AuditService(db).record(
        action="alert_rule.update",
        resource_type="alert_rule",
        resource_id=str(rule_id),
        actor=current,
        after={"trigger": rule.trigger, "threshold": rule.threshold},
        ip_address=client_ip(request),
    )
    await db.commit()
    return _to_rule_response(rule)


@router.post("/rules/{rule_id}/toggle", response_model=RuleResponse, summary="Enable/disable alert rule (admin)")
async def toggle_rule(
    request: Request,
    rule_id: uuid.UUID,
    enabled: bool = Query(...),
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    try:
        rule = await service.toggle_rule(rule_id, enabled)
    except AlertError as exc:
        raise _handle_alert_error(exc)
    await AuditService(db).record(
        action="alert_rule.toggle",
        resource_type="alert_rule",
        resource_id=str(rule_id),
        actor=current,
        after={"enabled": rule.enabled},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("Alert rule %s %s by %s", rule_id, "enabled" if enabled else "disabled", current.get("sub"))
    return _to_rule_response(rule)


@router.post("/evaluate", response_model=list[AlertResponse], summary="Evaluate rules against a payload (admin)")
async def evaluate(
    payload: EvaluateRequest,
    current: dict = Depends(require_admin_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    rules_by_id = {r.id: r.name for r in await service.list_rules()}
    alerts = await service.evaluate_payload(payload.model_dump())
    await db.commit()
    logger.info("Manual evaluation by %s fired %s alerts", current.get("sub"), len(alerts))
    return [_to_alert_response(a, rules_by_id.get(a.rule_id)) for a in alerts]


@router.get("/", response_model=list[AlertResponse], summary="List alerts")
async def list_alerts(
    status_filter: Optional[AlertStatus] = Query(None, alias="status"),
    severity: Optional[IOCSeverity] = None,
    rule_id: Optional[uuid.UUID] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    alerts = await service.list_alerts(status_filter, severity, rule_id, limit, offset)
    return [_to_alert_response(a) for a in alerts]


@router.get("/{alert_id}", response_model=AlertResponse, summary="Get a single alert")
async def get_alert(
    alert_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    try:
        alert = await service.get_alert(alert_id)
    except AlertError as exc:
        raise _handle_alert_error(exc)
    return _to_alert_response(alert)


@router.post("/{alert_id}/acknowledge", response_model=AlertResponse, summary="Acknowledge an alert")
async def acknowledge_alert(
    alert_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    try:
        alert = await service.mark_status(alert_id, AlertStatus.ACKNOWLEDGED)
    except AlertError as exc:
        raise _handle_alert_error(exc)
    await db.commit()
    logger.info("Alert %s acknowledged by %s", alert_id, current.get("sub"))
    return _to_alert_response(alert)


@router.post("/{alert_id}/resolve", response_model=AlertResponse, summary="Resolve an alert")
async def resolve_alert(
    request: Request,
    alert_id: uuid.UUID,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    try:
        alert = await service.mark_status(alert_id, AlertStatus.RESOLVED)
    except AlertError as exc:
        raise _handle_alert_error(exc)
    await AuditService(db).record(
        action="alert.resolve",
        resource_type="alert",
        resource_id=str(alert_id),
        actor=current,
        after={"status": AlertStatus.RESOLVED.value},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("Alert %s resolved by %s", alert_id, current.get("sub"))
    return _to_alert_response(alert)


class DismissRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=500)


@router.post("/{alert_id}/dismiss", response_model=AlertResponse, summary="Dismiss an alert")
async def dismiss_alert(
    request: Request,
    alert_id: uuid.UUID,
    payload: DismissRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    try:
        alert = await service.mark_status(alert_id, AlertStatus.DISMISSED)
    except AlertError as exc:
        raise _handle_alert_error(exc)
    await AuditService(db).record(
        action="alert.dismiss",
        resource_type="alert",
        resource_id=str(alert_id),
        actor=current,
        after={"status": AlertStatus.DISMISSED.value, "reason": payload.reason},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("Alert %s dismissed by %s", alert_id, current.get("sub"))
    return _to_alert_response(alert)


class AssignRequest(BaseModel):
    user_id: uuid.UUID


@router.post("/{alert_id}/assign", response_model=AlertResponse, summary="Assign alert to user")
async def assign_alert(
    request: Request,
    alert_id: uuid.UUID,
    payload: AssignRequest,
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    try:
        alert = await service.assign_alert(alert_id, payload.user_id)
    except AlertError as exc:
        raise _handle_alert_error(exc)
    await AuditService(db).record(
        action="alert.assign",
        resource_type="alert",
        resource_id=str(alert_id),
        actor=current,
        after={"assigned_to": str(payload.user_id)},
        ip_address=client_ip(request),
    )
    await db.commit()
    logger.info("Alert %s assigned to %s by %s", alert_id, payload.user_id, current.get("sub"))
    return _to_alert_response(alert)


@router.get("/stats/summary", response_model=dict, summary="Get alert statistics")
async def alert_stats(
    current: dict = Depends(require_officer_role),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    return await service.get_alert_stats()