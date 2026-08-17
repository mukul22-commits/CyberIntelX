import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.db.models.complaints import Complaint, ComplaintAuditLog, ComplaintUpdate
from backend.app.models.enums import (
    VALID_STATUS_TRANSITIONS,
    ComplaintCategory,
    ComplaintStatus,
)


class ComplaintService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def create_complaint(
        self,
        category: ComplaintCategory,
        description: str,
        incident_datetime: datetime,
        contact_name: str,
        incident_location: Optional[dict] = None,
        contact_phone: Optional[str] = None,
        contact_email: Optional[str] = None,
        contact_consent: bool = False,
        suspected_channel: Optional[str] = None,
        subcategory: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> Complaint:
        ref_number = await self._generate_reference_number()

        complaint = Complaint(
            reference_number=ref_number,
            category=category,
            subcategory=subcategory,
            description=description,
            incident_datetime=incident_datetime,
            incident_location=incident_location,
            contact_name=contact_name,
            contact_phone=contact_phone,
            contact_email=contact_email,
            contact_consent=contact_consent,
            suspected_channel=suspected_channel,
            status=ComplaintStatus.SUBMITTED,
        )
        self.db.add(complaint)
        await self.db.flush()

        audit = ComplaintAuditLog(
            complaint_id=complaint.id,
            action="CREATED",
            actor="public",
            details={"category": category.value},
            ip_address=ip_address,
        )
        self.db.add(audit)

        return complaint

    async def add_evidence_file(self, complaint_id: uuid.UUID, filename: str, file_content: bytes) -> str:
        upload_dir = Path(self.settings.UPLOAD_DIR) / str(complaint_id)
        upload_dir.mkdir(parents=True, exist_ok=True)

        safe_filename = f"{uuid.uuid4().hex}_{filename}"
        file_path = upload_dir / safe_filename
        file_path.write_bytes(file_content)

        complaint = await self.get_complaint_by_id(complaint_id)
        if complaint:
            current_files = complaint.evidence_files or []
            current_files.append({
                "filename": filename,
                "stored_name": safe_filename,
                "size": len(file_content),
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
            })
            complaint.evidence_files = current_files

            audit = ComplaintAuditLog(
                complaint_id=complaint_id,
                action="EVIDENCE_UPLOADED",
                actor="public",
                details={"filename": filename, "size": len(file_content)},
            )
            self.db.add(audit)

        return safe_filename

    async def get_complaint_by_reference(self, reference_number: str) -> Optional[Complaint]:
        result = await self.db.execute(
            select(Complaint).where(Complaint.reference_number == reference_number)
        )
        return result.scalar_one_or_none()

    async def get_complaint_by_id(self, complaint_id: uuid.UUID) -> Optional[Complaint]:
        result = await self.db.execute(
            select(Complaint).where(Complaint.id == complaint_id)
        )
        return result.scalar_one_or_none()

    async def get_public_updates(self, complaint_id: uuid.UUID) -> list[ComplaintUpdate]:
        result = await self.db.execute(
            select(ComplaintUpdate)
            .where(
                ComplaintUpdate.complaint_id == complaint_id,
                ComplaintUpdate.visible_to_public == True,
            )
            .order_by(ComplaintUpdate.created_at.desc())
        )
        return list(result.scalars().all())

    async def update_notification_preferences(
        self,
        complaint_id: uuid.UUID,
        in_app: Optional[bool] = None,
        email: Optional[bool] = None,
    ) -> Complaint:
        complaint = await self.get_complaint_by_id(complaint_id)
        if not complaint:
            raise ValueError("Complaint not found")

        if in_app is not None:
            complaint.notification_in_app = in_app
        if email is not None:
            complaint.notification_email = email
        complaint.updated_at = datetime.now(timezone.utc)

        audit = ComplaintAuditLog(
            complaint_id=complaint_id,
            action="NOTIFICATION_PREFS_UPDATED",
            actor="public",
            details={"in_app": complaint.notification_in_app, "email": complaint.notification_email},
        )
        self.db.add(audit)

        return complaint

    async def update_status(
        self,
        complaint_id: uuid.UUID,
        new_status: ComplaintStatus,
        actor: str = "system",
        ip_address: Optional[str] = None,
    ) -> Complaint:
        complaint = await self.get_complaint_by_id(complaint_id)
        if not complaint:
            raise ValueError("Complaint not found")

        allowed = VALID_STATUS_TRANSITIONS.get(complaint.status, [])
        if new_status not in allowed:
            raise ValueError(
                f"Invalid status transition: {complaint.status.value} -> {new_status.value}"
            )

        old_status = complaint.status
        complaint.status = new_status
        complaint.status_changed_at = datetime.now(timezone.utc)
        complaint.updated_at = datetime.now(timezone.utc)

        audit = ComplaintAuditLog(
            complaint_id=complaint_id,
            action="STATUS_CHANGED",
            actor=actor,
            details={"old_status": old_status.value, "new_status": new_status.value},
            ip_address=ip_address,
        )
        self.db.add(audit)

        return complaint

    async def _generate_reference_number(self) -> str:
        year = datetime.now(timezone.utc).year
        while True:
            seq = uuid.uuid4().int % 999999
            ref = f"CIX-{year}-{seq:06d}"
            existing = await self.get_complaint_by_reference(ref)
            if existing is None:
                return ref
