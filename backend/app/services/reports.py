"""Report export service (Phase 03, blueprint §4.2).

Generates CSV exports synchronously in-process (documented deviation from the
blueprint's Celery task — this repo has no worker infra yet).
"""
import csv
import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.db.models.complaints import Complaint
from backend.app.db.models.iocs import IOC
from backend.app.db.models.reports import Report
from backend.app.models.enums import ReportStatus

logger = logging.getLogger(__name__)

COMPLAINT_CSV_COLUMNS = [
    "reference_number",
    "category",
    "status",
    "description",
    "incident_datetime",
    "suspected_channel",
    "contact_name",
    "contact_phone",
    "contact_email",
    "contact_consent",
    "created_at",
]

IOC_CSV_COLUMNS = [
    "type",
    "value",
    "confidence",
    "severity",
    "source",
    "first_seen",
    "last_seen",
    "created_at",
]


class ReportError(Exception):
    pass


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate(self, report_type: str, days: int, requested_by: dict) -> Report:
        settings = get_settings()
        report_dir = Path(settings.REPORT_DIR)
        report_dir.mkdir(parents=True, exist_ok=True)

        report = Report(
            report_type=report_type,
            format="csv",
            status=ReportStatus.PENDING,
            params={"days": days},
            created_by=uuid.UUID(requested_by["sub"]),
        )
        self.db.add(report)
        await self.db.flush()

        try:
            if report_type == "complaints_csv":
                rows = await self._complaint_rows(days)
                columns = COMPLAINT_CSV_COLUMNS
            elif report_type == "iocs_csv":
                rows = await self._ioc_rows(days)
                columns = IOC_CSV_COLUMNS
            else:
                raise ReportError(f"Unsupported report type: {report_type}")

            file_path = report_dir / f"{report.id}.csv"
            with file_path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(columns)
                writer.writerows(rows)

            report.status = ReportStatus.DONE
            report.file_path = str(file_path)
            report.row_count = len(rows)
        except Exception as exc:
            logger.exception("Report generation failed for %s", report_type)
            report.status = ReportStatus.FAILED
            report.error = str(exc)[:1000]
            raise ReportError(str(exc)) from exc

        return report

    async def list_reports(self, limit: int = 50, offset: int = 0) -> list[Report]:
        result = await self.db.execute(
            select(Report).order_by(Report.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    async def get_report(self, report_id: uuid.UUID) -> Report:
        result = await self.db.execute(select(Report).where(Report.id == report_id))
        report = result.scalar_one_or_none()
        if not report:
            raise ReportError("Report not found")
        return report

    async def _complaint_rows(self, days: int) -> list[list]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        result = await self.db.execute(
            select(Complaint).where(Complaint.created_at >= cutoff).order_by(Complaint.created_at.desc())
        )
        rows = []
        for c in result.scalars().all():
            rows.append(
                [
                    c.reference_number,
                    c.category.value,
                    c.status.value,
                    (c.description or "")[:500],
                    c.incident_datetime.isoformat() if c.incident_datetime else "",
                    c.suspected_channel or "",
                    c.contact_name or "",
                    c.contact_phone or "",
                    c.contact_email or "",
                    "yes" if c.contact_consent else "no",
                    c.created_at.isoformat(),
                ]
            )
        return rows

    async def _ioc_rows(self, days: int) -> list[list]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        result = await self.db.execute(
            select(IOC).where(IOC.created_at >= cutoff).order_by(IOC.created_at.desc())
        )
        rows = []
        for ioc in result.scalars().all():
            rows.append(
                [
                    ioc.type.value,
                    ioc.value,
                    ioc.confidence,
                    ioc.severity.value,
                    ioc.source or "",
                    ioc.first_seen.isoformat(),
                    ioc.last_seen.isoformat(),
                    ioc.created_at.isoformat(),
                ]
            )
        return rows