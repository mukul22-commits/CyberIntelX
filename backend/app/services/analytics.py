"""Analytics KPI queries for Phase 03.

All queries are admin-only and time-boxed (never unbounded scans).
"""
import logging
from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.cases import Case
from backend.app.db.models.complaints import Complaint
from backend.app.db.models.iocs import IOC
from backend.app.db.models.users import User
from backend.app.models.enums import CaseStatus, ComplaintCategory, ComplaintStatus, UserRole

logger = logging.getLogger(__name__)

SLA_TARGET_DAYS = 30


def _days_ago(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class AnalyticsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def complaints_kpis(self, days: int = 30) -> dict:
        cutoff = _days_ago(days)

        total = await self.db.scalar(select(func.count(Complaint.id)))

        status_rows = await self.db.execute(
            select(Complaint.status, func.count(Complaint.id))
            .group_by(Complaint.status)
        )
        funnel = {s.value: c for s, c in status_rows.all()}

        category_rows = await self.db.execute(
            select(Complaint.category, func.count(Complaint.id))
            .where(Complaint.created_at >= cutoff)
            .group_by(Complaint.category)
        )
        by_category = {c.value: n for c, n in category_rows.all()}
        for cat in ComplaintCategory:
            by_category.setdefault(cat.value, 0)

        trend_rows = await self.db.execute(
            select(Complaint.created_at).where(Complaint.created_at >= cutoff)
        )
        trend = self._daily_buckets(trend_rows.scalars().all(), days)

        return {
            "total": total or 0,
            "window_days": days,
            "status_funnel": funnel,
            "by_category": by_category,
            "daily_trend": trend,
        }

    async def cases_kpis(self, days: int = 30) -> dict:
        cutoff = _days_ago(days)

        total = await self.db.scalar(select(func.count(Case.id)))
        open_count = await self.db.scalar(
            select(func.count(Case.id)).where(Case.status.in_([CaseStatus.OPEN, CaseStatus.IN_PROGRESS]))
        ) or 0
        closed_count = await self.db.scalar(
            select(func.count(Case.id)).where(Case.status == CaseStatus.CLOSED)
        ) or 0

        mttr = None
        closed_cases = (
            await self.db.execute(
                select(Case.created_at, Case.status_changed_at).where(
                    Case.status == CaseStatus.CLOSED,
                    Case.status_changed_at >= cutoff,
                )
            )
        ).all()
        durations = [
            (_aware(status_changed) - _aware(created)).total_seconds() / 86400
            for created, status_changed in closed_cases
        ]
        if durations:
            mttr = round(sum(durations) / len(durations), 2)

        category_rows = await self.db.execute(
            select(Case.category, func.count(Case.id))
            .where(Case.created_at >= cutoff)
            .group_by(Case.category)
        )
        by_category = {c.value: n for c, n in category_rows.all()}

        priority_rows = await self.db.execute(
            select(Case.priority, func.count(Case.id))
            .group_by(Case.priority)
        )
        by_priority = {p.value: n for p, n in priority_rows.all()}

        return {
            "total": total or 0,
            "window_days": days,
            "open": open_count,
            "closed": closed_count,
            "mttr_days": mttr,
            "sla_target_days": SLA_TARGET_DAYS,
            "by_category": by_category,
            "by_priority": by_priority,
        }

    async def ioc_kpis(self, days: int = 30) -> dict:
        cutoff = _days_ago(days)

        total = await self.db.scalar(select(func.count(IOC.id)))
        type_rows = await self.db.execute(
            select(IOC.type, func.count(IOC.id)).group_by(IOC.type)
        )
        by_type = {t.value: n for t, n in type_rows.all()}

        severity_rows = await self.db.execute(
            select(IOC.severity, func.count(IOC.id)).group_by(IOC.severity)
        )
        by_severity = {s.value: n for s, n in severity_rows.all()}

        trend_rows = await self.db.execute(
            select(IOC.created_at).where(IOC.created_at >= cutoff)
        )
        trend = self._daily_buckets(trend_rows.scalars().all(), days)

        return {
            "total": total or 0,
            "window_days": days,
            "new_in_window": sum(trend.values()),
            "by_type": by_type,
            "by_severity": by_severity,
            "daily_trend": trend,
        }

    async def officer_kpis(self, days: int = 90) -> dict:
        cutoff = _days_ago(days)
        officers = (
            await self.db.execute(
                select(User).where(User.role == UserRole.OFFICER, User.is_active.is_(True))
            )
        ).scalars().all()

        result = []
        for officer in officers:
            total_assigned = await self.db.scalar(
                select(func.count(Case.id)).where(Case.assigned_officer_id == officer.id)
            ) or 0
            resolved = await self.db.scalar(
                select(func.count(Case.id)).where(
                    Case.assigned_officer_id == officer.id,
                    Case.status == CaseStatus.CLOSED,
                )
            ) or 0
            open_cases = await self.db.scalar(
                select(func.count(Case.id)).where(
                    Case.assigned_officer_id == officer.id,
                    Case.status != CaseStatus.CLOSED,
                )
            ) or 0
            newly_assigned = await self.db.scalar(
                select(func.count(Case.id)).where(
                    Case.assigned_officer_id == officer.id,
                    Case.created_at >= cutoff,
                )
            ) or 0

            closed_cases = (
                await self.db.execute(
                    select(Case.created_at, Case.status_changed_at).where(
                        Case.assigned_officer_id == officer.id,
                        Case.status == CaseStatus.CLOSED,
                    )
                )
            ).all()
            sla_hits = sum(
                1
                for created, status_changed in closed_cases
                if (_aware(status_changed) - _aware(created)).days <= SLA_TARGET_DAYS
            )
            sla_hit_rate = round(sla_hits / len(closed_cases), 2) if closed_cases else None

            result.append(
                {
                    "officer_id": str(officer.id),
                    "full_name": officer.full_name,
                    "email": officer.email,
                    "total_assigned": total_assigned,
                    "open": open_cases,
                    "resolved": resolved,
                    "newly_assigned_in_window": newly_assigned,
                    "sla_hit_rate": sla_hit_rate,
                    "sla_target_days": SLA_TARGET_DAYS,
                }
            )

        result.sort(key=lambda r: (r["sla_hit_rate"] if r["sla_hit_rate"] is not None else -1), reverse=True)
        return {"officers": result, "window_days": days}

    @staticmethod
    def _daily_buckets(created_ats: list[datetime], days: int) -> dict[str, int]:
        counters: Counter[str] = Counter()
        for dt in created_ats:
            counters[_aware(dt).strftime("%Y-%m-%d")] += 1
        trend: dict[str, int] = {}
        for i in range(days - 1, -1, -1):
            day = (datetime.now(timezone.utc) - timedelta(days=i)).strftime("%Y-%m-%d")
            trend[day] = counters.get(day, 0)
        return trend