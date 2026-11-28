"""Report export service (Phase 03, blueprint §4.2).

Generates CSV and PDF exports synchronously in-process.
PDF generation uses reportlab; if reportlab is unavailable, the report
is produced as CSV with a note that PDF requires reportlab installation.
"""
import csv
import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.db.models.complaints import Complaint
from backend.app.db.models.cases import Case
from backend.app.db.models.evidence import Evidence
from backend.app.db.models.iocs import IOC
from backend.app.db.models.intel import IntelEvent
from backend.app.db.models.reports import Report, ReportFormat, ReportStatus
from backend.app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    CaseStatus,
    EvidenceCategory,
    IOCSeverity,
    IOCType,
)
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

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
        report_dir = Path(getattr(settings, "REPORT_DIR", "./reports"))
        report_dir.mkdir(parents=True, exist_ok=True)

        report = Report(
            report_type=report_type,
            format=ReportFormat.PDF if report_type.endswith("_pdf") else ReportFormat.CSV,
            status=ReportStatus.PENDING,
            params={"days": days},
            created_by=uuid.UUID(requested_by["sub"]),
        )
        self.db.add(report)
        await self.db.flush()

        try:
            if report_type.endswith("_pdf"):
                pdf_report = await self._generate_pdf(report_type, days, report.id, report_dir)
                report.status = ReportStatus.DONE
                report.file_path = pdf_report
                report.row_count = pdf_report.count("ROWS") if hasattr(pdf_report, "count") else 0
            else:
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

    async def _generate_pdf(self, report_type: str, days: int, report_id: uuid.UUID, report_dir: Path) -> str:
        """Generate a PDF report and return the file path."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        # Build report-specific data
        if report_type == "complaints_pdf":
            data = await self._complaint_pdf_data(cutoff)
            title = f"Complaint Report ({days}-day)"
        elif report_type == "cases_pdf":
            data = await self._case_pdf_data(cutoff)
            title = f"Case Report ({days}-day)"
        elif report_type == "iocs_pdf":
            data = await self._ioc_pdf_data(cutoff)
            title = f"IOC Threat Intelligence Report ({days}-day)"
        else:
            raise ReportError(f"Unsupported PDF report type: {report_type}")

        if not REPORTLAB_AVAILABLE:
            raise ReportError(
                "PDF report generation requires 'reportlab' package. "
                "Install with: pip install reportlab"
            )

        pdf_path = report_dir / f"{report_id}.pdf"
        doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
        styles = getSampleStyleSheet()
        elements = []

        # Title
        elements.append(Paragraph(title, styles["Title"]))
        elements.append(Paragraph(f"Generated: {datetime.now(timezone.utc).isoformat()}", styles["Normal"]))
        elements.append(Paragraph("—" * 40, styles["Normal"]))

        # Build table
        elements.append(Paragraph(f"Records: {len(data)}", styles["Normal"]))
        elements.append(Spacer(1, 12))

        if data:
            table_data = [data[0]]  # header
            table_data.extend(data[1:])  # rows
            table = Table(table_data, colWidths=[1.5 * inch] * len(data[0]))
            style = TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
                ]
            )
            table.setStyle(style)
            elements.append(table)

        doc.build(elements)
        return str(pdf_path)

    async def _complaint_pdf_data(self, cutoff: datetime) -> list[list]:
        result = await self.db.execute(
            select(Complaint)
            .where(Complaint.created_at >= cutoff)
            .order_by(Complaint.created_at.desc())
        )
        rows = []
        for c in result.scalars().all():
            rows.append(
                [
                    c.reference_number,
                    c.category.value if c.category else "",
                    c.status.value,
                    (c.description or "")[:80],
                    c.incident_datetime.isoformat() if c.incident_datetime else "",
                    c.created_at.isoformat(),
                ]
            )
        # Prepend header
        return [["Reference", "Category", "Status", "Description", "Incident Date", "Created"]] + rows

    async def _case_pdf_data(self, cutoff: datetime) -> list[list]:
        result = await self.db.execute(
            select(Case).where(Case.created_at >= cutoff).order_by(Case.created_at.desc())
        )
        rows = []
        for c in result.scalars().all():
            rows.append(
                [
                    str(c.id),
                    c.case_number,
                    c.status.value,
                    c.priority.value if c.priority else "",
                    c.created_at.isoformat(),
                ]
            )
        return [["Case ID", "Case Number", "Status", "Priority", "Created"]] + rows

    async def _ioc_pdf_data(self, cutoff: datetime) -> list[list]:
        result = await self.db.execute(
            select(IOC).where(IOC.created_at >= cutoff).order_by(IOC.created_at.desc())
        )
        rows = []
        for i in result.scalars().all():
            rows.append(
                [
                    i.type.value,
                    i.value,
                    str(i.confidence),
                    i.severity.value if i.severity else "",
                    i.source or "",
                    i.first_seen.isoformat() if i.first_seen else "",
                    i.last_seen.isoformat() if i.last_seen else "",
                    i.created_at.isoformat(),
                ]
            )
        return [
            ["Type", "Value", "Confidence", "Severity", "Source", "First Seen", "Last Seen", "Created"]
        ] + rows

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