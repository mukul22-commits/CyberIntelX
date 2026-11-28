"""Campaign service (Phase 13 P1).

Handles campaign creation, IOC/CVE/alert correlation, search/filtering,
and statistics. Relationships are explicit analyst hypotheses — not
verified threat‑actor attribution. Uses deterministic, DB‑free enforcement.
"""

from typing import Optional
import uuid
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.campaigns import Campaign
from backend.app.db.models.iocs import IOC
from backend.app.db.models.intel import IntelEvent
from backend.app.db.models.alerts import Alert
from backend.app.db.models.cases import Case
from backend.app.models.enums import CaseStatus, IOCSeverity


class CampaignService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ---- creation -------------------------------------------------------

    async def create(
        self,
        name: str,
        description: Optional[str],
        severity: IOCSeverity,
        status: CaseStatus,
        source: Optional[str],
        user: dict,
    ) -> Campaign:
        campaign = Campaign(
            name=name,
            description=description,
            severity=severity,
            status=status,
            source=source,
            confidence=0.5,
            threat_actor=None,
            activity_timeline=[],
            related_ioc_ids=[],
            related_cve_ids=[],
            related_alert_ids=[],
            created_by=uuid.UUID(user["sub"]),
        )
        self.db.add(campaign)
        await self.db.flush()
        return campaign

    # ---- listing --------------------------------------------------------

    async def list(
        self,
        severity: Optional[IOCSeverity] = None,
        status: Optional[CaseStatus] = None,
        source: Optional[str] = None,
        related_ioc_min: Optional[int] = None,
        related_ioc_max: Optional[int] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Campaign]:
        stmt = select(Campaign)
        dialect_name = self.db.get_bind().dialect.name
        ioc_array_length = (
            func.jsonb_array_length(Campaign.related_ioc_ids)
            if dialect_name == "postgresql"
            else func.json_array_length(Campaign.related_ioc_ids)
        )
        if severity is not None:
            stmt = stmt.where(Campaign.severity == severity)
        if status is not None:
            stmt = stmt.where(Campaign.status == status)
        if source is not None:
            stmt = stmt.where(Campaign.source.ilike(f"%{source}%"))
        if related_ioc_min is not None:
            stmt = stmt.where(
                func.coalesce(ioc_array_length, 0) >= related_ioc_min  # type: ignore[attr-defined]
            )
        if related_ioc_max is not None:
            stmt = stmt.where(
                func.coalesce(ioc_array_length, 0) <= related_ioc_max  # type: ignore[attr-defined]
            )
        stmt = stmt.offset(offset).limit(limit).order_by(Campaign.created_at.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    # ---- get ------------------------------------------------------------

    async def get(self, campaign_id: uuid.UUID) -> Campaign:
        result = await self.db.execute(select(Campaign).where(Campaign.id == campaign_id))
        campaign = result.scalar_one_or_none()
        if not campaign:
            raise ValueError("Campaign not found")
        return campaign

    # ---- add relationships ----------------------------------------------

    async def add_ioc(self, campaign_id: uuid.UUID, ioc_id: uuid.UUID) -> Campaign:
        campaign = await self.get(campaign_id)
        ioc_result = await self.db.execute(select(IOC).where(IOC.id == ioc_id))
        ioc = ioc_result.scalar_one_or_none()
        if not ioc:
            raise ValueError("IOC not found")
        ioc_str = str(ioc.id)
        if ioc_str not in campaign.related_ioc_ids:
            campaign.related_ioc_ids = campaign.related_ioc_ids + [ioc_str] if campaign.related_ioc_ids else [ioc_str]
        await self.db.flush()
        return campaign

    async def add_cve(self, campaign_id: uuid.UUID, cve_id: str) -> Campaign:
        campaign = await self.get(campaign_id)
        if cve_id not in campaign.related_cve_ids:
            campaign.related_cve_ids = campaign.related_cve_ids + [cve_id] if campaign.related_cve_ids else [cve_id]
        await self.db.flush()
        return campaign

    async def add_alert(self, campaign_id: uuid.UUID, alert_id: uuid.UUID) -> Campaign:
        campaign = await self.get(campaign_id)
        alert_result = await self.db.execute(
            select(Alert).where(Alert.id == alert_id)
        )
        if alert_result.scalar_one_or_none() is None:
            raise ValueError("Alert not found")

        alert_str = str(alert_id)
        if alert_str not in campaign.related_alert_ids:
            campaign.related_alert_ids = campaign.related_alert_ids + [alert_str] if campaign.related_alert_ids else [alert_str]
        await self.db.flush()
        return campaign

    # ---- updates --------------------------------------------------------

    async def update_status(
        self,
        campaign_id: uuid.UUID,
        status: Optional[CaseStatus] = None,
        severity: Optional[IOCSeverity] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Campaign:
        campaign = await self.get(campaign_id)

        if status is not None:
            campaign.status = status
        if severity is not None:
            campaign.severity = severity
        if name is not None:
            campaign.name = name
        if description is not None:
            campaign.description = description

        await self.db.flush()
        return campaign

    # ---- statistics -----------------------------------------------------

    async def statistics(self, campaign_id: uuid.UUID) -> dict:
        campaign = await self.get(campaign_id)

        # IOC count
        ioc_count = len(campaign.related_ioc_ids or [])

        # CVE count
        cve_count = len(campaign.related_cve_ids or [])

        # Alert count
        alert_count = len(campaign.related_alert_ids or [])

        # Campaigns currently have no explicit relationship to cases.
        # None means the count is not available, rather than guessing by UUID.
        case_count = None

        return {
            "campaign_id": str(campaign.id),
            "campaign_name": campaign.name,
            "ioc_count": ioc_count,
            "cve_count": cve_count,
            "alert_count": alert_count,
            "case_count": case_count,
            "severity": campaign.severity.value,
            "status": campaign.status.value,
            "confidence": campaign.confidence,
            "source": campaign.source or "unknown",
        }